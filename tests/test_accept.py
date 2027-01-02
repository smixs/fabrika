"""Gates 9 and 10: evidence for the code and a review by someone other than the author."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import os
import json
import shutil
import unittest

from support import GRILL, PYTHON, SOURCE, Repo

TEST = "python3 -B test_result.py"
WORK = GRILL.replace("python3 result.py", TEST)
REVIEW = """# Review
I read the spec and the code, ran the check, broke the starting value: the check turned red.
## Findings
{found}
## Flags
{flags}
"""
FOUND, FLAGGED = "| # | Score | Finding | Decision |\n|---|---|---|---|\n| 1 | {} | the name is unclear | {} |", "| Flag | Decision |\n|---|---|\n| {} | legitimate: the line is long because of the address |"
REVIEW_RU = """# Приёмка
Прочитал спецификацию и код, запустил проверку, сломал начальное значение: проверка покраснела.
## Находки
{found}
## Флаги
{flags}
"""
FOUND_RU, FLAGGED_RU = "| № | Балл | Находка | Решение |\n|---|---|---|---|\n| 1 | {} | имя неясное | {} |", "| Флаг | Решение |\n|---|---|\n| {} | законно: строка длинная из-за адреса |"
LIGHT = """I checked it: ran it with zero, minus and a repeat, the answers match the project README
## Findings
none

## Done when
1. It counts: `python3 -c "import result; assert result.payment"`
"""
LIGHT_RU = """Проверил: запускал с нулём, минусом и повтором, ответы как в README проекта
## Находки
нет

## Готово, когда
1. Считает: `python3 -c "import result; assert result.payment"`
"""


def review(repo, found="none", flags="none", paper=REVIEW):
    repo.write(".df/10-review.md", paper.format(found=found, flags=flags))


def accept(repo, who, agent=None, prog="claude"):
    """The reviewer runs check 10 as a plain command: the hook sees it before it starts."""
    data = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": ".df/df check 10"}, "session_id": who, "cwd": str(repo.root)}
    repo.expect(repo.run(PYTHON, repo.shared / "df", "hook", prog, data=json.dumps({**data, **({"agent_id": agent} if agent else {})}), who=who), 0)
    return repo.df("check", "10", who=who)


def edit(repo, f, body, **kw):
    repo.pre(target=f, code=0, **kw); repo.write(f, body); return repo.post(target=f, code=0, **kw)


class AcceptTest(unittest.TestCase):
    def work(self, kind="feature", red=True):
        """The bug is fixed in order: a red check, the edit, a green one, the break is caught."""
        repo = Repo(self, kind=kind); repo.write("other.py", "x = 0\n")
        edit_ok = "import result\nassert result.value == 1\n"
        if kind == "bug":
            repo.df("run", "test", "--", "python3 -B -c 'import result; assert result.value == 1'", code=0)
        from support import BUG
        repo.write(".df/01-grill.md", BUG.replace("python3 result.py", TEST) if kind == "bug" else WORK)
        repo.df("undo", "other.py"); repo.df("check", code=0, message="The code is open"); repo.hook("UserPromptSubmit", prompt="Go on.", code=0)
        edit(repo, "test_result.py", edit_ok)
        if red:
            repo.df("run", "test", "--", TEST, code=0, message="exit=1")
        edit(repo, "result.py", "value = 1\n")
        return repo

    def ready(self):
        repo = self.work("feature"); repo.df("run", "test", "--", TEST, code=0, message="exit=0")
        repo.df("check", "9", code=0, message="passed"); return repo

    def test_check_that_never_failed_proves_nothing(self):
        repo = self.work("feature", red=False)
        repo.df("run", "test", "--", TEST, code=0); repo.df("check", "9", code=1, message="has never been red")
        repo.df("run", "test", "--", "false || true", code=0); repo.df("check", "9", code=1, message="is always green")
        repo.df("run", "test", "--", TEST, code=0); repo.df("mutant", "R1", "result.py", "= 1", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0)

    def test_edit_after_run_or_acceptance_closes(self):
        repo = self.ready(); review(repo); repo.expect(accept(repo, "b"), 0, "passed")
        edit(repo, "result.py", "value = 1  # another way\n")
        repo.df("status", code=0, message="an accepted file changed: result.py"); repo.df("check", "9", code=1, message="the code changed after the run")

    def test_author_cannot_accept_himself(self):
        repo = self.work(); repo.df("run", "test", "--", "python3 -B -c 'import result; assert result.value == 1'", code=0)
        repo.df("mutant", "bug", "result.py", "= 1", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0); review(repo)
        repo.expect(accept(repo, "a"), 1, "you are the author")
        repo.df("check", "10", code=1, message="the hook did not see", who="invented")
        repo.expect(accept(repo, "a", agent="sub1"), 0, "The review is weak")

    def test_session_of_writing_subagent_is_author(self):
        repo = Repo(self); repo.write(".df/01-grill.md", WORK.replace(TEST, "true")); repo.df("check", code=0); repo.hook("UserPromptSubmit", prompt="Go on.", code=0)
        edit(repo, "result.py", "value = 1  # noqa\n", agent_id="sub1")
        flag = repo.df("flags", code=0).stdout.split()[0]; repo.df("run", "test", "--", "grep -q 1 result.py", code=0)
        repo.df("mutant", "R1", "result.py", "= 1", "= 0", "--", "grep -q 1 result.py", code=0); repo.df("check", "9", code=0)
        review(repo, flags=FLAGGED.format(flag))
        repo.expect(accept(repo, "a"), 1, "you are the author"); repo.expect(accept(repo, "a", agent="sub2"), 0, "The review is weak")

    def test_other_program_is_strong(self):
        repo = self.work(); repo.df("run", "test", "--", "python3 -B -c 'import result; assert result.value == 1'", code=0)
        repo.df("mutant", "bug", "result.py", "= 1", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0); review(repo)
        self.assertNotIn("The review is weak", repo.expect(accept(repo, "b", prog="codex"), 0, "passed").stdout)

    def test_flag_and_finding_must_be_answered(self):
        repo = self.ready(); edit(repo, "result.py", "value = 1  # noqa\n"); repo.df("run", "test", "--", TEST, code=0); repo.df("check", "9", code=0)
        flag = repo.df("flags", code=0).stdout.split()[0]
        for paper, none, found, flagged, later, left in ((REVIEW, "none", FOUND, FLAGGED, "we will look later", "left as is"), (REVIEW_RU, "нет", FOUND_RU, FLAGGED_RU, "потом посмотрим", "оставили")):
            review(repo, found.format(8, later), none, paper); out = accept(repo, "b").stderr
            self.assertIn(f"flag {flag} is open", out); self.assertIn("above 5 the only decision is", out)
            review(repo, found.format(3, left), flagged.format(flag), paper)
            repo.expect(accept(repo, "b"), 0, "passed")

    def test_promised_command_is_run_here(self):
        repo = self.ready(); review(repo); repo.write(".df/01-grill.md", WORK.replace(TEST, "python3 -c 'raise SystemExit(3)'")); repo.df("check", "1", code=0)
        repo.expect(accept(repo, "b"), 1, "code 3")

    def test_survived_break_is_a_question(self):
        repo = self.ready(); repo.df("mutant", "R1", "result.py", "value = 1", "value = 1  # same", "--", TEST, code=1)
        repo.df("flags", code=0, message="break not caught"); review(repo); repo.expect(accept(repo, "b"), 1, "break not caught")

    def test_key_stops_commit_until_human(self):
        repo = Repo(self); repo.open_short(); edit(repo, "result.py", "value = '" + "AKIA" + "IOSFODNN7EXAMPLE'\n"); repo.git("add", "result.py")
        repo.expect(repo.run("git", "commit", "-qm", "key"), 1, "Looks like a key")
        for said, quote in (("это не секрет, пример из документации", "это не секрет"), ("this is not a secret, an example from the documentation", "this is not a secret")):
            (repo.shared / "not_secret.json").unlink(missing_ok=True); repo.expect(repo.run("git", "commit", "-qm", "key"), 1, "Looks like a key")
            repo.words(said); repo.df("accept", quote, code=0); repo.expect(repo.run(PYTHON, repo.shared / "df", "git", "pre-commit"), 0)
        repo.git("commit", "-qm", "example")

    def test_update_from_the_russian_version(self):
        """The Russian version named and numbered things in Russian. After an update its records still hold, and nothing it had closed opens."""
        number = lambda kind, f, text: "Ф" + hashlib.sha256((kind + f + text).encode()).hexdigest()[:4]
        russian = Path(tempfile.mkdtemp()) / "df"; self.addCleanup(shutil.rmtree, russian.parent)
        russian.write_text(Path(os.environ.get("DF_TEST_BIN") or SOURCE).read_text(encoding="utf-8").replace('flag("secret"', 'flag("секрет"'), encoding="utf-8")
        repo = Repo(self); repo.open_short(); edit(repo, "result.py", "value = '" + "AKIA" + "IOSFODNN7EXAMPLE'\n"); repo.git("add", "result.py")
        repo.df("status", script=russian, code=0); self.assertEqual([q["kind"] for q in repo.state()["flags"]], ["секрет"])
        repo.expect(repo.run("git", "commit", "-qm", "key"), 1, "Looks like a key")
        (repo.shared / "not_secret.json").write_text(json.dumps([number("секрет", "result.py", "похоже на ключ")])); repo.git("commit", "-qm", "example")
        repo = self.ready(); edit(repo, "result.py", "value = 1  # noqa\n"); repo.df("run", "test", "--", TEST, code=0); repo.df("check", "9", code=0)
        review(repo, "нет", FLAGGED_RU.format(number("проверка заглушена", "result.py", "noqa")), REVIEW_RU); repo.expect(accept(repo, "b"), 0, "passed")
        repo = Repo(self); repo.words("пропустить ворота 1"); repo.df("skip", "1", "пропустить ворота 1", code=0); log = repo.root / ".df/skips.log"
        log.write_text(log.read_text(encoding="utf-8").replace("\tgate 1\t“пропустить ворота 1”", "\tворота 1\t«пропустить ворота 1»"), encoding="utf-8")
        edit(repo, "result.py", "value = 1\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "skipped")
        repo.df("ci", "--base", repo.base, message="SKIPPED, the human's words: “пропустить ворота 1”", code=1)
        log.write_text(log.read_text(encoding="utf-8").replace("ворота 1\t", "ворота 2\t"), encoding="utf-8"); repo.df("ci", "--base", repo.base, message="gate 1: skips.log has no such skip", code=1)

    def test_ci_wants_every_file_accepted(self):
        repo = self.ready(); repo.git("add", "-A"); repo.git("commit", "-qm", "no review")
        repo.df("ci", "--base", repo.base, code=1, message="was not reviewed in this form")
        review(repo); repo.expect(accept(repo, "b"), 0); repo.git("add", "-A"); repo.git("commit", "-qm", "accepted")
        repo.df("ci", "--base", repo.base, code=0, message="CI is green")
        repo.git("checkout", "-q", "HEAD~1", "--", ".df"); repo.git("commit", "-qm", "brought the old record back")
        repo.df("ci", "--base", repo.base, code=1)


    def test_not_sure_is_an_answer(self):
        """The reviewer could not check something: no number to invent. It is not accepted, and it is not a finding for the author."""
        repo = Repo(self, kind=None); repo.df("init", script=repo.script, code=0); repo.git("add", "-A"); repo.git("commit", "-qm", "kit"); edit(repo, "result.py", "payment = 1\n"); repo.git("add", "-A")
        for paper, none, found, said in ((LIGHT, "none", FOUND, "not sure"), (LIGHT, "none", FOUND, "`Not\u00a0 sure`"), (LIGHT_RU, "нет", FOUND_RU, "Не уверен")):
            repo.write(".df/10-review.md", paper.replace(f"\n{none}\n", "\n" + found.format(said, "there was no key of the bank") + "\n")); out = accept(repo, "b"); repo.expect(out, 1, "neither accepted nor a finding: get what was missing (there was no key of the bank)")
            self.assertNotIn("above 5", out.stdout + out.stderr); repo.expect(repo.run("git", "commit", "-qm", "money"), 1, "there was no review")
        for gap in ("\n", "\n\n"):           # a row without the first line is a row too
            repo.write(".df/10-review.md", LIGHT.replace("\nnone\n", "\n" + FOUND.format(4, "left as is").replace("| 1", "  | 1") + gap + "2 | not sure | the bank | there was no key |\n")); repo.expect(accept(repo, "b"), 1, "holds one table")
        repo.write(".df/10-review.md", LIGHT); repo.expect(accept(repo, "b"), 0, "passed")
        skill = (Path(__file__).resolve().parents[1] / "skills/acceptance/SKILL.md").read_text(encoding="utf-8"); self.assertIn("`not sure`", skill.split("## A finding")[1].split("\n## ")[0])


class AnyHarnessTest(unittest.TestCase):
    def test_program_without_hooks(self):
        """An agent program without hooks: the review and the human's word are still possible, git holds the commit."""
        repo = Repo(self, kind=None); repo.df("init", script=repo.script, code=0); repo.git("add", "-A"); repo.git("commit", "-qm", "kit"); repo.env.pop("CLAUDECODE")
        env = {k: v for k, v in repo.env.items() if k != "DF_AGENT"}
        df = lambda *a, **k: subprocess.run([PYTHON, repo.root / ".df/df", *a], cwd=repo.root, env={**env, **k.pop("more", {})}, capture_output=True, encoding="utf-8", **k)
        repo.write("result.py", "payment = 1\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "money"), 1, "there was no review")
        for paper in (LIGHT_RU, LIGHT):
            shutil.rmtree(repo.root / ".df/archive", ignore_errors=True); repo.expect(repo.run("git", "commit", "-qm", "money"), 1, "there was no review")
            repo.write(".df/10-review.md", paper); self.assertIn("the author is unknown", df("check", "10").stdout)
        repo.git("commit", "-qm", "money")
        for said in ("выкладывай", "ship it"):
            self.assertIn("the human writes this in person", df("say", input=said).stderr)
        if os.name == "nt":
            return                           # there is no pseudo-terminal to type the word in
        import pty
        ours, theirs = pty.openpty(); self.addCleanup(os.close, ours); self.addCleanup(os.close, theirs); os.write(ours, "выкладывай\n".encode())
        self.assertIn("the human writes this in person", df("say", stdin=theirs, more={"CLAUDECODE": "1"}).stderr)      # an agent in a terminal is still not a human
        self.assertIn("word 1", df("say", stdin=theirs).stdout)


if __name__ == "__main__":
    unittest.main()
