"""We replay the paths from the DOT that TLC builds anew for the standard cfg files.

For every pair (action, projection before/after) we take the first shortest path
from the initial state. We also tell apart who makes a claim and how a write ends
when the owner changes. Equal prefixes run once; before a fork we save the files
of the temporary repository and the program's log.
The helper commands for the projection synchronize nothing: otherwise watching
would itself create a debt between Write and End or open the gates before Begin.
In Trail, Finish writes the file if the gates were open when the tool started, and
expects a refusal if someone else already holds the file.
"""
from collections import defaultdict, deque
from pathlib import Path
import json
import re
import shutil
import subprocess
import tempfile
import time
import unittest

from support import GRILL, PYTHON, QUOTE, ROOT, RULE, Repo, tla_environment
from test_path import project


NODE = re.compile(r'^(-?\d+) \[label="((?:\\.|[^"\\])*)"(.*?)\];?$')
EDGE = re.compile(r'^(-?\d+) -> (-?\d+) \[label="(\w+)"')
VARIABLE = re.compile(r'(\w+) = (TRUE|FALSE|\d+|\{[^}]*\}|\[[^\]]*\]|"[^"]*")')
WHO = {"w": "a", "p": "b"}


def value(text):
    if text.startswith("{"):
        return frozenset(re.findall(r'\w+', text))
    if text.startswith("["):
        return dict(re.findall(r'(\w+) \|-> "(\w+)"', text))
    if text.startswith('"'):
        return text.strip('"')
    if text in ("TRUE", "FALSE"):
        return text == "TRUE"
    return int(text)


def read_graph(path):
    states, edges, initial = {}, defaultdict(list), []
    for line in path.read_text().splitlines():
        if match := EDGE.match(line):
            start, end, action = match.groups()
            edges[start].append((action, end))
        elif match := NODE.match(line):
            node, label, style = match.groups()
            states[node] = {key: value(text) for key, text in VARIABLE.findall(label.replace('\\"', '"'))}
            if "filled" in style:
                initial.append(node)
    start, = initial
    return states, edges, start


def owner(state):
    return state["owner"] if state["now"] < state["until"] else frozenset()


def projection(model, state):
    if model == "Lock":
        opened = state["skipped"] and not state["trait"] or (
            state["passed"] != 0 and state["passed"] == state["art"]
            and (not state["trait"] or state["known"])
        )
        return bool(opened), WHO.get(state["debt"], state["debt"]), (), False
    return state["passed"], "none", tuple(sorted(owner(state))), state["asked"] and not state["answered"]


def actor(action, before, after):
    if action == "Claim":
        return next(iter(after["owner"]))
    if action == "Release":
        return next(iter(before["owner"]))
    if action == "Start":
        return next(iter(after["busy"] - before["busy"]))
    if action == "Finish":
        return next(iter(before["busy"] - after["busy"]))
    return ""


def call(before, after):
    """Which session started or finished a tool: {"w": "code"}. Empty: a refusal, the tool did not start."""
    return {s: k if k != "none" else before["tool"][s] for s, k in after["tool"].items() if k != before["tool"][s]}


def paths(model, states, edges, start):
    prefixes = {start: ()}
    queue = deque([start])
    chosen = {}
    while queue:
        node = queue.popleft()
        before = states[node]
        for action, end in dict.fromkeys(edges[node]):
            path = prefixes[node] + ((action, end),)
            if end not in prefixes:
                prefixes[end] = path
                queue.append(end)
            after = states[end]
            extra = ()
            if model == "Trail":
                who = actor(action, before, after)
                extra = (who,)
                if action == "Finish" and before["passed"]:
                    extra += (tuple(sorted(before["owner"])),)
                if action == "Ask":
                    extra = (after["heard"],)
            elif action in ("Begin", "End"):
                extra = tuple(sorted(call(before, after).items())) or ("refusal",)
                extra += (before["dirty"],)
            elif action == "Check":
                extra = (after["trait"], before["dirty"])
            key = (action, projection(model, before), projection(model, after), extra)
            chosen.setdefault(key, path)
    if len(states) != len(prefixes):
        raise ValueError("The graph has states the walk did not reach")
    # A common prefix is already included if a longer path is chosen.
    tree = {}
    for path in chosen.values():
        branch = tree
        for step in path:
            branch = branch.setdefault(step, {})
    return chosen, tree


# The script itself is the observer, but without sync and without running the hook.
PROBE = """
import json, runpy, sys
from pathlib import Path
d = runpy.run_path(sys.argv[1])
for _ in sys.stdin:
    p = d['Project'].at(Path(sys.argv[2]))
    g = p.gates()
    st = d['load'](p.state_file, {})
    claims = d['live_claims'](p)
    print(json.dumps([bool(g) and not d['first_closed'](p, g, d['code_traits'](p, g)),
                      next(iter(st['debt'].values()), 'none'), sorted(c['by'] for c in claims.values()),
                      bool(d['open_questions'](p))]), flush=True)
"""


def use(event, kind, who):
    """A real tool call for every kind in the model."""
    call = {"code": ("Write", {}), "hidden": ("Bash", {"command": "python3 gen.py"}),
            "commit": ("Bash", {"command": "git commit -qm example"}), "text": ("Write", {"target": "letter.txt"})}
    tool, fields = call[kind]
    return event(tool, who=WHO[who], **fields)


def lock_step(repo, action, before, after):
    if action == "EditArt":
        repo.write(".df/01-grill.md", f"Example version {after['art']}.\n\n" + repo.grill)
    elif action == "Check":
        yield repo.df("check", "1"), 0
        if after["trait"] and not before["known"]:
            yield repo.df("check", "2"), 0
            yield repo.df("check", "3"), 0
    elif action == "HumanSays":
        yield repo.words(), 0
    elif action == "AgentClaims":
        yield repo.words("I allow you to skip gate 1", logged=False), 0
    elif action == "Skip":
        yield repo.df("skip", "1", QUOTE), 0
    elif action == "Begin":
        started = call(before, after)
        for who, kind in started.items():
            yield use(repo.pre, kind, who), 0
        if not started or "commit" in started.values():
            code = repo.run("git", "diff", "--quiet", "HEAD", "--", "result.py").returncode
            repo.git("add", "result.py")
            yield repo.run(PYTHON, repo.shared / "df", "git", "pre-commit"), int(bool(code and not started))
            repo.git("reset", "-q")
        if not started:
            yield use(repo.pre, "code", "w"), 2
    elif action == "Write":
        with (repo.root / "result.py").open("a", encoding="utf-8") as file:
            file.write("payment = 1\n" if after["trait"] and not before["trait"] else "value += 1\n")
    elif action == "End":
        told = repo.state().get("told")
        (who, kind), = call(before, after).items()
        yield use(repo.post, kind, who), 2 if who == "w" and after["debt"] == "w" and not told else 0
    elif action == "Undo":
        yield repo.df("undo"), 0
    else:
        raise ValueError(action)


def trail_records(repo):
    path = repo.shared / "trail.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def observed(repo, probe):
    probe.stdin.write("\n")
    probe.stdin.flush()
    line = probe.stdout.readline()
    if not line:
        raise AssertionError("The process that reads the projection ended without an answer")
    opened, debt, claims, question = json.loads(line)
    return opened, debt, tuple(sorted(claims)), question


def trail_step(repo, action, before, after):
    who = actor(action, before, after)
    if action == "Claim":
        yield repo.df("claim", "task", "result.py", who=who), 0
    elif action == "Release":
        yield repo.df("release", "task", who=who), 0
    elif action == "Tick":
        repo.expire(after["until"] - after["now"])
    elif action == "Die":
        # The process died without the final hook; the claim stays until Tick.
        pass
    elif action == "Start":
        yield (repo.pre(who=who) if before["passed"] else repo.pre("Bash", command="python3 long.py", who=who)), 0
    elif action == "Finish":
        tools = repo.state()["tool"]
        wrote = all(t[2] for t in tools.values())      # what starts while the gates are closed is checked by the Lock model
        if wrote:
            with (repo.root / "result.py").open("a", encoding="utf-8") as file:
                file.write("value += 1\n")
        # Both sessions are writing in one folder right now: there is no way to tell which one, see LIMITS.md
        fenced = wrote and bool(owner(before) - before["busy"])
        yield repo.post(who=who), 2 if fenced else 0
        if fenced:
            if repo.state()["debt"] != {"result.py": who}:
                raise AssertionError("Someone else holds the file, but there is no debt for result.py")
            # After a refusal Trail goes on without a debt. We check the debt and call undo.
            yield repo.df("undo", who=who), 0
    elif action == "Ask":
        yield repo.df("note", "--to", "b", "--reply", "Which format?", who="a"), 0
        if after["heard"]:
            yield repo.hook("UserPromptSubmit", who="b", prompt="Look at the note."), 0
        seen = repo.df("next", who="b")
        yield seen, 0
        if "NEEDS AN ANSWER" not in seen.stdout:
            raise AssertionError("df next: the addressee does not see the question\n" + seen.stdout)
    elif action == "Answer":
        question = next(n for n in trail_records(repo) if n.get("reply"))
        yield repo.df("note", "--answer", str(question["n"]), "One line.", who="b"), 0
    elif action == "Pass":
        yield repo.df("check", "1"), 0
    elif action != "Done":
        raise ValueError(action)


class ModelTest(unittest.TestCase):
    def test_lock(self):
        self.replay("Lock", lock_step,
                    {"EditArt", "Check", "HumanSays", "AgentClaims", "Skip", "Begin", "Write", "End", "Undo"})

    def test_trail(self):
        self.replay("Trail", trail_step,
                    {"Claim", "Release", "Tick", "Die", "Start", "Finish", "Ask", "Answer", "Pass", "Done"})

    def replay(self, model, step, expected_actions):
        java, jar = tla_environment(self)
        # A trait in the code closes the gates only in a new project and a data migration (R4), so Lock takes the full path.
        repo = project(self, papers=True) if model == "Lock" else Repo(self)
        directory = repo.tmp / "tlc"
        shutil.copytree(ROOT / "specs/tla", directory, ignore=shutil.ignore_patterns("logs"))
        dot = directory / "graph.dot"
        run = subprocess.run([java, "-XX:+UseSerialGC", "-cp", str(jar), "tlc2.TLC",
                              "-workers", "1", "-metadir", "states", "-dump",
                              "dot,actionlabels", dot.name, "-config", f"{model}.cfg", f"{model}.tla"],
                             cwd=directory, env=repo.env, capture_output=True, text=True, timeout=10)
        repo.expect(run, 0, "No error has been found")
        states, edges, start = read_graph(dot)
        chosen, tree = paths(model, states, edges, start)
        self.assertEqual({key[0] for key in chosen}, expected_actions)
        if model == "Lock":
            repo.write("INVARIANTS.md", RULE.replace("Example!Limit", "Tiny!Limit"))
            repo.df("check", "2", code=0)
            repo.df("check", "3", code=0)
            repo.grill = (repo.root / ".df/01-grill.md").read_text(encoding="utf-8")
            repo.write(".df/01-grill.md", "Not accepted yet.\n\n" + repo.grill)      # the start of the model: there is no valid gate file
        else:
            repo.write(".df/01-grill.md", GRILL)
        probe = subprocess.Popen([PYTHON, "-c", PROBE, str(repo.shared / "df"), str(repo.root)],
                                 cwd=repo.tmp, env=repo.env, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True)
        self.addCleanup(probe.communicate, timeout=5)
        started = time.monotonic()
        errors = defaultdict(list)

        def visit(node, branch, path):
            if not branch:
                return
            with tempfile.TemporaryDirectory(dir=repo.tmp) as tmp:
                snapshot = Path(tmp) / "repo"
                if len(branch) > 1:
                    shutil.copytree(repo.root, snapshot)
                    transcript = repo.transcript.read_bytes() if repo.transcript.exists() else None
                for i, ((action, end), subtree) in enumerate(branch.items()):
                    if i:
                        shutil.rmtree(repo.root)
                        shutil.copytree(snapshot, repo.root)
                        if transcript is None:
                            repo.transcript.unlink(missing_ok=True)
                        else:
                            repo.transcript.write_bytes(transcript)
                    trail = path + [action]
                    before, after = states[node], states[end]
                    try:
                        for proc, code in step(repo, action, before, after):
                            if proc.returncode != code:
                                detail = (proc.stderr or proc.stdout).strip().splitlines()
                                errors[(action, f"expected code {code}, got {proc.returncode}",
                                        " | ".join(detail[:2]))].append(" → ".join(trail))
                    except AssertionError as error:
                        errors[(action, str(error))].append(" → ".join(trail))
                    actual = observed(repo, probe)
                    expect = projection(model, after)
                    if actual != expect:
                        errors[(action, f"expected {expect}, got {actual}")].append(" → ".join(trail))
                    visit(end, subtree, trail)

        self.assertEqual(observed(repo, probe), projection(model, states[start]))
        visit(start, tree, [])
        print(f"\n{model}: {len(states)} states, {len(chosen)} pairs with action variants, "
              f"{time.monotonic() - started:.1f} s for replays", flush=True)
        if errors:
            self.fail("\n".join(
                f"{': '.join(key)} ({len(examples)}), path: {examples[0]}"
                for key, examples in sorted(errors.items())
            ))
