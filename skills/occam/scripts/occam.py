#!/usr/bin/env python3
"""Reads the text that agents read and shows what repeats, what a check already holds and what could become a check. It never writes.

python3 occam.py [folder] [--since COMMIT] [--all] [--json]
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import subprocess
import sys
import unicodedata

PROSE = {".md", ".mdx", ".mdc", ".markdown", ".rst", ".adoc", ".txt"}
RULES = {"AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".windsurfrules"}
SKIP = {".git", ".venv", "venv", "node_modules", "vendor", "__pycache__", "dist", "build", "archive", "archives", "evidence", "evals"}
CODE = {".py", ".sh", ".js", ".cjs", ".mjs", ".ts", ".tsx", ".go", ".rs", ".rb", ".java", ".kt", ".php", ".cs", ".swift", ".sql", ".tla", ".yml", ".yaml", ".toml", ".json"}
HEAD, FENCE, ITEM = re.compile(r" {0,3}#{1,6}\s+(.+)"), re.compile(r" {0,3}(`{3,}|~{3,})"), re.compile(r"\s*(?:[-*+]|\d+[.)])\s+\S|\s*\|")
MADE = re.compile(r"<!--\s*(?:auto[- ]?)?generated|^\W*(?:auto[- ]?)?generated (?:by|from)|auto-generated file", re.I | re.M)
MUST = re.compile(r"\b(?:must|shall|always|never|only|required|forbidden|do not|don't|at most|at least|no more than|" "только|всегда|никогда|нельзя|обязательн\\w*|долж\\w*|запрещ\\w*|не (?:больше|меньше|длиннее)" r")\b", re.I)
MEASURE = re.compile(r"\d|`[^`\n]+`|\b(?:format|field|type|schema|filename|extension|regex|length|limit|" "формат\\w*|пол[ея]|схем\\w*|расширени\\w*|предел\\w*|длин\\w*" r")\b", re.I)
HOLDS = re.compile(r"\b(?:enforced|checked|validated|rejected|covered|caught|held) by\b|\b(?:checks|enforces|rejects|catches) (?:this|it)\b|" "\\b(?:проверяет|держит|ловит|отклоняет|покрывает)(?:ся)?\\b", re.I)
NOT_YET = re.compile(r"(?:\b(?:not|never|no longer|will|could|should|must|to)|n['’]t) (?:yet )?(?:be )?(?:enforced|checked|validated|rejected|covered|caught|held)\b|" "\\b(?:не|никогда не|будет) (?:проверя|держ|лов|отклоня|покрыва)", re.I)
PATH = re.compile(r"(?<![\w/])((?:\.{0,2}/)?[\w.-]+(?:/[\w.-]+)*\.\w+)"); QUOTED = re.compile(r"[`(]([^`()\n]+\.\w+)[`)]")
MIRROR = re.compile(r"(?:\.[\w-]+/)?skills/")


def git(root, *args):
    try:
        p = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    except FileNotFoundError:                       # no git on this machine
        return None
    return p.stdout.decode("utf-8", "surrogateescape") if p.returncode == 0 else None


def listing(root):
    """Tracked and new files; without git, every file of the folder."""
    out = git(root, "ls-files", "-zco", "--exclude-standard")
    if out is not None:
        return sorted({f for f in out.split("\0") if f})
    return walk(root, root)


def walk(root, top):
    found = []
    for folder, dirs, names in os.walk(top):
        dirs[:] = [d for d in dirs if d not in SKIP]; found += [(Path(folder) / n).relative_to(root).as_posix() for n in names]
    return sorted(found)


def text_of(raw):
    """(text, None) or (None, why it is not text)."""
    try:
        return (None, "binary") if b"\0" in raw else (raw.decode("utf-8").replace("\r\n", "\n"), None)
    except UnicodeDecodeError as e:
        return None, type(e).__name__


def read(root, f):
    """The same for a file of the project. A link, also a folder that became a link, leads to somebody else's text: "link". A missing file: (None, None)."""
    p = root / f
    try:
        if any(q.is_symlink() for q in (p, *p.parents) if root in q.parents):
            return None, "link"
        return text_of(p.read_bytes()) if stat.S_ISREG(p.lstat().st_mode) else (None, None)
    except (FileNotFoundError, NotADirectoryError):
        return None, None
    except OSError as e:
        return None, type(e).__name__


def is_prose(f):
    p = Path(f); return (p.suffix.lower() in PROSE or p.name in RULES) and not SKIP & set(p.parts[:-1]) and not p.name.upper().startswith(("LICENSE", "NOTICE", "CHANGELOG"))


def tokens(text):
    return (len(text.encode("utf-8", "replace")) + 3) // 4


def blocks(text):
    """(first line, last line, text) of every paragraph, list item and table row. Code samples and the header are not rules."""
    lines, start, fence, out = text.split("\n"), None, None, []

    def close(end):
        nonlocal start
        if start is not None:
            out.append((start + 1, end, "\n".join(lines[start:end]))); start = None

    first = next((n + 1 for n in range(1, len(lines)) if lines[n].strip() == "---"), 0) if lines[0].strip() == "---" else 0
    for n in range(first, len(lines)):
        line = lines[n]; mark = FENCE.match(line)
        if fence:
            if mark and mark[1].startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
        elif mark:
            close(n); fence = mark[1]
        elif not line.strip() or HEAD.match(line):
            close(n)
        elif ITEM.match(line):
            close(n); start = n
        elif start is None:
            start = n
    close(len(lines)); return out


def described(text):
    """What a skill costs in every session: its name and description. A hidden one costs nothing."""
    head = re.match(r"---\n(.*?)\n---", text, re.S); about = head and re.search(r"^description:(.*?)(?=^\w[\w-]*:|\Z)", head[1], re.S | re.M)
    return tokens("".join(re.findall(r"^name:.*", head[1], re.M)) + about[1]) if about and not re.search(r"^disable-model-invocation:\s*true", head[1], re.M) else 0


def look(root):
    names = listing(root); known = set(names); same, skipped, files = defaultdict(list), [], {}
    installed = {f for d in root.glob(".*/skills") if d.is_dir() and not d.is_symlink() for f in walk(root, d)}      # often ignored by git, yet an agent reads them
    for f in filter(is_prose, sorted(known | installed)):
        text, why = read(root, f)
        if why and why != "link":
            skipped.append(f"{f}: {why}")
        elif text is not None:
            files[f] = text
    session = {"rules": {f: tokens(t) for f, t in files.items() if f in RULES}, "skills": defaultdict(lambda: [0, 0])}     # a rule file of a subfolder is read only there
    for f, text in files.items():
        if (m := MIRROR.match(f)) and Path(f).name == "SKILL.md" and (cost := described(text)):
            home = session["skills"][m[0]]; home[0] += 1; home[1] += cost
    copies = drift(files)
    for f in sorted(known & set(files), key=lambda f: (Path(f).name not in RULES, f)):
        same[files[f]].append(f)
    files = {w[0]: text for text, w in same.items()}; whole = []
    for text, w in same.items():                    # the same skill in .claude/skills and .agents/skills is one file, any other twin is a repeat
        apart = list({MIRROR.sub("", f): f for f in reversed(w)}.values())[::-1]
        if len(apart) > 1 and len(re.findall(r"\w+", text)) >= 6 and not MADE.search("\n".join(text.split("\n")[:12])):
            whole.append([{"file": f, "lines": [1, text.count("\n") + 1], "words": len(re.findall(r"\w+", text)), "text": "the whole file"} for f in apart])
    groups, held, could, count = defaultdict(list), [], [], 0
    for f, text in sorted(files.items()):
        if MADE.search("\n".join(text.split("\n")[:12])):
            continue
        for a, b, part in blocks(text):
            count += 1; unit = {"file": f, "lines": [a, b], "words": len(re.findall(r"\w+", part)), "text": " ".join(part.split())}
            if unit["words"] >= 6:
                groups[" ".join(unicodedata.normalize("NFC", part).casefold().split())].append(unit)
            links = {}
            for x in (x for x in QUOTED.findall(part) + PATH.findall(QUOTED.sub(" ", part)) if Path(x).suffix in CODE):
                for twin, q in [(f, posixpath.normpath(x)), *((t, posixpath.normpath(posixpath.join(posixpath.dirname(t), x))) for t in same[text])]:
                    if q in known and (root / q).is_file():
                        links.setdefault(twin, set()).add(q)
            if links and HOLDS.search(part) and not NOT_YET.search(part):
                held += [{**unit, "file": twin, "check": sorted(found)} for twin, found in links.items()]
            elif MUST.search(part) and MEASURE.search(part) and "://" not in part[:12]:
                could.append(unit)
    exact = whole + [g for g in groups.values() if len({u["file"] for u in g}) > 1]
    return {"files": len(files), "blocks": count, "tokens": sum(map(tokens, files.values())), "session": session, "repeated": sorted(exact, key=lambda g: (sum("skills/" not in u["file"] for u in g) < 2, -g[0]["words"] * (len(g) - 1))),
            "almost": near(groups), "held": held, "could": sorted(could, key=lambda u: (Path(u["file"]).name not in RULES, "skills/" in u["file"], -u["words"])), "copies": copies, "skipped": skipped}


def near(groups):
    """Pairs from different files that share at least 80% of their word triples."""
    triples = {}
    for key, g in groups.items():
        w = re.findall(r"\w+|[^\w\s]", key)
        if len(re.findall(r"\w+", key)) >= 8:
            triples[key] = set(zip(w, w[1:], w[2:]))
    often = Counter(t for s in triples.values() for t in s); index, out = defaultdict(list), []
    for key, s in triples.items():
        prefix = sorted(s, key=lambda t: (often[t], t))[:len(s) - (4 * len(s) + 4) // 5 + 1]          # at 80% the rare triples must meet
        for other in sorted({k for t in prefix for k in index[t]}):
            both = len(s & triples[other]); a, b = groups[other][0], groups[key][0]
            if a["file"] != b["file"] and 5 * both >= 4 * (len(s) + len(triples[other]) - both):
                out.append([a, b])
        for t in prefix:
            index[t].append(key)
    return sorted(out, key=lambda g: (any("skills/" in u["file"] for u in g), -g[0]["words"]))


def drift(files):
    """One skill installed for two programs whose copies no longer match."""
    seen = defaultdict(list)
    for f in files:
        if m := re.match(r"\.[\w-]+/skills/(.+)", f):
            seen[m[1]].append(f)
    return [sorted(w) for w in seen.values() if len({files[f] for f in w}) > 1]


def growth(root, ref):
    """Words now against words at the commit, by file. The biggest growth comes first."""
    if git(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is None:
        raise SystemExit(f"occam: there is no commit {ref}, or no git here")
    top = git(root, "rev-parse", "--show-prefix").strip(); out = []
    old = {f for mode, f in (r.split("\t", 1) for r in (git(root, "ls-tree", "-rz", ref) or "").split("\0") if r) if not mode.startswith("120000")}      # 120000 is a link
    for f in sorted(f for f in old | set(listing(root)) if is_prose(f)):
        (text, why), (before, odd) = read(root, f), text_of((git(root, "show", f"{ref}:{top}{f}") or "").encode("utf-8", "surrogateescape")) if f in old else ("", None)
        if why or odd:                              # not read is not the same as deleted
            continue
        was, now = (len(re.findall(r"\w+", t or "")) for t in (before, text))
        if was != now:
            out.append({"file": f, "was": was, "now": now})
    return sorted(out, key=lambda r: r["was"] - r["now"])


def show(r, everything):
    s = r["session"]; rules = ", ".join(f"{f} {n}" for f, n in sorted(s["rules"].items())); skills = ", ".join(f"{d} {n} for {cost}" for d, (n, cost) in sorted(s["skills"].items()))
    print(f"{r['files']} files of text, {r['blocks']} blocks, about {r['tokens']} tokens")
    print(f"Read before the first question, about tokens: rules {rules or 'none'}; skill descriptions {skills or 'none'}. A program reads its own rule file and its own folder")

    def part(title, rows, line):
        if rows:
            print(f"\n{title}: {len(rows)}"); shown = rows if everything else rows[:15]
            for x in shown:
                print("  " + line(x))
            if len(shown) < len(rows):
                print(f"  and {len(rows) - len(shown)} more, see --all")

    at = lambda u: f"{u['file']}:{u['lines'][0]}"; cut = lambda u: u["text"][:110]
    part("REPEATED, the same text in several files", r["repeated"], lambda g: " = ".join(dict.fromkeys(map(at, g))) + f", {g[0]['words']} words: {cut(g[0])}")
    part("ALMOST THE SAME, compare the conditions", r["almost"], lambda g: " ~ ".join(map(at, g)) + f": {cut(g[0])}")
    part("COPIES THAT DIFFER, one skill for two programs", r["copies"], " != ".join)
    part("A CHECK IS NAMED, prove that it holds and drop the text", r["held"], lambda u: f"{at(u)} -> {', '.join(u['check'])}: {cut(u)}")
    part("COULD BE A CHECK, a rule with something to measure", r["could"], lambda u: f"{at(u)}: {cut(u)}")
    part("GREW OR SHRANK, words", r.get("growth", []), lambda g: f"{g['file']}: {g['was']} -> {g['now']} ({g['now'] - g['was']:+})")
    part("NOT READ", r["skipped"], str)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".", type=Path); ap.add_argument("--since", metavar="COMMIT"); ap.add_argument("--all", action="store_true"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(); root = a.root.resolve()
    if not root.is_dir():
        ap.error(f"{a.root} is not a folder")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    r = look(root)
    if a.since:
        r["growth"] = growth(root, a.since)
    print(json.dumps(r, ensure_ascii=False, indent=2)) if a.json else show(r, a.all)


if __name__ == "__main__":
    main()
