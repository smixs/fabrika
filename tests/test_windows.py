"""Native Windows with Git for Windows: what works differently there and used to let code past the lock."""
import os
from pathlib import Path
import subprocess
import time
import unittest

from support import PYTHON, Repo


@unittest.skipUnless(os.name == "nt", "Only for Windows.")
class WindowsTest(unittest.TestCase):
    def test_edit_of_the_same_length_is_seen(self):
        """ctime is the creation time there: it and the size stay the same after such an edit."""
        repo = Repo(self); file = repo.root / "result.py"
        repo.pre("Bash", command="python3 gen.py", code=0)
        file.write_bytes(file.read_bytes().replace(b"0", b"1"))
        repo.post("Bash", command="python3 gen.py", code=2, message="Code changed while the gates were closed")

    def test_paths_of_git_bash_and_powershell(self):
        """/c/work and C:\\work are the same folder, and PowerShell is a shell too."""
        repo = Repo(self); file = repo.root / "result.py"; bash = "/" + file.as_posix()[0].lower() + file.as_posix()[2:]
        for command in (f'echo x > "{bash}"', f'echo x > "{file.as_posix()}"'):
            repo.pre("Bash", command=command, cwd=repo.tmp, code=2)
        repo.pre(target=str(file), code=2); repo.pre(target=str(repo.root / ".df" / "gates.json"), code=2, message=".df/gates.json is edited only by")
        repo.pre("PowerShell", command="git commit --no-verify -m x", code=0)
        repo.pre("PowerShell", command="rm .df\\gates.json", code=2, message="service files")

    def test_hooks_without_real_python3(self):
        """python3 is the stub of the Store, the encoding is not UTF-8: the hooks still start and hold the commit."""
        repo = Repo(self); repo.env.pop("PYTHONUTF8"); stub = repo.tmp / "WindowsApps"; stub.mkdir()
        (stub / "python3").write_bytes(b"#!/bin/sh\necho Python was not found >&2; exit 49\n")
        repo.env["PATH"] = os.pathsep.join((str(stub), str(Path(PYTHON).parent), repo.env["PATH"]))
        repo.write("\u0444\u0430\u0439\u043b.py", "value = 1\n"); repo.git("add", "-A")
        repo.expect(repo.run("git", "commit", "-qm", "Code"), 1, "while the gates were closed: \u0444\u0430\u0439\u043b.py")

    def test_undo_with_autocrlf(self):
        """Git for Windows turns autocrlf on: the staged edit has other bytes than the file, undo takes it back all the same."""
        repo = Repo(self, kind=None); file = repo.root / "result.py"; file.write_bytes(b"value = 0\n"); repo.git("commit", "-qam", "LF")
        repo.git("config", "core.autocrlf", "true"); repo.df("init", "feature", "Result line", script=repo.script, code=0)
        repo.pre("Bash", command="python3 gen.py", code=0); file.write_bytes(b"value = 1\r\n")
        repo.post("Bash", command="python3 gen.py", code=2); repo.git("add", "result.py"); repo.df("undo", code=0)
        self.assertEqual(repo.git("diff", "--cached", "--name-only").stdout, "")

    def test_live_break_is_not_interrupted(self):
        """os.kill(pid, 0) is Ctrl+C there: the question must neither stop the process nor call it dead."""
        repo = Repo(self); p = subprocess.Popen([PYTHON, "-c", "import time; time.sleep(60)"]); self.addCleanup(p.kill)
        ask = "import runpy, sys; print(runpy.run_path(sys.argv[1])['running'](int(sys.argv[2])))"
        self.assertEqual(repo.run(PYTHON, "-c", ask, repo.script, p.pid).stdout.strip(), "True"); time.sleep(0.3); self.assertIsNone(p.poll())
        p.kill(); p.wait(); self.assertEqual(repo.run(PYTHON, "-c", ask, repo.script, p.pid).stdout.strip(), "False")


if __name__ == "__main__":
    unittest.main()
