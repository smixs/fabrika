"""A temporary repository with the real df commands and hooks."""
import atexit
from functools import lru_cache
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from threading import Lock


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
SOURCE = ROOT / "bin/df"
SEED_LOCK = Lock()
QUOTE = "skip gate 1"
GRILL = """## What we build
We remove the extra space when the result is printed.
## Done when
The command `python3 result.py` prints exactly one line.
## Question
no choice: the source example sets the format of the result.
"""
BUG = """## Reproduction
On the source example the result equals zero.
## Cause
The file result.py sets a wrong initial value.
## Affected places
The command that reads the result uses the same variable.
""" + GRILL

ADR = """# Printing the result
We take the initial value from the example of the input file.
## Rejected
- Asking for the value at every start: it takes longer than one command.
## Consequences
- We check the printed line on the source example in a temporary folder.
"""

RULE = """| # | Rule | Trait | Check |
|---|---|---|---|
| R1 | The value stays inside the allowed range | money | Example!Limit |
"""

MODEL = r"""---- MODULE Tiny ----
EXTENDS Naturals
CONSTANT Broken
VARIABLE x
Init == x = 0
Next == x' = IF x = 10 THEN 0 ELSE x + 1
Limit == x <= 10
====
"""
CFG = "INIT Init\nNEXT Next\nCONSTANT Broken = FALSE\nINVARIANT Limit\n"


@lru_cache(maxsize=1)
def bare():
    """The script alone, without the skills folder next to it: test projects do not need copies of 65 skills, test_kit installs them."""
    storage = tempfile.TemporaryDirectory(); atexit.register(storage.cleanup)
    path = Path(storage.name) / "bin/df"; path.parent.mkdir(); shutil.copyfile(SOURCE, path)
    return path


@lru_cache(maxsize=1)
def windows():
    """What a program needs on Windows to start at all, and a python3 for the commands in the papers: there it is often a stub of the Store."""
    storage = tempfile.TemporaryDirectory(); atexit.register(storage.cleanup)
    (Path(storage.name) / "python3").write_bytes(f'#!/bin/sh\nexec "{Path(PYTHON).as_posix()}" "$@"\n'.encode())
    sh = Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()).parents[2] / "usr/bin"
    return {**{k: os.environ[k] for k in ("SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP") if k in os.environ},
            "PATH": os.pathsep.join((storage.name, str(sh), os.environ["PATH"]))}


def kill(p):
    """Kill the process with everything it started."""
    if p.poll() is not None:
        return
    if os.name == "nt":
        code = subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True).returncode
        if code not in (0, 128):          # 128: one of the children ended by itself before its turn came
            raise RuntimeError(f"taskkill: code {code}")
    else:
        os.killpg(p.pid, signal.SIGKILL)
    p.wait(20)


def tla_jar():
    for candidate in (
        os.environ.get("TLA_JAR"),
        "~/.local/share/tla/tla2tools.jar",
        "~/.df/tla2tools.jar",
        "~/tla2tools.jar",
    ):
        if candidate and (path := Path(candidate).expanduser()).is_file():
            return path.resolve()


def tla_environment(test):
    java = shutil.which("java")
    if not java or subprocess.run([java, "-version"], capture_output=True, timeout=5).returncode:
        test.skipTest("There is no working Java to run TLC.")
    jar = tla_jar()
    if not jar:
        test.skipTest("There is no tla2tools.jar to run TLC. Set TLA_JAR.")
    return java, jar


@lru_cache(maxsize=1)
def seed(env):
    """The same first commit for independent temporary repositories."""
    storage = tempfile.TemporaryDirectory()
    atexit.register(storage.cleanup)
    root = Path(storage.name)
    env = {**dict(env), "HOME": storage.name, "XDG_CONFIG_HOME": storage.name}
    (root / "result.py").write_text("value = 0\n", encoding="utf-8")
    for args in (("init", "-q", "--template="), ("add", "result.py"), ("commit", "-qm", "Start")):
        subprocess.run(["git", *args], cwd=root, env=env, check=True,
                       capture_output=True, timeout=15)
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root,
                                   env=env, text=True, timeout=15).strip()
    return storage, base


class Repo:
    def __init__(self, test, kind="feature", title="Result line"):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "repo"
        home = self.tmp / "home"
        home.mkdir()
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
            "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
            "CLAUDE_CONFIG_DIR": str(home / "claude"),
            "CLAUDECODE": "1",
            "TMPDIR": str(self.tmp),
            "JAVA_TOOL_OPTIONS": "-XX:ActiveProcessorCount=2 -Xmx256m",
            "PYTHONUTF8": "1",
        }
        if os.name == "nt":
            self.env.update(windows(), USERPROFILE=str(home))
        if jar := tla_jar():
            self.env["TLA_JAR"] = str(jar)
        self.transcript = home / "claude" / "session.jsonl"
        self.transcript.parent.mkdir()
        self.shared = self.root / ".git/df"
        self.script = Path(os.environ.get("DF_TEST_BIN") or bare()).resolve()
        self.test = test
        seed_env = tuple((k, v) for k, v in self.env.items() if k.startswith("GIT_") or k == "PATH")
        with SEED_LOCK:
            storage, self.base = seed(seed_env)
        shutil.copytree(storage.name, self.root)
        if kind:
            self.df("init", kind, title, script=self.script, code=0)
            self.hook("UserPromptSubmit", prompt="Let us begin.", code=0)
            self.alive()

    def run(self, *args, cwd=None, who="a", data=""):
        return subprocess.run([str(a) for a in args], cwd=cwd or self.root,
                              env={**self.env, "DF_AGENT": who}, input=data,
                              capture_output=True, encoding="utf-8", timeout=60)

    def expect(self, proc, code, message=None):
        output = proc.stdout + proc.stderr
        where = f"{proc.args!r} -> {proc.returncode}\n{output}"
        self.test.assertEqual(proc.returncode, code, where)
        if message:
            self.test.assertIn(message, output, where)
        return proc

    def git(self, *args):
        return self.expect(self.run("git", *args), 0)

    def df(self, *args, code=None, message=None, who="a", script=None):
        proc = self.run(PYTHON, script or self.root / ".df/df", *args, who=who)
        return self.expect(proc, code, message) if code is not None else proc

    def hook(self, event, tool="", *, who="a", cwd=None, run_from=None,
             code=None, message=None, **fields):
        data = {"hook_event_name": event, "tool_name": tool, "session_id": who,
                "cwd": str(cwd or self.root), **fields}
        proc = self.run(PYTHON, self.shared / "df" if self.shared.exists() else self.script,
                        "hook", "claude", data=json.dumps(data), cwd=run_from, who=who)
        return self.expect(proc, code, message) if code is not None else proc

    def pre(self, tool="Write", *, target="result.py", command=None, **kw):
        tool_input = {"file_path": target} if command is None else {"command": command}
        return self.hook("PreToolUse", tool, tool_input=tool_input, **kw)

    def post(self, tool="Write", *, target="result.py", command=None, **kw):
        tool_input = {"file_path": target} if command is None else {"command": command}
        return self.hook("PostToolUse", tool, tool_input=tool_input, **kw)

    def write(self, rel, body):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def words(self, quote=QUOTE, *, logged=True, meta=None, agent_id=None, **flags):
        if logged:
            rows = ([{"type": "session_meta", "payload": meta}] if meta else [])
            rows.append({"type": "user", "message": {"role": "user", "content": quote}, **flags})
            with self.transcript.open("a", encoding="utf-8") as file:
                file.writelines(json.dumps(row) + "\n" for row in rows)
        return self.hook("UserPromptSubmit", prompt=quote, transcript_path=str(self.transcript),
                         agent_id=agent_id, code=0)

    def alive(self):
        """The hook has seen this call: without it check and skip rightly refuse."""
        path, = self.shared.glob("wt-*.json")
        path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "hook_at": time.time()}), encoding="utf-8")

    def open_short(self):
        self.write(".df/01-grill.md", GRILL)
        self.df("check", "1", code=0, message="The code is open")
        self.hook("UserPromptSubmit", prompt="Go on.", code=0)

    def state(self):
        path, = self.shared.glob("wt-*.json")
        return json.loads(path.read_text(encoding="utf-8"))

    def expire(self, remaining=0, task="task"):
        path = self.shared / "claims.json"
        if path.exists():
            claims = json.loads(path.read_text(encoding="utf-8"))
            if task in claims:
                # A negative time is surely over, a large positive one is still valid.
                claims[task]["until"] = 4_000_000_000 if remaining > 0 else 0
                path.write_text(json.dumps(claims), encoding="utf-8")
