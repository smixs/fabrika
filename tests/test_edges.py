"""Small promises that random breaks of bin/df slipped past: each test here turned one of them red."""
import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

from support import GRILL, PYTHON, SOURCE, Repo


class EdgesTest(unittest.TestCase):
    def test_help_is_not_an_error_and_a_typo_is(self):
        repo = Repo(self)
        for args, code in (((), 0), (("help",), 0), (("--help",), 0), (("chek",), 1)):
            with self.subTest(args):
                repo.df(*args, code=code, message="development gates")

    def test_a_folder_without_commits_gets_one_step_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            go = lambda: subprocess.run([PYTHON, os.environ.get("DF_TEST_BIN") or str(SOURCE), "init"], cwd=tmp, env={**os.environ, "PWD": tmp}, capture_output=True, encoding="utf-8")
            r = go(); self.assertEqual((r.returncode, "First: git init" in r.stderr), (1, True), r.stderr); git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True); r = go(); self.assertEqual((r.returncode, "First: git commit --allow-empty -m start" in r.stderr, os.listdir(tmp)), (1, True, [".git"]), r.stderr)
            subprocess.run([*git, "commit", "--allow-empty", "-qm", "start"], cwd=tmp, check=True); r = go(); self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue(Path(tmp, ".df/df").exists())

    def test_doctor_says_when_the_hook_fired(self):
        repo = Repo(self); (repo.shared / "alive.json").unlink(missing_ok=True)
        self.assertIn("NO     claude: the hook fires here", repo.df("doctor").stdout)          # nothing fired yet: an answer, not a crash
        repo.pre("Read", code=0); out = repo.df("doctor").stdout
        self.assertRegex(out, r"ok     claude: the hook fires here, \S*\d"); self.assertIn("NO     codex: the hook fires here", out)

    def test_nobody_answers_their_own_question(self):
        repo = Repo(self); repo.df("note", "--reply", "Which format?", code=0)
        repo.df("note", "--answer", "1", "Any.", code=1, message="someone else answers your question")
        repo.df("note", "--answer", "1", "One line.", who="b", code=0)
        repo.df("note", "--answer", "1", "Again.", who="b", code=1, message="there is no note 1 waiting")

    def test_deleted_gates_are_not_a_fresh_project(self):
        repo = Repo(self); (repo.root / ".df/gates.json").unlink(); repo.df("note", "hello", code=1, message="no work has started in this branch")
        repo = Repo(self); repo.git("add", ".df/gates.json"); (repo.root / ".df/gates.json").unlink()
        repo.df("note", "hello", code=1, message="deleted or edited around the script")
        repo.expect(repo.run(PYTHON, repo.shared / "df", "undo"), 0, "Brought back .df/gates.json")

    def test_undo_without_gates_does_not_ask_for_them(self):
        repo = Repo(self); (repo.root / ".df/gates.json").unlink()
        self.assertNotIn("Brought back .df/gates.json", (p := repo.df("undo", code=0)).stdout + p.stderr)

    def test_a_hint_is_said_once(self):
        repo = Repo(self, kind=None); repo.df("init", script=repo.script, code=0); repo.hook("UserPromptSubmit", prompt="Add the payment.", code=0); said = []
        for n in (1, 2, 3):
            repo.pre(target="payment.py", code=0); repo.write("payment.py", f"def charge(card, amount):\n    return pay(card, amount * {n})\n"); said.append("The change touches money" in repo.post(target="payment.py", code=0).stdout)
        self.assertEqual(said, [True, False, False])
        repo.pre(target="payment.py", code=0); repo.write("payment.py", "def charge(card, amount):\n    return pay(card, amount)\n" + "".join(f"x{n} = {n}\n" for n in range(300))); out = repo.post(target="payment.py", code=0).stdout
        self.assertIn("already over", out); self.assertNotIn("The change touches money", out)          # a new hint does not repeat the old one

    def test_only_a_release_counts_from_the_last_release(self):
        for kind in ("new", "feature"):
            with self.subTest(kind):
                repo = Repo(self, kind=None); first = repo.base; repo.write("result.py", "value = 2\n"); repo.git("commit", "-qam", "Second"); second = repo.git("rev-parse", "HEAD").stdout.strip()
                repo.df("init", kind, "Result line", script=repo.script, code=0); (repo.shared / "release.json").write_text(json.dumps({"version": first}), encoding="utf-8")
                repo.hook("UserPromptSubmit", prompt="Let us begin.", code=0); repo.alive(); repo.write(".df/01-grill.md", GRILL); repo.df("check", "1")
                self.assertEqual(json.loads((repo.root / ".df/gates.json").read_text(encoding="utf-8"))["work"]["base"], first if kind == "feature" else second)

    def test_reading_is_not_changing_the_code(self):
        d = runpy.run_path(os.environ.get("DF_TEST_BIN") or str(SOURCE)); repo = Repo(self, kind=None)
        for words, calm in ((["git", "log", "-3"], True), (["git", "diff"], True), (["cat", "result.py"], True), (["git", "checkout", "result.py"], False), (["make", "log"], False),
                            (["find", ".", "-name", "x"], True), (["find", ".", "-exec", "cat", "{}", ";"], True), (["find", ".", "-exec", "sed", "-i", "s/0/1/", "{}", ";"], False)):
            with self.subTest(words):
                self.assertIs(d["harmless"]([(words, [])], repo.root), calm)

    def test_note_numbers_do_not_start_over_with_new_work(self):
        repo = Repo(self); repo.df("note", "one", code=0); repo.df("note", "two", code=0)
        last = lambda: json.loads((repo.shared / "trail.jsonl").read_text(encoding="utf-8").splitlines()[-1])["n"]
        was = last(); repo.df("init", code=0); repo.df("init", "feature", "Next", code=0); repo.df("note", "three", code=0)
        self.assertGreater(last(), was)

    def test_a_rule_covers_only_its_own_trait(self):
        d = runpy.run_path(os.environ.get("DF_TEST_BIN") or str(SOURCE)); table = "| # | Rule | Trait | Check |\n|---|---|---|---|\n| R1 | A payment is charged once | money | a |\n| R2 | Оплата не списывается дважды | деньги | b |\n| R3 | The output is one line | none | c |\n"
        self.assertEqual({n: r[1] for n, r in d["rules"](SimpleNamespace(text=lambda f: table)).items()}, {"R1": {"money"}, "R2": {"money"}, "R3": set()})

    def test_repeated_break_that_slips_by_is_an_error(self):
        repo = Repo(self); repo.write("check.py", "import result\nassert result.value == 0\n"); check = f"{shlex.quote(Path(PYTHON).as_posix())} check.py"
        repo.df("mutant", "R1", "result.py", "value = 0", "value = 1", "--", check, code=0); repo.df("mutant", code=0)
        repo.write("check.py", "import result\n"); repo.df("mutant", code=1, message="NOT CAUGHT")

    def test_the_runner_is_red_when_something_did_not_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in (("run.py", Path(__file__).with_name("run.py").read_text(encoding="utf-8")), ("test_good.py", "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n")):
                Path(tmp, name).write_text(text, encoding="utf-8")
            go = lambda *a, **env: subprocess.run([PYTHON, "-B", "run.py", *a], cwd=tmp, env={**os.environ, **env}, capture_output=True, encoding="utf-8")
            for args, env, code, said in (((), {}, 0, "1 of 1 tests, red 0"), (("test_good.",), {}, 0, "red 0"), (("test_good.", "test_typo."), {}, 1, "test_typo."), ((), {"DF_JOBS": "0"}, 2, "DF_JOBS is")):
                with self.subTest(args=args, env=env):
                    r = go(*args, **env); self.assertEqual((r.returncode, said in r.stdout), (code, True), r.stdout + r.stderr)
            Path(tmp, "test_bad.py").write_text("import nosuchmodule\n", encoding="utf-8"); r = go("test_good."); self.assertEqual((r.returncode, "nosuchmodule" in r.stdout), (1, True), r.stdout)


if __name__ == "__main__":
    unittest.main()
