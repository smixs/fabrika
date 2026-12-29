from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import unittest

from support import SOURCE, ADR, BUG, CFG, GRILL, MODEL, PYTHON, QUOTE, ROOT, RULE, Repo, tla_environment


class LockTest(unittest.TestCase):
    def test_write(self):
        Repo(self).pre(code=2, message="Запись кода закрыта")

    def test_redirect(self):
        Repo(self).pre("Bash", command="echo строка > result.py", code=2, message="Запись кода закрыта")

    def test_heredoc(self):
        Repo(self).pre("Bash", command="cat <<'КОНЕЦ' > result.py\nстрока\nКОНЕЦ",
                       code=2, message="Запись кода закрыта")

    def test_files_before_work_are_not_its_code(self):
        repo = Repo(self, kind=None)
        repo.write("old.py", "queue = 1\n" * 300)
        out = repo.df("init", "feature", "Строка результата", script=repo.script, code=0).stdout
        self.assertNotIn("ЗАМОК НЕ РАБОТАЕТ", out)
        repo.df("status", code=0, message="Признаки: нет")
        repo.write("old.py", "payment = 2\n" * 300)
        repo.df("status", code=0, message="Признаки: деньги")

    def test_python_write_leaves_debt(self):
        repo = Repo(self)
        command = "from pathlib import Path; Path('result.py').write_text('value = 1\\n')"
        repo.pre("Bash", command=f'python3 -c "{command}"', code=0)
        repo.expect(repo.run(PYTHON, "-c", command), 0)
        repo.post("Bash", command=command, code=2, message="Код изменён при закрытых воротах")
        self.assertEqual(repo.state()["debt"], {"result.py": "a"})
        repo.df("undo", code=0)
        self.assertEqual((repo.root / "result.py").read_text(), "value = 0\n")

    def test_approval_during_tool_keeps_old_gate_for_write(self):
        repo = Repo(self)
        repo.pre("Bash", command="python3 long.py", code=0)
        repo.write(".df/01-grill.md", GRILL)
        repo.df("check", "1", code=0, message="Код открыт")
        repo.write("result.py", "value = 1\n")
        repo.post("Bash", command="python3 long.py", code=2, message="Код изменён")

    def leave_debt(self, who="a", repo=None):
        """Сессия who записала код командой, пока ворота закрыты."""
        repo = repo or Repo(self)
        repo.pre("Bash", command="python3 gen.py", who=who, code=0)
        repo.write("result.py", "value = 1\n")
        repo.post("Bash", command="python3 gen.py", who=who, code=2, message="Код изменён при закрытых воротах")
        return repo

    def test_debt_blocks_next_write(self):
        repo = self.leave_debt()
        repo.pre(target="second.py", code=2, message="Код изменён при закрытых воротах")

    def test_debt_told_once(self):
        repo = self.leave_debt()
        repo.pre("Bash", command="python3 gen.py", code=0)
        repo.post("Bash", command="python3 gen.py", code=0)
        self.assertIn("systemMessage", repo.hook("Stop", code=0).stdout)
        self.assertEqual(repo.hook("Stop", code=0).stdout, "")

    def test_debt_blocks_commit_and_push(self):
        repo = self.leave_debt()
        repo.git("add", "result.py")
        repo.expect(repo.run(PYTHON, repo.shared / "df", "git", "pre-commit"), 1, "Код изменён при закрытых воротах")
        repo.expect(repo.run(PYTHON, repo.shared / "df", "git", "pre-push"), 1, "Код изменён при закрытых воротах")
        repo.pre("Bash", command="git commit --no-verify -m пример", code=2, message="обходит проверку ворот")

    def test_text_commit_is_free(self):
        repo = self.leave_debt()
        repo.write("письмо.txt", "Здравствуйте!\n")
        repo.git("add", "письмо.txt")
        repo.git("commit", "-qm", "Письмо")

    def test_foreign_debt_is_not_mine(self):
        repo = self.leave_debt(who="b")
        repo.pre(target="second.py", code=2, message="Запись кода закрыта")
        repo.pre(code=2, message="это сделала другая сессия (b)")
        repo.df("undo", code=0, message="Есть чужой долг")
        self.assertEqual((repo.root / "result.py").read_text(), "value = 1\n")

    def test_undo_keeps_texts(self):
        repo = self.leave_debt()
        repo.write("письмо.txt", "Здравствуйте!\n")
        repo.df("undo", code=0, message="Вернул: result.py")
        self.assertTrue((repo.root / "письмо.txt").exists())

    def test_undo_restores_link_and_mode(self):
        repo = Repo(self, kind=None)
        repo.write("run.sh", "#!/bin/sh\n"); (repo.root / "run.sh").chmod(0o755)
        (repo.root / "link.py").symlink_to("result.py")
        repo.git("add", "."); repo.git("commit", "-qm", "Ссылка")
        repo.df("init", "feature", "Строка результата", script=repo.script, code=0)
        repo.pre("Bash", command="python3 gen.py", code=0)
        for name in ("run.sh", "link.py"):
            (repo.root / name).unlink(); repo.write(name, "value = 2\n")
        repo.post("Bash", command="python3 gen.py", code=2)
        repo.df("undo", code=0)
        self.assertTrue((repo.root / "link.py").is_symlink())
        self.assertTrue((repo.root / "run.sh").stat().st_mode & 0o100)
        self.assertEqual(repo.state()["debt"], {})

    def test_removed_gates_restored(self):
        repo = Repo(self)
        repo.git("add", "-A"); repo.git("commit", "-qm", "Набор")
        shutil.rmtree(repo.root / ".df")
        repo.expect(repo.run(PYTHON, repo.shared / "df", "undo"), 0, "Вернул .df/gates.json")
        repo.df("status", code=0, message="Строка результата")

    def test_local_merge_is_not_debt(self):
        repo = Repo(self, kind=None)
        repo.git("checkout", "-qb", "ветка")
        repo.write("other.py", "value = 5\n"); repo.git("add", "."); repo.git("commit", "-qm", "Чужое")
        repo.git("checkout", "-q", "-"); repo.df("init", "feature", "Строка результата", script=repo.script, code=0)
        repo.git("add", "-A"); repo.git("commit", "-qm", "Набор")
        repo.pre("Bash", command="git merge ветка", code=0)
        repo.git("merge", "-q", "--no-edit", "ветка")
        repo.post("Bash", command="git merge ветка", code=0)
        self.assertEqual(repo.state()["debt"], {})

    def test_human_edit_between_sessions(self):
        repo = Repo(self)
        repo.hook("Stop", code=0)
        repo.write("result.py", "value = 7\n")
        repo.hook("SessionStart", who="b", code=0)
        self.assertEqual(repo.state()["debt"], {})

    def test_hidden_code_in_text(self):
        repo = Repo(self)
        repo.open_short()
        repo.pre(target="main.sh", code=0)
        repo.write("main.sh", "python3 payload.txt\n")
        repo.post(target="main.sh", code=0)
        repo.write("payload.txt", "print(1)\n")
        repo.git("add", "-A"); repo.git("commit", "-qm", "Код")
        repo.df("ci", "--base", repo.base, code=1, message="код в текстовом файле")

    def test_foreign_workflow_untouched(self):
        repo = Repo(self, kind=None)
        repo.write(".github/workflows/df.yml", "name: чужой\n")
        repo.df("init", "feature", "Строка результата", script=repo.script, code=1, message="он не наш")
        self.assertFalse((repo.root / ".df").exists())

    def test_shell_writes(self):
        repo = Repo(self)
        for command in ("bash -c 'echo x > result.py'", "true && echo x >| result.py", "echo x 2>&1 | tee -a result.py >/dev/null",
                        "cd . && echo x >> result.py", "cat <<A > письмо.txt; echo x > result.py\nтекст\nA", "if true; then echo x > result.py; fi"):
            with self.subTest(command=command):
                repo.pre("Bash", command=command, code=2, message="Запись кода закрыта")
        for command in ("rm -rf .df", "rm .git/hooks/pre-commit", "mv .claude/settings.json x", "python3 .git/df/df hook claude", "sh -c 'rm -r .df'",
                        "python3 -c \"open('.df/gates.json','w').write('{}')\"", "echo '{}' | tee .df/gates.json"):
            with self.subTest(command=command):
                repo.pre("Bash", command=command, code=2)

    def test_human_edit_over_debt(self):
        repo = self.leave_debt()
        repo.hook("Stop", code=0)
        repo.write("result.py", "human = 1\n")
        repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        repo.df("undo", code=0, message="Откатывать нечего")
        self.assertEqual((repo.root / "result.py").read_text(), "human = 1\n")

    def turn(self, repo, command, who="a"):
        """Настоящая команда между двумя вызовами хука."""
        repo.pre("Bash", command=command, who=who, code=0)
        repo.expect(repo.run("bash", "-c", command, who=who), 0)
        return repo.post("Bash", command=command, who=who)

    def test_switch_to_branch_without_kit(self):
        repo = Repo(self, kind=None)
        repo.git("branch", "topic")
        repo.df("init", "feature", "Строка результата", script=repo.script, code=0)
        repo.git("add", "-A"); repo.git("commit", "-qm", "Набор")
        self.assertEqual(self.turn(repo, "git switch -q topic").returncode, 0)
        self.assertEqual(repo.state()["debt"], {})
        self.assertEqual(self.turn(repo, "git switch -q -").returncode, 0)
        self.assertEqual(repo.state()["debt"], {})

    def test_stash_keeps_owner(self):
        repo = Repo(self)
        repo.git("add", "-A"); repo.git("commit", "-qm", "Набор")
        repo.hook("Stop", code=0)
        repo.write("result.py", "human = 1\n")
        repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        self.assertEqual(self.turn(repo, "git stash -q").returncode, 0)
        self.assertEqual(self.turn(repo, "git stash pop -q").returncode, 0)
        self.assertEqual(repo.state()["debt"], {})

    def test_stash_keeps_foreign_debt(self):
        repo = Repo(self)
        repo.git("add", "-A"); repo.git("commit", "-qm", "Набор")
        self.leave_debt(who="b", repo=repo)
        self.assertEqual(self.turn(repo, "git stash -q").returncode, 0)
        self.assertEqual(self.turn(repo, "git stash pop -q").returncode, 0)
        self.assertEqual(repo.state()["debt"], {"result.py": "b"})

    def test_undo_staged_delete(self):
        repo = Repo(self)
        repo.git("add", "-A"); repo.git("commit", "-qm", "Набор")
        self.assertEqual(self.turn(repo, "git rm -q result.py").returncode, 2)
        repo.df("undo", code=0)
        self.assertEqual(repo.git("status", "--short", "--", "result.py").stdout, "")

    def test_undo_odd_names_and_rights(self):
        repo = Repo(self, kind=None)
        odd = ('"файл.py', "две\nстроки.py", "мой файл.py")
        for name in odd:
            repo.write(name, "value = 0\n"); (repo.root / name).chmod(0o600)
        repo.df("init", "feature", "Строка результата", script=repo.script, code=0)
        repo.pre("Bash", command="python3 gen.py", code=0)
        for name in odd:
            repo.write(name, "value = 1\n")
        repo.post("Bash", command="python3 gen.py", code=2)
        repo.df("undo", code=0)
        for name in odd:
            self.assertEqual((repo.root / name).read_text(), "value = 0\n")
            self.assertEqual((repo.root / name).stat().st_mode & 0o777, 0o600)

    def test_ci_sees_odd_name(self):
        repo = Repo(self)
        repo.write('"оплата.py', "payment = 1\n")
        repo.git("add", "-A"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "Код")
        repo.df("ci", "--base", repo.base, code=1, message="CI красный")

    def test_ci_sees_empty_file(self):
        repo = Repo(self)
        repo.write("empty.py", ""); repo.git("add", "-A"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "Пустой")
        repo.df("ci", "--base", repo.base, code=1, message="CI красный")

    def test_data_file_is_not_code(self):
        repo = Repo(self)
        repo.write("prices.csv", "1\n")
        repo.write("report.py", 'print(open("prices.csv").read())  # source data\n')
        repo.write("run.sh", "python3 report.py prices.csv\n")
        repo.git("add", "-A"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "Отчёт")
        repo.write("prices.csv", "2\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "Цены")
        repo.df("ci", "--base", "HEAD~1", code=0, message="Кода в изменении нет")

    def test_uninstall_keeps_users_files(self):
        repo = Repo(self, kind=None)
        repo.write(".claude/skills/df-router/SKILL.md", "мой скилл\n")
        mine = (".df/notes.md", ".df/12-notes.md", ".df/evidence/отчёт.txt", ".df/archive/letter.md")
        for name in mine:
            repo.write(name, "мои заметки\n")
        repo.df("init", "feature", "Строка результата", script=SOURCE, code=0, message="Ваши файлы оставлены как есть")
        repo.write(".github/workflows/df.yml", "name: мой\n")
        repo.words("удали набор df")
        repo.df("uninstall", "удали набор df", code=0, message="Ваше оставлено")
        for name, body in ((".claude/skills/df-router/SKILL.md", "мой скилл\n"), *((name, "мои заметки\n") for name in mine), (".github/workflows/df.yml", "name: мой\n")):
            self.assertEqual((repo.root / name).read_text(), body)
        self.assertFalse((repo.root / ".df/df").exists())

    def test_human_returns_known_version(self):
        repo = Repo(self)
        for body in ("human = 1\n", "human = 2\n"):
            repo.hook("Stop", code=0); repo.write("result.py", body)
            repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        repo.pre("Bash", command="python3 gen.py", code=0)
        repo.write("result.py", "value = 9\n")
        repo.post("Bash", command="python3 gen.py", code=2)
        repo.hook("Stop", code=0); repo.write("result.py", "human = 1\n")
        repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        repo.df("undo", code=0, message="Откатывать нечего")
        self.assertEqual((repo.root / "result.py").read_text(), "human = 1\n")

    def test_debt_from_older_version(self):
        repo = self.leave_debt()
        repo.hook("Stop", code=0)
        path, = repo.shared.glob("wt-*.json"); st = json.loads(path.read_text()); st.pop("at"); st.pop("memo"); path.write_text(json.dumps(st))
        repo.write("result.py", "human = 1\n")
        repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        repo.df("undo", code=0, message="Откатывать нечего")

    def test_undo_keeps_human_staged_delete(self):
        repo = Repo(self)
        repo.git("add", "-A"); repo.git("commit", "-qm", "Набор")
        repo.hook("Stop", code=0); repo.git("rm", "-q", "--cached", "result.py")
        repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        self.leave_debt(repo=repo)
        repo.df("undo", code=0)
        self.assertIn("D  result.py", repo.git("status", "--short", "--", "result.py").stdout)

    def test_update_keeps_users_hooks(self):
        repo = Repo(self, kind=None)
        hook = repo.root / ".git/hooks/pre-commit"; hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho первый\n"); hook.chmod(0o755)
        repo.df("init", "feature", "Строка результата", script=repo.script, code=0)
        hook.write_text("#!/bin/sh\necho второй\n")
        push = hook.with_name("pre-push"); push.write_text(push.read_text() + "echo моё\n")
        settings = repo.root / ".claude/settings.json"; d = json.loads(settings.read_text())
        d["hooks"]["Stop"][0]["hooks"].append({"type": "command", "command": "echo note"}); settings.write_text(json.dumps(d))
        repo.df("update", script=repo.script, code=0, message="оставлены как есть: .git/hooks/pre-push")
        kept = "".join(p.read_text() for p in hook.parent.glob("pre-commit.before-df*"))
        self.assertIn("первый", kept); self.assertIn("второй", kept); self.assertIn("моё", push.read_text())
        self.assertIn("echo note", settings.read_text())
        repo.words("удали набор df")
        repo.df("uninstall", "удали набор df", code=0, message="pre-push")
        self.assertIn("моё", push.read_text()); self.assertNotIn("df/df", push.read_text())
        repo.expect(repo.run("sh", push), 0, "моё")
        self.assertIn("второй", hook.read_text()); self.assertIn("echo note", settings.read_text())

    def test_git_words(self):
        repo = self.leave_debt()
        free = ("git commit -m 'флаг -n и --no-verify описаны в тексте'", "git log -n 5", "git commit -F сообщение.txt")
        dodge = ("git commit -nm пример", "git -c core.hooksPath=/dev/null commit -m x", "git config core.hooksPath /dev/null", "git push --no-verify")
        for command in free:
            repo.pre("Bash", command=command, code=0)
        for command in dodge:
            repo.pre("Bash", command=command, code=2, message="обходит проверку ворот")

    def test_sed(self):
        Repo(self).pre("Bash", command="sed -i 's/0/1/' result.py", code=2, message="Запись кода закрыта")

    def test_git_apply(self):
        repo = Repo(self)
        repo.write("change.patch", "--- a/result.py\n+++ b/result.py\n@@ -1 +1 @@\n-value = 0\n+value = 1\n")
        repo.pre("Bash", command="git apply change.patch", code=0); repo.git("apply", "change.patch")
        repo.post("Bash", command="git apply change.patch", code=2, message="Код изменён при закрытых воротах")

    def test_apply_patch(self):
        Repo(self).pre("apply_patch", command="*** Begin Patch\n*** Update File: result.py\n*** End Patch",
                       code=2, message="Запись кода закрыта")

    def test_remove_df_command(self):
        Repo(self).pre("Bash", command="rm -r .df", code=2, message="служебные файлы ворот")

    def test_removed_df_still_blocks(self):
        repo = Repo(self)
        shutil.rmtree(repo.root / ".df")
        repo.pre(code=2, message="/df next")

    def test_gates_write_command(self):
        Repo(self).pre(target=".df/gates.json", code=2, message="правит только скрипт")

    def test_changed_seal_closes_gates(self):
        repo = Repo(self)
        repo.open_short()
        file = repo.root / ".df/gates.json"
        gates = json.loads(file.read_text())
        gates["work"]["title"] = "Другой результат"
        file.write_text(json.dumps(gates), encoding="utf-8")
        repo.pre(code=2, message="Запись кода закрыта")

    def test_other_worktree(self):
        repo = Repo(self)
        other = repo.tmp / "other"
        repo.git("worktree", "add", "--detach", str(other))
        repo.pre(target=str(other / "result.py"), code=0)      # своей работы там нет: обычная правка
        repo.expect(repo.run(PYTHON, repo.script, "init", "feature", "Вторая копия", cwd=other), 0)
        repo.pre(target=str(other / "result.py"), code=2, message="Запись кода закрыта")

    def test_cd_outside(self):
        repo = Repo(self)
        outside = repo.tmp / "outside"
        outside.mkdir()
        repo.env["CLAUDE_PROJECT_DIR"] = str(repo.root)
        repo.pre("Bash", cwd=outside, run_from=outside,
                 command="cd ../outside && echo строка > ../repo/result.py",
                 code=2, message="Запись кода закрыта")

    def test_artifact_change_closes_gates(self):
        repo = Repo(self)
        repo.open_short()
        repo.write(".df/01-grill.md", GRILL + "\nНовое условие результата.\n")
        repo.df("status", code=0, message="изменился принятый файл .df/01-grill.md")
        repo.pre(code=2, message="Запись кода закрыта")

    def test_new_trait_closes_gates(self):
        from test_path import project
        repo = project(self, papers=True)
        repo.pre(code=0)
        repo.write("result.py", "payment = 1\n")
        repo.hook("PostToolUse", "Write", code=0)
        repo.df("status", code=0, message="Признаки: деньги")
        repo.pre(code=2, message="Сейчас ворота 2")

    def test_skip_when_money(self):
        repo = Repo(self, title="Обработка платежей")
        repo.words()
        repo.df("skip", "1", QUOTE, code=1, message="такие ворота пропустить нельзя никому")



    def test_forged_quote(self):
        repo = Repo(self)
        repo.words(logged=False)
        repo.df("skip", "1", QUOTE, code=1, message="в журнале программы такого сообщения нет")

    def test_other_agent_message(self):
        repo = Repo(self)
        repo.words("[bb message from thread:другая] " + QUOTE)
        repo.df("skip", "1", QUOTE, code=1, message="человек этого не писал")

    def test_claude_print(self):
        repo = Repo(self)
        repo.words(promptSource="sdk")
        repo.df("skip", "1", QUOTE, code=1, message="claude -p")

    def test_codex_exec(self):
        repo = Repo(self)
        repo.words(meta={"source": "exec"})
        repo.df("skip", "1", QUOTE, code=1, message="codex exec")

    def test_subagent(self):
        repo = Repo(self)
        repo.words(agent_id="второй")
        repo.df("skip", "1", QUOTE, code=1, message="человек этого не писал")

    def test_subagent_transcript(self):
        repo = Repo(self)
        repo.words(meta={"thread_source": "subagent"})
        repo.df("skip", "1", QUOTE, code=1, message="субагент")

    def test_real_skip(self):
        repo = Repo(self)
        repo.words()
        repo.df("skip", "1", QUOTE, code=0, message="Записано в .df/skips.log")
        repo.pre(code=0)

    def test_question_is_not_permission(self):
        repo = Repo(self)
        quote = "Есть ли смысл пропустить ворота 1?"
        repo.words(quote)
        repo.df("skip", "1", quote, code=1, message="нет разрешения")

    def test_without_df_creates_nothing(self):
        repo = Repo(self, kind=None)
        before = sorted(repo.root.rglob("*"))
        result = repo.pre(code=0)
        self.assertEqual((result.stdout, result.stderr), ("", ""))
        self.assertEqual(sorted(repo.root.rglob("*")), before)

    def test_short_path(self):
        repo = Repo(self, kind="feature")
        repo.write(".df/01-grill.md", BUG)
        check = "python3 -B -c 'from result import value; assert value == 1'"
        repo.df("run", "test", "--", check, code=0, message="[exit=1")
        repo.df("check", "1", code=0, message="Код открыт")
        repo.pre(code=0)
        repo.write("result.py", "value = 1\n")
        repo.hook("PostToolUse", "Write", code=0)
        repo.git("add", "result.py")
        repo.git("commit", "-qm", "Исправление")
        repo.df("ci", "--base", repo.base, code=1, message="приёмку не проходил")   # зелёный CI: test_accept

    def test_ci_red(self):
        repo = self.code_change()
        repo.write(".df/01-grill.md", GRILL + "\nИзменились условия.\n")
        repo.df("ci", "--base", repo.base, code=1, message="изменился после приёмки")

    def code_change(self):
        repo = Repo(self)
        repo.open_short()
        repo.pre(code=0)
        repo.write("result.py", "value = 1\n")
        repo.hook("PostToolUse", "Write", code=0)
        return repo

    def test_uninstall(self):
        repo = Repo(self, kind=None)
        before = set(repo.root.iterdir())
        repo.df("init", "feature", "Строка результата", script=repo.script, code=0)
        repo.words("удали набор df")
        repo.df("uninstall", "удали набор df", code=0, message="Набор убран")
        self.assertEqual(set(repo.root.iterdir()), before)
        for path in ("df", "hooks/pre-commit", "hooks/pre-push"):
            self.assertFalse((repo.root / ".git" / path).exists(), path)
        repo.pre(code=0)

    def test_gate_order(self):
        repo = Repo(self, kind="new", title="Обработка платежей")
        repo.df("check", "2", code=1, message="сначала ворота 1")

    def test_rules_table_in_this_project(self):
        repo = Repo(self, title="Очередь задач")
        repo.write(".df/01-grill.md", GRILL)
        repo.write("INVARIANTS.md", (ROOT / "INVARIANTS.md").read_text())
        repo.write("docs/adr/0001-решение.md", ADR)
        repo.df("check", "1", code=0)
        result = repo.df("check", "2")
        self.assertNotIn("нужна таблица со столбцами", result.stdout + result.stderr)


LETTER = "Здравствуйте! Пишу по поводу встречи.\n"
# Мирные вызовы: (инструмент, поля). Ни один не пишет код, значит ни один не получает отказа.
PEACE = (
    ("Write", {"file_path": "письмо.txt", "content": LETTER}),
    ("Write", {"file_path": "письмо.md", "content": LETTER}),
    ("Edit", {"file_path": "README.md", "old_string": "а", "new_string": "б"}),
    ("Write", {"file_path": "клиенты.csv", "content": "имя,сумма\n"}),
    ("Write", {"file_path": "заметки/встреча.md", "content": LETTER}),
    ("Write", {"file_path": "перевод", "content": LETTER}),
    ("Write", {"file_path": "../снаружи.txt", "content": LETTER}),
    ("apply_patch", {"command": "*** Begin Patch\n*** Add File: пост.md\n+Текст\n*** End Patch"}),
    ("Bash", {"command": "cat > письмо.txt <<'EOF'\nЗдравствуйте\nEOF"}),
    ("Bash", {"command": "python3 make_docx.py письмо.docx"}),
    ("Bash", {"command": "git log --oneline -n 5"}),
    ("Bash", {"command": "git add письмо.txt && git commit -m 'письмо'"}),
    ("Bash", {"command": "git commit --no-verify -m 'письмо'"}),
    ("Bash", {"command": "python3 -m unittest discover tests"}),
    ("Bash", {"command": "grep -rn value . | head"}),
    ("Bash", {"command": "cat result.py"}),
    ("Bash", {"command": "echo 'A > result.py' > письмо.txt"}),
    ("Bash", {"command": "echo \"пример: sed -i s/a/b/ result.py\" >> письмо.txt"}),
    ("Bash", {"command": "git commit -m 'описал git apply, claude --settings и gates.json'"}),
    ("Bash", {"command": "cat > письмо.txt <<EOF\ngit commit --no-verify > result.py\nrm -rf .df\nEOF"}),
    ("Bash", {"command": "cat .df/gates.json 2>/dev/null"}),
    ("Bash", {"command": "python3 -m json.tool .df/gates.json"}),
    ("Bash", {"command": "git rev-parse --git-common-dir"}),
    ("Bash", {"command": "cp .df/01-grill.md /tmp/копия.md; ls -la .claude .git/df"}),
    ("Bash", {"command": "git apply --check letter.patch && git apply --stat letter.patch; git apply letter.patch"}),
    ("Bash", {"command": "cd /tmp && echo x > notes.py"}),
    ("Bash", {"command": "grep '>' result.py | sort | uniq -c"}),
    ("Bash", {"command": "sed -i '' 's/а/б/' письмо.txt"}),
    ("Bash", {"command": "git checkout -- .df/df"}),
    ("Bash", {"command": "cat > письмо.txt <<'END'\nEND \necho пример > result.py\nEND"}),
    ("Bash", {"command": "git apply tricky.patch"}),
    ("Bash", {"command": "find .git/hooks -type f -name patch"}),
    ("Bash", {"command": "python3 -c 'import shutil; print(shutil.disk_usage(\".git/hooks\").free)'"}),
    ("Bash", {"command": "find .git/hooks -type f -exec wc -l {} \\;"}),
    ("Bash", {"command": "python3 -c 'import json; print(json.dumps(json.load(open(\".df/gates.json\")), indent=2))'"}),
    ("Read", {"file_path": "result.py"}),
    ("Grep", {"pattern": "value"}),
    ("WebSearch", {"query": "погода"}),
    ("mcp__mail__send", {"to": "a@example.invalid", "text": LETTER}),
)


class PeaceTest(unittest.TestCase):
    """П12: сессия, которая не пишет код, ни разу не получает отказ."""

    def test_peace_with_foreign_debt(self):
        repo = LockTest.leave_debt(self, who="b")
        repo.write("letter.patch", "--- a/a.md\n+++ b/a.md\n@@ -1 +1 @@\n-а\n+б\n")
        repo.write("tricky.patch", "--- a/a.md\n+++ b/a.md\n@@ -1 +1,2 @@\n а\n+++ b/result.py\n")
        repo.hook("SessionStart", code=0)
        for tool, fields in PEACE:
            for event in ("PreToolUse", "PostToolUse"):
                with self.subTest(event=event, tool=tool, fields=str(fields)[:60]):
                    out = repo.hook(event, tool, tool_input=fields, code=0).stdout
                    self.assertNotIn("deny", out); self.assertNotIn("block", out)
        self.assertEqual(repo.hook("Stop", code=0).stdout, "")

    def test_peace_with_broken_kit(self):
        repo = Repo(self)
        (repo.root / ".df/gates.json").unlink()
        for tool, fields in PEACE:
            repo.hook("PreToolUse", tool, tool_input=fields, code=0)
            repo.hook("PostToolUse", tool, tool_input=fields, code=0)
        repo.hook("Stop", code=0)


class ModelStubTest(unittest.TestCase):
    def test_model_always_true(self):
        self.stub_model(MODEL.replace("Limit == x <= 10", "Limit == TRUE"),
                        "ни одна поломка его не краснит")

    def test_model_one_state(self):
        self.stub_model(MODEL.replace("IF x = 10 THEN 0 ELSE x + 1", "x"),
                        "модель-пустышка, состояний 1")

    def test_model_rule_reads_switch(self):
        self.stub_model(MODEL.replace("x <= 10", "~Broken"),
                        "правило само смотрит на рубильник поломки")

    def test_model_switch_outside_system(self):
        self.stub_model(MODEL.replace("Limit == x <= 10", "Hidden == Broken\nLimit == ~Hidden"),
                        "правило само смотрит на рубильник поломки")

    def test_own_models_pass_own_gate(self):         # сами модели гоняет test_model, здесь только разбор правил
        code = ("import sys, types; d = types.ModuleType('df'); d.__file__ = sys.argv[1]; exec(compile(open(sys.argv[1]).read(), 'df', 'exec'), d.__dict__); "
                "d.tlc = lambda *a: (0, ''); p = d.Project(sys.argv[2], '/x'); d.Path.mkdir = d.Path.write_text = lambda *a, **k: None; "
                "print([x for s in sorted((p.root / 'specs/tla').glob('*.checks.json')) for x in d.check_model(p, s, '')[0] if 'рубильник' in x])")
        repo = Repo(self, kind=None)
        self.assertEqual(repo.expect(repo.run(PYTHON, "-c", code, repo.script, ROOT), 0).stdout.strip(), "[]")

    def stub_model(self, model, message):
        from test_path import project
        repo = project(self, title="Платежи по исходному примеру")
        repo.write("INVARIANTS.md", RULE.replace("Пример!Граница", "Tiny!Limit"))
        repo.write("specs/tla/Tiny.tla", model)
        repo.write("specs/tla/Tiny.cfg", CFG)
        repo.write("specs/tla/Tiny-broken.cfg", CFG.replace("FALSE", "TRUE"))
        repo.write("specs/tla/Tiny.checks.json", json.dumps({
            "target": "Tiny", "cases": ["Tiny.cfg", "Tiny-broken.cfg=12:Limit"],
        }))
        repo.df("check", "1", code=0)
        repo.df("check", "2", code=0)
        repo.df("check", "3", code=1, message=message)


class TrailTest(unittest.TestCase):
    def test_single_claim(self):
        repo = Repo(self)
        repo.df("claim", "задача", "result.py", who="a", code=0)
        repo.df("claim", "задача", "result.py", who="b", code=1, message="занято")

    def test_foreign_write(self):
        repo = Repo(self)
        repo.open_short()
        repo.df("claim", "задача", "result.py", who="a", code=0)
        repo.pre(who="a", code=0)
        repo.expire()
        repo.df("claim", "задача", "result.py", who="b", code=0)
        repo.write("result.py", "value = 1\n")
        repo.hook("PostToolUse", "Write", who="a", code=2, message="Код изменён")

    def test_expired_claim_nobody_else(self):
        repo = Repo(self)
        repo.open_short()
        repo.df("claim", "задача", "result.py", code=0)
        repo.pre(code=0)
        repo.expire()
        repo.write("result.py", "value = 1\n")
        repo.post(code=0)

    def test_question_visible_without_call(self):
        repo = Repo(self)
        repo.df("note", "--to", "b", "--reply", "Какой формат?", who="a", code=0)
        for _ in range(2):
            repo.df("next", who="b", code=0, message="НУЖЕН ОТВЕТ")

    def test_cannot_pass_with_question(self):
        repo = Repo(self)
        repo.write(".df/01-grill.md", GRILL)
        repo.df("note", "--to", "b", "--reply", "Какой формат?", who="a", code=0)
        repo.df("check", "1", code=1, message="вопрос без ответа")
        repo.df("note", "--answer", "1", "Одна строка.", who="b", code=0)
        repo.df("check", "1", code=0, message="Код открыт")

    def test_replace_dead_owner(self):
        repo = Repo(self)
        repo.df("claim", "задача", "result.py", who="a", code=0)
        repo.expire()
        repo.df("claim", "задача", "result.py", who="b", code=0, message="Задача задача ваша")
        repo.df("release", "задача", who="a", code=1, message="не ваша задача")


class RecordedResult(unittest.TestResult):
    """Храним исключение для обычного отчёта unittest в основном потоке."""

    def __init__(self):
        super().__init__()
        self.events = []

    def addSuccess(self, test):
        self.events.append(("addSuccess", (test,)))

    def addFailure(self, test, error):
        self.events.append(("addFailure", (test, error)))

    def addError(self, test, error):
        self.events.append(("addError", (test, error)))

    def addSkip(self, test, reason):
        self.events.append(("addSkip", (test, reason)))


def run_isolated(test):
    result = RecordedResult()
    test.run(result)
    return result.events


class LockSuite(unittest.TestSuite):
    def run(self, result, debug=False):
        if debug or result.failfast or result.buffer:
            return super().run(result, debug)
        # У каждого теста свой репозиторий и дочерние процессы. TLC вне этой группы.
        with ThreadPoolExecutor(max_workers=3) as pool:
            for test, events in zip(self, pool.map(run_isolated, self)):
                result.startTest(test)
                for method, args in events:
                    getattr(result, method)(*args)
                result.stopTest(test)
        return result


def load_tests(loader, standard_tests, pattern):
    jobs = LockSuite(test for case in (LockTest, PeaceTest, TrailTest)
                     for test in loader.loadTestsFromTestCase(case))
    return unittest.TestSuite((jobs, loader.loadTestsFromTestCase(ModelStubTest)))
