"""A break with restore: caught, not caught, the process killed, someone else's edit on top."""
import json
import signal
import subprocess
import time
import unittest

from support import PYTHON, Repo

CHECK = f"{PYTHON} -c 'import result; assert result.value == 0'"


class BreakTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(self)
        self.file = self.repo.root / "result.py"

    def test_caught(self):
        self.repo.df("mutant", "R1", "result.py", "= 0", "= 1", "--", CHECK, code=0, message="Break caught")
        self.assertEqual(self.file.read_text(), "value = 0\n")
        self.repo.df("mutant", "R1", "result.py", "value = 0", "value = 0  # same", "--", CHECK, code=1, message="NOT CAUGHT")
        self.assertEqual(self.repo.git("status", "--porcelain", "--", "result.py").stdout, "")

    def test_wrong_break_is_refused(self):
        for old, new, cmd, want in (("no such text", "x", CHECK, "occurs 0"), ("= 0", "= (", CHECK, "cannot be parsed"), ("= 0", "= 1", "false", "red even before the break")):
            self.repo.df("mutant", "R1", "result.py", old, new, "--", cmd, code=1, message=want)

    def broken(self):
        """A process in the middle of a break."""
        p = subprocess.Popen([PYTHON, self.repo.root / ".df/df", "mutant", "R1", "result.py", "= 0", "= 1", "--", "grep -q 0 result.py || sleep 30"], cwd=self.repo.root,
                             env={**self.repo.env, "DF_AGENT": "a"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(200):
            if self.file.read_text() == "value = 1\n":
                return p
            time.sleep(0.05)
        self.fail("the break did not start")

    def stop(self, p):
        import os
        os.killpg(p.pid, signal.SIGKILL); p.wait()

    def test_neighbour_has_no_debt_and_killed_process_heals(self):
        p = self.broken()
        self.repo.pre("Bash", command="python3 x.py", who="b", code=0); self.repo.post("Bash", command="python3 x.py", who="b", code=0)
        self.assertEqual(self.repo.state()["debt"], {})
        self.repo.git("add", "result.py")
        self.repo.expect(self.repo.run("git", "commit", "-qm", "foreign code"), 1, "broken code")
        self.stop(p)
        self.repo.post("Bash", command="python3 x.py", who="b", code=0)
        self.assertEqual(self.file.read_text(), "value = 0\n")
        self.assertEqual(self.repo.state()["debt"], {})

    def test_foreign_edit_over_break_survives(self):
        p = self.broken(); self.stop(p)
        self.file.write_text("value = 7\n"); self.repo.df("status", code=0)
        self.assertEqual(self.file.read_text(), "value = 7\n")
        self.assertIn("the previous text", (self.repo.shared / "journal.log").read_text())


if __name__ == "__main__":
    unittest.main()
