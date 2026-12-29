"""Ворота 9 и 10: доказательства кода и приёмка не автором."""
import subprocess
import pty
import os
import json
import unittest

from support import GRILL, PYTHON, Repo

TEST = f"{PYTHON} -B test_result.py"
WORK = GRILL.replace("python3 result.py", TEST)
REVIEW = """# Приёмка
Прочитал спецификацию и код, запустил проверку, сломал начальное значение: проверка покраснела.
## Находки
{found}
## Флаги
{flags}
"""


def review(repo, found="нет", flags="нет"):
    repo.write(".df/10-review.md", REVIEW.format(found=found, flags=flags))


def accept(repo, who, agent=None, prog="claude"):
    """Приёмщик запускает check 10 обычной командой: хук видит её до запуска."""
    data = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": ".df/df check 10"}, "session_id": who, "cwd": str(repo.root)}
    repo.expect(repo.run(PYTHON, repo.shared / "df", "hook", prog, data=json.dumps({**data, **({"agent_id": agent} if agent else {})}), who=who), 0)
    return repo.df("check", "10", who=who)


def edit(repo, f, body, **kw):
    repo.pre(target=f, code=0, **kw); repo.write(f, body); return repo.post(target=f, code=0, **kw)


class AcceptTest(unittest.TestCase):
    def work(self, kind="feature", red=True):
        """Баг исправлен по порядку: красная проверка, правка, зелёная, поломка поймана."""
        repo = Repo(self, kind=kind); repo.write("other.py", "x = 0\n")
        edit_ok = "import result\nassert result.value == 1\n"
        if kind == "bug":
            repo.df("run", "test", "--", f"{PYTHON} -B -c 'import result; assert result.value == 1'", code=0)
        from support import BUG
        repo.write(".df/01-grill.md", BUG.replace("python3 result.py", TEST) if kind == "bug" else WORK)
        repo.df("undo", "other.py"); repo.df("check", code=0, message="Код открыт"); repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        edit(repo, "test_result.py", edit_ok)
        if red:
            repo.df("run", "test", "--", TEST, code=0, message="exit=1")
        edit(repo, "result.py", "value = 1\n")
        return repo

    def ready(self):
        repo = self.work("feature"); repo.df("run", "test", "--", TEST, code=0, message="exit=0")
        repo.df("check", "9", code=0, message="пройдены"); return repo

    def test_check_that_never_failed_proves_nothing(self):
        repo = self.work("feature", red=False)
        repo.df("run", "test", "--", TEST, code=0); repo.df("check", "9", code=1, message="ни разу не краснела")
        repo.df("run", "test", "--", "false || true", code=0); repo.df("check", "9", code=1, message="зелёная всегда")
        repo.df("run", "test", "--", TEST, code=0); repo.df("mutant", "П1", "result.py", "= 1", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0)

    def test_edit_after_run_or_acceptance_closes(self):
        repo = self.ready(); review(repo); repo.expect(accept(repo, "b"), 0, "пройдены")
        edit(repo, "result.py", "value = 1  # иначе\n")
        repo.df("status", code=0, message="изменился принятый файл result.py"); repo.df("check", "9", code=1, message="код изменился после прогона")

    def test_author_cannot_accept_himself(self):
        repo = self.work(); repo.df("run", "test", "--", f"{PYTHON} -B -c 'import result; assert result.value == 1'", code=0)
        repo.df("mutant", "баг", "result.py", "= 1", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0); review(repo)
        repo.expect(accept(repo, "a"), 1, "ты автор")
        repo.df("check", "10", code=1, message="хук не видел", who="выдуманный")
        repo.expect(accept(repo, "a", agent="sub1"), 0, "Приёмка слабая")

    def test_session_of_writing_subagent_is_author(self):
        repo = Repo(self); repo.write(".df/01-grill.md", WORK.replace(TEST, "true")); repo.df("check", code=0); repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        edit(repo, "result.py", "value = 1  # noqa\n", agent_id="sub1")
        flag = repo.df("flags", code=0).stdout.split()[0]; repo.df("run", "test", "--", "grep -q 1 result.py", code=0)
        repo.df("mutant", "П1", "result.py", "= 1", "= 0", "--", "grep -q 1 result.py", code=0); repo.df("check", "9", code=0)
        review(repo, flags=f"| Флаг | Решение |\n|---|---|\n| {flag} | законно: строка длинная из-за адреса |")
        repo.expect(accept(repo, "a"), 1, "ты автор"); repo.expect(accept(repo, "a", agent="sub2"), 0, "слабая")

    def test_other_program_is_strong(self):
        repo = self.work(); repo.df("run", "test", "--", f"{PYTHON} -B -c 'import result; assert result.value == 1'", code=0)
        repo.df("mutant", "баг", "result.py", "= 1", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0); review(repo)
        self.assertNotIn("слабая", repo.expect(accept(repo, "b", prog="codex"), 0, "пройдены").stdout)

    def test_flag_and_finding_must_be_answered(self):
        repo = self.ready(); edit(repo, "result.py", "value = 1  # noqa\n"); repo.df("run", "test", "--", TEST, code=0); repo.df("check", "9", code=0)
        flag = repo.df("flags", code=0).stdout.split()[0]
        review(repo, "| № | Балл | Находка | Решение |\n|---|---|---|---|\n| 1 | 8 | имя неясное | потом посмотрим |")
        out = accept(repo, "b").stderr
        self.assertIn(f"флаг {flag} открыт", out); self.assertIn("выше 5 только", out)
        review(repo, "| № | Балл | Находка | Решение |\n|---|---|---|---|\n| 1 | 3 | имя неясное | оставили |", f"| Флаг | Решение |\n|---|---|\n| {flag} | законно: строка длинная из-за адреса |")
        repo.expect(accept(repo, "b"), 0, "пройдены")

    def test_promised_command_is_run_here(self):
        repo = self.ready(); review(repo); repo.write(".df/01-grill.md", WORK.replace(TEST, f"{PYTHON} -c 'raise SystemExit(3)'")); repo.df("check", "1", code=0)
        repo.expect(accept(repo, "b"), 1, "код 3")

    def test_survived_break_is_a_question(self):
        repo = self.ready(); repo.df("mutant", "П1", "result.py", "value = 1", "value = 1  # то же", "--", TEST, code=1)
        repo.df("flags", code=0, message="поломка не поймана"); review(repo); repo.expect(accept(repo, "b"), 1, "поломка не поймана")

    def test_key_stops_commit_until_human(self):
        repo = Repo(self); repo.open_short(); edit(repo, "result.py", "value = '" + "AKIA" + "IOSFODNN7EXAMPLE'\n"); repo.git("add", "result.py")
        repo.expect(repo.run("git", "commit", "-qm", "ключ"), 1, "Похоже на ключ")
        repo.words("это не секрет, пример из документации"); repo.df("accept", "это не секрет", code=0)
        repo.git("commit", "-qm", "пример")

    def test_ci_wants_every_file_accepted(self):
        repo = self.ready(); repo.git("add", "-A"); repo.git("commit", "-qm", "без приёмки")
        repo.df("ci", "--base", repo.base, code=1, message="приёмку не проходил")
        review(repo); repo.expect(accept(repo, "b"), 0); repo.git("add", "-A"); repo.git("commit", "-qm", "принято")
        repo.df("ci", "--base", repo.base, code=0, message="CI зелёный")
        repo.git("checkout", "-q", "HEAD~1", "--", ".df"); repo.git("commit", "-qm", "вернул старую запись")
        repo.df("ci", "--base", repo.base, code=1)


class AnyHarnessTest(unittest.TestCase):
    def test_program_without_hooks(self):
        """Программа агента без хуков: приёмка и слово человека всё равно возможны, коммит держит git."""
        repo = Repo(self, kind=None); repo.df("init", script=repo.script, code=0); repo.git("add", "-A"); repo.git("commit", "-qm", "набор"); repo.env.pop("CLAUDECODE")
        env = {k: v for k, v in repo.env.items() if k != "DF_AGENT"}
        df = lambda *a, **k: subprocess.run([PYTHON, repo.root / ".df/df", *a], cwd=repo.root, env={**env, **k.pop("more", {})}, capture_output=True, text=True, **k)
        repo.write("result.py", "payment = 1\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "деньги"), 1, "приёмки не было")
        repo.write(".df/10-review.md", "Проверил: запускал с нулём, минусом и повтором, ответы как в README проекта\n## Находки\nнет\n\n## Готово, когда\n1. Считает: `python3 -c \"import result; assert result.payment\"`\n")
        self.assertIn("автор неизвестен", df("check", "10").stdout); repo.git("commit", "-qm", "деньги")
        self.assertIn("пишет человек сам", df("say", input="выкладывай").stderr)
        ours, theirs = pty.openpty(); self.addCleanup(os.close, ours); self.addCleanup(os.close, theirs); os.write(ours, "выкладывай\n".encode())
        self.assertIn("пишет человек сам", df("say", stdin=theirs, more={"CLAUDECODE": "1"}).stderr)      # агент в терминале всё равно не человек
        self.assertIn("слово 1", df("say", stdin=theirs).stdout)


if __name__ == "__main__":
    unittest.main()
