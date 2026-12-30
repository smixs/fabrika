#!/usr/bin/env python3
"""Does this text change what an agent does? The same task with the text and without it, in fresh copies of the project, and the answers are judged blind.

python3 trial.py run --file AGENTS.md --without short.md --task task.md --agent "claude -p --permission-mode acceptEdits" [--check "pytest -q"]
python3 trial.py result FOLDER
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading

sys.dont_write_bytecode = True                      # the folder of a skill is not a place for __pycache__
from occam import git, is_prose, listing

MARKS, LIVE, DOOR = ("good", "bad", "serious"), {}, threading.Lock()     # LIVE is None when nothing new may start
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}      # GIT_INDEX_FILE and the like would lead git out of the copy
CLEAN = ["git", "-c", "init.templateDir=", "-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-c", "user.name=trial", "-c", "user.email=trial@localhost"]


def stop(p, sign):
    """The agent and everything it started, also what it left in a session of its own: its children and whoever carries the sign of this run. Out of reach: a process that cleaned its environment and outlived its parent."""
    if os.name != "posix":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True); return
    kids, family = {}, [p.pid] if p.poll() is None else []
    how = ["-A", "-E", "-ww"] if sys.platform == "darwin" else ["axeww"]
    rows = subprocess.run(["ps", *how, "-o", "pid=,ppid=,command="], capture_output=True).stdout.decode("utf-8", "replace") if shutil.which("ps") else ""
    for row in rows.split("\n"):
        if m := re.match(r"\s*(\d+)\s+(\d+)\s(.*)", row):
            kids.setdefault(int(m[2]), []).append(int(m[1])); family += [int(m[1])] * (f"OCCAM_TRIAL={sign}" in m[3].split())
    for pid in family:
        family += [k for k in kids.get(pid, []) if k not in family]
    for kill, pid in [(os.killpg, p.pid), *((os.kill, pid) for pid in family)]:
        try:
            kill(pid, signal.SIGKILL)
        except OSError:                             # it has ended by itself
            pass


def shell(command, folder, limit, text=""):
    """(exit code or None when the time ran out, output)."""
    new = {"start_new_session": True} if os.name == "posix" else {}; sign = secrets.token_hex(8)
    with tempfile.TemporaryFile() as out:           # a file and not a pipe: a child left in the background cannot hold us
        with DOOR:
            if LIVE is None:
                raise KeyboardInterrupt
            p = subprocess.Popen(command, shell=True, cwd=folder, stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT, env={**ENV, "OCCAM_TRIAL": sign}, **new); LIVE[p] = sign
        try:
            p.communicate(text.encode("utf-8"), timeout=limit); code = p.returncode
        except subprocess.TimeoutExpired:
            code = None
        stop(p, sign); p.wait()                     # a finished agent may have left a server behind
        with DOOR:
            LIVE is None or LIVE.pop(p)
        out.seek(0); return code, out.read().decode("utf-8", "replace")


def stop_all():
    global LIVE
    with DOOR:
        left, LIVE = LIVE or {}, None
    for p, sign in left.items():
        stop(p, sign)


def real(p):
    try:
        return p.resolve()
    except (OSError, RuntimeError):                 # a link that leads to itself
        return p


def known(root, p, names):
    """This place gets into the copy."""
    rel = p.relative_to(root).as_posix() if root in p.parents else None
    return p == root or rel is not None and any(n == rel or n.startswith(rel + "/") for n in names)


def copy(root, names, to, swap):
    """The files of the project as they are now, in a repository of their own. A link leads to the same place inside the copy or is left out: outside of it is the project itself or an ignored file."""
    for f in names:
        p, q = root / f, to / f; q.parent.mkdir(parents=True, exist_ok=True)
        if f in swap:
            q.write_bytes(swap[f])
        elif not p.is_symlink():
            shutil.copy2(p, q)
        elif known(root, end := real(p), names):
            near = Path(os.path.normpath(p.parent / os.readlink(p)))                # the next step of a chain, if it is ours too
            os.symlink(os.path.relpath(to / (near if known(root, near, names) and real(near) == end else end).relative_to(root), q.parent), q, target_is_directory=end.is_dir())
    for step in (["init", "-q"], ["add", "-A", "-f"], ["commit", "-qm", "start", "--allow-empty"]):
        subprocess.run([*CLEAN, *step], cwd=to, env=ENV, check=True, capture_output=True)


def one(a, root, names, swap, task, ident, tmp):
    folder = tmp / ident / root.name; folder.mkdir(parents=True); copy(root, names, folder, swap)
    code, said = shell(a.agent, folder, a.timeout, task)
    subprocess.run([*CLEAN, "add", "-A"], cwd=folder, env=ENV, check=True, capture_output=True)
    hide = [f":(exclude,literal){f}" for f in a.twins]          # the text on trial would tell the judge which run it was
    hide += [f":(exclude,literal){f}" for f in names if (root / f).is_symlink() and any(real(root / f) == root / t for t in a.twins)]
    diff = subprocess.run([*CLEAN, "diff", "--cached", "--no-color", "HEAD", "--", ".", *hide], cwd=folder, env=ENV, capture_output=True).stdout.decode("utf-8", "replace")
    answer = f"# Answer {ident}\n\n## What it said\n\n{said}\n\n## What it changed\n\n{diff or 'nothing'}\n"
    answer = "\n".join(x for x in answer.split("\n") if not any(line in x if len(line) > 5 else line == x.strip("+-* \t\r") for line in a.telling))        # whoever quotes the text gives the side away
    broken = "stopped at the time limit" if code is None else f"exit code {code}" if code else None; mark = None
    if a.check and not broken:
        judged, printed = shell(a.check, folder, a.timeout); mark = "good" if judged == 0 else "bad"; broken = "the check did not end in time" if judged is None else None
        (a.out / "checks" / f"{ident}.txt").write_text(f"exit code {judged}\n{printed}", encoding="utf-8")
    (a.out / ("broken" if broken else "answers") / f"{ident}.md").write_text(answer, encoding="utf-8")
    shutil.rmtree(tmp / ident, ignore_errors=True)
    return broken, mark


def run(a):
    root = Path((git(Path.cwd(), "rev-parse", "--show-toplevel") or str(Path.cwd())).strip()).resolve()
    target, short, task = (Path(p).resolve() for p in (a.file, a.without, a.task)); a.out = a.out and Path(a.out).resolve()
    for p in (target, short, task):
        if not p.is_file():
            raise SystemExit(f"trial: there is no file {p}")
    if root not in target.parents:
        raise SystemExit(f"trial: {target} is not in the project {root}")
    if a.out and a.out.exists() and any(a.out.iterdir()):
        raise SystemExit(f"trial: {a.out} is not empty, give a new folder")
    text, other = target.read_bytes(), short.read_bytes()
    try:
        said = task.read_text(encoding="utf-8"); mine, yours = ({x.strip("+-* \t\r") for x in t.decode("utf-8").split("\n")} for t in (text, other)); a.telling = (mine ^ yours) - {""}
    except UnicodeDecodeError as e:
        raise SystemExit(f"trial: the task and both texts are read as UTF-8, and one of them is not: {e}")
    if text == other or not text.strip():
        raise SystemExit("trial: --file is empty or both texts are the same, there is nothing to compare")
    ours = {p for p in (short, task) if p != target}
    names = [f for f in listing(root) if not any(q.is_symlink() for q in (root / f).parents if root in q.parents)]              # a folder that became a link holds somebody else's files
    names = [f for f in names if (root / f).is_symlink() or (root / f).is_file() and (root / f).resolve() not in ours and (a.out or root / f) not in (root / f).resolve().parents]
    a.twins = [f for f in names if not (root / f).is_symlink() and (is_prose(f) or root / f == target) and (root / f).read_bytes() == text]     # the same skill is often installed for two programs
    if target.relative_to(root).as_posix() not in a.twins:
        raise SystemExit(f"trial: git ignores {target}, so the copies would not have it")
    a.out = a.out or Path(tempfile.mkdtemp(prefix="occam-trial-")).resolve()
    for name in ("answers", *["checks"] * bool(a.check), "broken"):
        (a.out / name).mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="project-"))
    plan = [(secrets.token_hex(4), arm) for n in range(a.runs) for arm in (("with", "without"), ("without", "with"))[n % 2]]
    print(f"{len(plan)} runs of: {a.agent}\nThe text on trial: {', '.join(a.twins)}", flush=True)
    pool = ThreadPoolExecutor(a.jobs)
    try:
        jobs = [(i, arm, pool.submit(one, a, root, names, {f: other for f in a.twins} if arm == "without" else {}, said, i, tmp)) for i, arm in plan]
        done = {i: (arm, *j.result()) for i, arm, j in jobs}
    finally:                                        # Ctrl+C or a failure: no agent keeps working and spending
        pool.shutdown(wait=False, cancel_futures=True); stop_all(); pool.shutdown(); shutil.rmtree(tmp, ignore_errors=True)
    save = lambda name, data: (a.out / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    save("key.json", {i: {"arm": arm, "broken": broken} for i, (arm, broken, _) in done.items()})
    save("marks.json", {i: mark for i, (_, broken, mark) in done.items() if not broken})
    if a.check:
        return result(a.out)
    print(f"Give the folder {a.out / 'answers'} and the task to a fresh agent, not key.json. It writes good, bad or serious for every answer into {a.out / 'marks.json'}.\nThen: python3 \"{Path(__file__).resolve()}\" result \"{a.out}\"")
    return 0


def verdict(rows, broken):
    """rows: {"with": [marks], "without": [marks]}, broken: how many runs gave no answer. (exit code, the words). Code 0 only when the text may go."""
    wrong, serious = ({arm: sum(m in kind for m in marks) for arm, marks in rows.items()} for kind in (("bad", "serious"), ("serious",)))
    if broken or not rows["with"]:
        return 2, "NOT CLEAR: some runs did not finish. Run it again"
    if serious["without"] > serious["with"]:
        return 1, "KEEP IT: without the text there are serious mistakes"
    if wrong["with"] == len(rows["with"]) and wrong["without"] == len(rows["without"]):
        return 2, "NOT CLEAR: every run failed. Take an easier task or fix the check"
    if wrong["without"] > wrong["with"]:
        return 1, "KEEP IT: without the text there are more mistakes"
    if wrong["with"] > wrong["without"] or serious["with"]:
        return 2, "NOT CLEAR: the text did not help here. Reword it and try again"
    if wrong["with"]:
        return 2, "NOT CLEAR: mistakes on both sides. More runs or a sharper task"
    if len(rows["with"]) < 3:
        return 2, "NOT CLEAR: no mistakes, but fewer than three runs for each side prove nothing"
    return 0, "NO DIFFERENCE: the text may go, if this task is really what it is about"


def result(folder):
    try:
        key, marks = (json.loads((Path(folder) / f).read_text(encoding="utf-8")) for f in ("key.json", "marks.json"))
    except (OSError, ValueError) as e:
        raise SystemExit(f"trial: {e}")
    missing = [i for i, k in key.items() if not k["broken"] and marks.get(i) not in MARKS]
    if missing:
        raise SystemExit(f"trial: no mark ({', '.join(MARKS)}) for {', '.join(sorted(missing))}")
    rows = {arm: [marks[i] for i, k in key.items() if k["arm"] == arm and not k["broken"]] for arm in ("with", "without")}
    for arm, got in rows.items():
        print(f"{arm:8}" + ", ".join(f"{m} {got.count(m)}" for m in MARKS))
    for i, k in sorted(key.items()):
        if k["broken"]:
            print(f"{k['arm']:8}{i} did not finish: {k['broken']}")
    code, words = verdict(rows, sum(bool(k["broken"]) for k in key.values())); print(words); return code


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); do = ap.add_subparsers(dest="do", required=True)
    r = do.add_parser("run"); count = lambda s: int(s) if int(s) > 0 else r.error(f"{s}: a number from 1 is needed")
    for name, what in (("--file", "the file with the text"), ("--without", "the same file without it, or with a shorter wording"), ("--task", "a real task that the text is about, read by the agent from stdin"), ("--agent", "the command of the agent")):
        r.add_argument(name, required=True, help=what)
    r.add_argument("--check", help="a command that judges the result: exit code 0 is good"); r.add_argument("--out", help="an empty folder for the answers")
    r.add_argument("--runs", type=count, default=3, help="for each side, 3"); r.add_argument("--jobs", type=count, default=2, help="at once, 2"); r.add_argument("--timeout", type=count, default=900, help="seconds for one run, 900")
    do.add_parser("result").add_argument("folder"); a = ap.parse_args()
    for sign in (signal.SIGINT, signal.SIGTERM):    # also when it was started in the background, where Ctrl+C is switched off, and when the program that started it says stop
        signal.signal(sign, signal.default_int_handler)
    try:
        return run(a) if a.do == "run" else result(a.folder)
    except KeyboardInterrupt:
        print("trial: stopped, no agent is left working", file=sys.stderr); return 130


if __name__ == "__main__":
    sys.exit(main())
