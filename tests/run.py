"""The whole suite, every test in its own process, several at once: python3 tests/run.py [-f] [words from the names].

-f stops at the first red one. DF_JOBS is the number of processes, by default half of the cores.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

HERE = Path(__file__).resolve().parent
BROKEN = "unittest.loader._FailedTest."          # what unittest calls a file that does not import: always red, whatever was asked for
FIRST = ("test_model", "test_english_re", "test_only_clear", "test_old_version")      # the long ones start first, or everybody waits for the last one


def names(suite):
    for t in suite:
        yield from names(t) if isinstance(t, unittest.TestSuite) else [t.id()]


def run(name):
    start = time.monotonic()
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", name.replace(BROKEN, "")], cwd=HERE, capture_output=True, encoding="utf-8", errors="replace")
    return name, p.returncode, "skipped=" in p.stderr, time.monotonic() - start, p.stdout + p.stderr


def main(args):
    jobs = os.environ.get("DF_JOBS") or str(max(2, (os.cpu_count() or 2) // 2))
    if not jobs.isdecimal() or not (jobs := int(jobs)):
        print("DF_JOBS is a number of processes, 1 or more"); return 2
    start = time.monotonic(); sys.path.insert(0, str(HERE)); stop = "-f" in args; words = [a for a in args if a != "-f"]
    every = set(names(unittest.defaultTestLoader.discover(HERE))); lost = [w for w in words if not any(w in n for n in every)]
    todo = sorted({n for n in every if not words or n.startswith(BROKEN) or any(w in n for w in words)}, key=lambda n: (not any(f in n for f in FIRST), n))
    red = skipped = done = 0
    with ThreadPoolExecutor(jobs) as pool:
        for f in as_completed([pool.submit(run, n) for n in todo]):
            name, code, skip, took, out = f.result(); done += 1; red += code != 0; skipped += skip
            if code:
                print(f"RED {name}, {took:.1f} s\n{out}", flush=True)
                if stop:
                    pool.shutdown(cancel_futures=True); break
    if lost:
        print("RED, no test has this in its name: " + ", ".join(lost))
    print(f"{done} of {len(todo)} tests, red {red}, skipped {skipped}, {time.monotonic() - start:.0f} s")
    return int(bool(red or lost) or not todo)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
