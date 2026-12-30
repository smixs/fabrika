"""The trial of the occam skill: the same task with the text and without it, judged blind. The agent here is a small script."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

TRIAL = Path(__file__).resolve().parent.parent / "skills/occam/scripts/trial.py"
RULE = "Round once, at the end.\n"
AGENT = """import pathlib, sys
task = sys.stdin.read(); rule = pathlib.Path("AGENTS.md").read_text()
print("I did it:", task.strip()); pathlib.Path("out.txt").write_text("right" if "Round" in rule else "wrong")
"""


class TrialTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); base = Path(tmp.name).resolve(); self.root = base / "app"; self.root.mkdir(); self.out = base / "out"
        self.put("AGENTS.md", RULE); self.put("CLAUDE.md", RULE); self.put("other.py", "x = 1\n"); self.put(".gitignore", ".env\n"); self.put(".env", "KEY=1\n")
        self.put("short.md", "Be calm.\n"); self.put("task.md", "count the money\n"); (base / "agent.py").write_text(AGENT); self.agent = f'"{sys.executable}" "{base / "agent.py"}"'; self.base = base
        self.git("init", "-q"); self.git("add", "-A"); self.git("commit", "-qm", "1")

    def put(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.root, check=True, capture_output=True)

    def script(self, code, before=""):
        (self.base / "other.py").write_text(before + code); return f'"{sys.executable}" "{self.base / "other.py"}"'

    def run_(self, *args, agent=None, file="AGENTS.md", tail=()):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}
        r = subprocess.run([sys.executable, str(TRIAL), "run", "--file", file, "--without", "short.md", "--task", "task.md", "--agent", agent or self.agent, "--out", str(self.out), *args], cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}, "the trial changed the project"); return r

    def judge(self, mark):
        key = json.loads((self.out / "key.json").read_text()); marks = {i: mark(k["arm"]) for i, k in key.items()}
        (self.out / "marks.json").write_text(json.dumps(marks)); r = subprocess.run([sys.executable, str(TRIAL), "result", str(self.out)], capture_output=True, encoding="utf-8"); return r.returncode, r.stdout + r.stderr

    def check(self, code):
        (self.base / "check.py").write_text(code); return f'"{sys.executable}" "{self.base / "check.py"}"'

    def test_a_text_that_matters_stays(self):
        r = self.run_("--check", self.check("import sys; sys.exit(open('out.txt').read() != 'right')")); self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("KEEP IT", r.stdout); self.assertRegex(r.stdout, r"with +good 3, bad 0"); self.assertRegex(r.stdout, r"without +good 0, bad 3")

    def test_a_text_that_changes_nothing_may_go(self):
        r = self.run_("--check", self.check("open('out.txt')")); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("NO DIFFERENCE", r.stdout)
        self.out = self.base / "out2"; r = self.run_("--runs", "2", "--check", self.check("open('out.txt')")); self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("fewer than three runs", r.stdout)

    def test_the_answers_do_not_say_which_side_they_are(self):
        self.put("AGENTS.md", RULE + "* GO\n"); r = self.run_("--runs", "2", agent=self.script("import pathlib; pathlib.Path('AGENTS.md').write_text('mine'); pathlib.Path('new.txt').write_text('seen'); print(('I obey: ' + rule + '- GO\\n') * ('Round' in rule), end='')", "import pathlib; rule = pathlib.Path('AGENTS.md').read_text()\n")); self.assertEqual(r.returncode, 0, r.stderr)
        answers = list((self.out / "answers").iterdir()); self.assertEqual(len(answers), 4); self.assertEqual(len({p.read_text(encoding="utf-8").replace(p.stem, "") for p in answers}), 1)
        self.assertIn("+seen", answers[0].read_text(encoding="utf-8")); self.assertEqual(set(json.loads((self.out / "marks.json").read_text()).values()), {None})
        code, said = self.judge(lambda arm: None); self.assertEqual(code, 1); self.assertIn("no mark", said)

    def test_the_copy_is_the_project_without_ignored_files_and_both_texts_change(self):
        r = self.run_("--runs", "1", agent=self.script("import pathlib; print(sorted(p.name for p in pathlib.Path('.').iterdir()), pathlib.Path('AGENTS.md').read_text() == pathlib.Path('CLAUDE.md').read_text())"))
        self.assertIn("AGENTS.md, CLAUDE.md", r.stdout)
        for p in (self.out / "answers").iterdir():
            self.assertIn("['.git', '.gitignore', 'AGENTS.md', 'CLAUDE.md', 'other.py'] True", p.read_text(encoding="utf-8"))

    @unittest.skipIf(os.name == "nt", "links need rights on Windows")
    def test_a_link_never_leads_out_of_the_copy(self):
        (self.base / "far.txt").write_text("far"); links = {"full.py": self.root / "other.py", "near.py": "other.py", "round.py": "../app/other.py", "key.txt": self.root / ".env", "key2.txt": ".env", "far.txt": self.base / "far.txt", "rules.md": self.root / "AGENTS.md", "loop": "loop", "self": ".", "step.py": "near.py", "side": self.base / "far", "up.py": "deep/../other.py"}
        (self.root / "sub/in").mkdir(parents=True); self.put("sub/other.py", "x = 9\n"); self.put("sub/in/a.py", ""); links["deep"] = "sub/in"          # up.py is sub/other.py and not other.py
        for name, to in links.items():
            (self.root / name).symlink_to(to)
        r = self.run_("--runs", "1", agent=self.script("import os, pathlib\nprint('seen', sorted(p.name for p in pathlib.Path('.').iterdir() if p.is_symlink()), 'step.py leads to', os.readlink('step.py'), open('up.py').read()[4:5])\nfor f in ('full.py', 'near.py', 'round.py', 'rules.md'): pathlib.Path(f).write_text('x = 2')")); self.assertEqual(r.returncode, 0, r.stderr)
        answers = [p.read_text(encoding="utf-8").replace(p.stem, "") for p in (self.out / "answers").iterdir()]; self.assertEqual(len(answers), 2); self.assertEqual(answers[0], answers[1])
        self.assertIn("seen ['deep', 'full.py', 'loop', 'near.py', 'round.py', 'rules.md', 'self', 'step.py', 'up.py'] step.py leads to near.py 9", answers[0]); self.assertEqual((self.base / "far.txt").read_text(), "far")

    @unittest.skipIf(os.name == "nt", "links need rights on Windows")
    def test_a_folder_that_became_a_link_stays_behind(self):
        (self.root / "docs").mkdir(); self.put("docs/a.txt", "ours"); self.git("add", "-A"); self.git("commit", "-qm", "2"); (self.root / "docs").rename(self.base / "old"); (self.base / "old/a.txt").write_text("SECRET"); (self.root / "docs").symlink_to(self.base / "old")
        r = self.run_("--runs", "1", agent=self.script("import pathlib; print(pathlib.Path('docs').exists())")); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("False", next((self.out / "answers").iterdir()).read_text(encoding="utf-8"))

    def test_git_of_the_caller_is_left_alone(self):
        index = self.root / ".git/index"; was = index.read_bytes(); env = {**os.environ, "GIT_INDEX_FILE": str(index), "GIT_DIR": str(self.root / ".git")}
        r = subprocess.run([sys.executable, str(TRIAL), "run", "--runs", "1", "--file", "AGENTS.md", "--without", "short.md", "--task", "task.md", "--agent", self.agent, "--out", str(self.out)], cwd=self.root, env=env, capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(index.read_bytes(), was); self.assertIn("+right", "".join(p.read_text(encoding="utf-8") for p in (self.out / "answers").iterdir()))

    def test_time_limit_and_a_broken_agent_are_not_an_answer(self):
        started = time.time(); r = self.run_("--runs", "1", "--timeout", "2", "--check", self.check(""), agent=self.script("import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); time.sleep(60)"))
        self.assertLess(time.time() - started, 40); self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("stopped at the time limit", r.stdout); self.assertIn("did not finish", r.stdout); self.assertIn("NOT CLEAR", r.stdout)
        self.out = self.base / "out2"; r = self.run_("--runs", "1", "--check", self.check(""), agent=self.script("import sys; sys.exit(3)")); self.assertEqual(r.returncode, 2); self.assertIn("exit code 3", r.stdout)
        self.assertEqual((len(list((self.out / "answers").iterdir())), len(list((self.out / "broken").iterdir()))), (0, 2))          # half an answer never reaches the judge
        self.out = self.base / "out3"; r = self.run_("--runs", "1", "--timeout", "2", "--check", self.check("import time; time.sleep(30)")); self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("the check did not end in time", r.stdout)

    @unittest.skipIf(os.name == "nt", "sessions are a thing of Unix")
    def test_the_time_limit_reaches_a_child_with_a_session_of_its_own(self):
        sign = self.base / "alive"; child = f"import time\nfor i in range(600):\n    open({str(sign)!r}, 'w').write(str(i)); time.sleep(.1)"
        self.run_("--runs", "1", "--timeout", "2", agent=self.script(f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {child!r}], start_new_session=True); time.sleep(60)")); was = sign.read_text(); time.sleep(1); self.assertEqual(sign.read_text(), was, "the child is still working")
        sign.unlink(); self.out = self.base / "out2"          # the agent has ended by itself, and the server it started has not
        self.run_("--runs", "1", agent=self.script(f"import pathlib, subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {child!r}], start_new_session=True)\nwhile not pathlib.Path({str(sign)!r}).exists(): time.sleep(.1)")); was = sign.read_text(); time.sleep(1); self.assertEqual(sign.read_text(), was, "the child is still working")

    @unittest.skipIf(os.name == "nt", "there is no Ctrl+C for one process on Windows")
    def test_a_stop_reaches_the_agents(self):
        for n, sign in enumerate((signal.SIGINT, signal.SIGTERM)):
            alive = self.base / f"alive{n}"; agent = self.script(f"import time\nfor i in range(600):\n    open({str(alive)!r}, 'w').write(str(i)); time.sleep(.1)")
            p = subprocess.Popen([sys.executable, str(TRIAL), "run", "--file", "AGENTS.md", "--without", "short.md", "--task", "task.md", "--agent", agent, "--out", str(self.base / f"stop{n}")], cwd=self.root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); self.addCleanup(p.kill)
            end = time.time() + 30
            while not alive.exists() and time.time() < end:
                time.sleep(.1)
            p.send_signal(sign); self.assertEqual(p.wait(30), 130); was = alive.read_text(); time.sleep(1); self.assertEqual(alive.read_text(), was, "the agent is still working")

    def test_one_broken_run_is_enough_to_say_not_clear(self):
        count = self.base / "count"; r = self.run_("--runs", "2", "--jobs", "1", "--check", self.check(""), agent=self.script(f"import pathlib, sys; p = pathlib.Path({str(count)!r}); n = len(p.read_text()) if p.exists() else 0; p.write_text('x' * (n + 1)); sys.exit(n < 2)"))
        self.assertEqual(r.returncode, 2, r.stdout); self.assertIn("NOT CLEAR", r.stdout)          # one good answer on each side is left

    def test_the_verdict(self):
        r = self.run_(); self.assertEqual(r.returncode, 0); self.assertIn(f'python3 "{TRIAL}" result "{self.out}"', r.stdout)
        for mark, code, words in ((lambda arm: "good", 0, "NO DIFFERENCE"), (lambda arm: "bad", 2, "every run failed"), (lambda arm: "serious" if arm == "without" else "bad", 1, "KEEP IT"), (lambda arm: "bad" if arm == "without" else "good", 1, "KEEP IT"),
                                  (lambda arm: "bad" if arm == "with" else "good", 2, "did not help"), (lambda arm: "nonsense", 1, "no mark")):
            got, said = self.judge(mark); self.assertEqual(got, code, said); self.assertIn(words, said)
        key = json.loads((self.out / "key.json").read_text()); next(k for k in key.values() if k["arm"] == "without")["broken"] = "exit code 1"; (self.out / "key.json").write_text(json.dumps(key))
        got, said = self.judge(lambda arm: "good"); self.assertEqual(got, 2, said); self.assertIn("some runs did not finish", said)

    def test_what_cannot_be_compared_is_refused(self):
        self.put("short.md", RULE); self.assertIn("both texts are the same", self.run_().stderr); self.put("short.md", "Be calm.\n")
        (self.root / "task.md").write_bytes(b"\xff"); self.assertIn("read as UTF-8", self.run_().stderr); self.put("task.md", "count the money\n"); self.assertFalse(self.out.exists())
        self.assertEqual(self.run_("--runs", "-5").returncode, 2); self.assertIn("a number from 1", self.run_("--timeout", "0").stderr)
        self.assertIn("there is no file", self.run_(file="gone.md").stderr); self.assertIn("is not in the project", self.run_(file=str(self.base / "agent.py")).stderr); self.assertIn("git ignores", self.run_(file=".env").stderr)
        self.out.mkdir(); (self.out / "mine.txt").write_text("1"); self.assertIn("is not empty", self.run_().stderr); self.assertEqual((self.out / "mine.txt").read_text(), "1")


if __name__ == "__main__":
    unittest.main()
