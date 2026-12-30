"""The shipped kit: skills are whole, licenses are in place, no private names, installing and removing leave no trace."""
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tokenize
import unittest

from support import ROOT, Repo

SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
LICENSES = (ROOT / "LICENSES.md").read_text(encoding="utf-8")
THEIRS = {m[1]: m[0] for m in re.finditer(r"^\| ([a-z-]+) \|.*", LICENSES, re.M)}
OURS = [d for d in SKILLS if d.name not in THEIRS]
NOT_SKILLS = {"orchestration", "herdr", "rex"}      # the environment installs them, we only name them
PRIVATE = re.compile(r"/Users/(?!you\b|me\b|name\b|username\b)[a-z]\w+/|/home/(?!you\b|user\b)[a-z]\w+/|~/dev/|(?<![\d.])(?!127\.|0\.0\.0\.0|10\.|192\.168\.|169\.254\.|203\.0\.113\.|1\.2\.3\.4)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d./])")

CYRILLIC = re.compile("[\u0400-\u04ff]")
# How many lines with Russian a file may have: the human's Russian words and Russian input for the checks. Any other file has none
RUSSIAN = {
    "README.md": 1, "bin/df": 48, "skills/df-router/references/gates.md": 15, "skills/security-review/references/supply-chain.md": 1,
    "tests/mutants.py": 5, "tests/test_accept.py": 23, "tests/test_copy_gate.py": 1, "tests/test_edges.py": 1, "tests/test_kit.py": 4, "tests/test_lock.py": 17, "tests/test_occam.py": 1, "tests/test_path.py": 51, "tests/test_return.py": 22, "tests/test_ship.py": 3,
}


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and ".git/" not in f"{p.relative_to(root).as_posix()}/"}


def files():
    """The files of the kit: tracked and new ones, without ignored ones."""
    ls = subprocess.run(["git", "ls-files", "-zco", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True)
    all_ = ls.stdout.split("\0") if ls.returncode == 0 else [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if "__pycache__" not in p.parts]      # an archive without git
    return sorted({f for f in all_ if f and (ROOT / f).is_file()})


class KitTest(unittest.TestCase):
    def test_every_skill_is_whole(self):
        self.assertGreater(len(SKILLS), 10)
        for d in SKILLS:
            text = (d / "SKILL.md").read_text(encoding="utf-8"); head = re.match(r"---\n(.*?)\n---\n", text, re.S)
            with self.subTest(d.name):
                self.assertTrue(head, "no header"); self.assertRegex(head[1], rf"(?m)^name: *[\"']?{d.name}[\"']?$")
                about = re.search(r"^description:(.*?)(?=^\w[\w-]*:|\Z)", head[1] + "\n", re.S | re.M)
                self.assertTrue(about and 20 < len(about[1].strip()) <= 1100, "the description is empty or longer than 1024")
                for f in d.rglob("*.md"):
                    body = re.sub(r"```.*?```|`[^`\n]*`", "", f.read_text(encoding="utf-8"), flags=re.S)
                    for link in re.findall(r"\]\(([^)#\s]+)[^)]*\)", body):
                        if not re.match(r"[a-z]+:|/", link):
                            self.assertTrue((f.parent / link).exists(), f"{f.relative_to(ROOT)}: broken link {link}")

    def test_foreign_skills_carry_license(self):
        for name, row in THEIRS.items():
            with self.subTest(name):
                self.assertTrue(list((ROOT / "skills" / name).glob("LICENSE*")), "no license file"); self.assertRegex(row, r"github\.com/.*(MIT|Apache|CC-BY)")
        for d in OURS:                       # ours have their own license or the common one from the root
            self.assertNotRegex((d / "SKILL.md").read_text(encoding="utf-8")[:1500], r"(?i)author:|copyright")

    def test_fabrika_map_names_every_skill_once(self):
        named = re.findall(r"^\| `([a-z-]+)` \|", (ROOT / "skills/fabrika/references/map.md").read_text(encoding="utf-8"), re.M)
        self.assertEqual(sorted(named), sorted(d.name for d in SKILLS if d.name != "fabrika"), "the map of fabrika does not match the skills")
        door = (ROOT / "skills/fabrika/SKILL.md").read_text(encoding="utf-8")
        self.assertEqual({n for row in re.findall(r"^\|[^|]*\|([^|]*)\|$", door, re.M) for n in re.findall(r"`([a-z]+(?:-[a-z]+)*)`", row)} - {d.name for d in SKILLS}, set(), "the door leads to something the kit does not have")

    def test_named_skills_are_in_kit(self):
        have = {d.name for d in SKILLS} | NOT_SKILLS
        texts = [ROOT / "bin/df", *(f for d in OURS for f in d.rglob("*.md"))]
        for f in texts:
            s = f.read_text(encoding="utf-8")
            named = set(re.findall(r"`([a-z]+(?:-[a-z]+)*)` skill\b", s))
            if f.name == "df":               # the script names skills without backquotes: "the ax and domain-modeling skills"
                named = {n for pair in re.findall(r"\b[Tt]he ([a-z]+(?:-[a-z]+)*)(?: and ([a-z]+(?:-[a-z]+)*))? skills?\b", s) for n in pair if n}
                self.assertLessEqual({"ax", "domain-modeling", "grilling", "df-router", "post-release"}, named)
            if f.parent.name == "df-router":
                named |= {n for row in re.findall(r"^\| \d+ \|[^|]*\|([^|]*)\|", s, re.M) for n in re.findall(r"`([a-z-]+)`", row)}
            if f.parent.name == "ux":
                named |= {n for row in re.findall(r"^\| [a-z\"].*?\|([^|]*)\|$", s, re.M) for n in re.findall(r"`([a-z-]+)`", row)}
            self.assertEqual(named - have, set(), f"{f.relative_to(ROOT)} names something the kit does not have")

    def test_our_skills_are_english_and_know_both_languages(self):
        """The text of a skill is English; Russian in it is only the quoted words of the human. The description has words in both languages."""
        for d in OURS:
            head, body = re.match(r"---\n(.*?)\n---\n(.*)", (d / "SKILL.md").read_text(encoding="utf-8"), re.S).groups()
            with self.subTest(d.name):
                self.assertRegex(head, "[а-яё]"); self.assertRegex(head, r"Do NOT use"); self.assertIn("## Pitfalls", body)
                for f in d.rglob("*.md"):
                    text = body if f.name == "SKILL.md" else f.read_text(encoding="utf-8")
                    for line in re.sub(r"«[^»]*»|`[^`]*`|^\|(?:[^|\n]*\|){4}$", "", text, flags=re.M).splitlines():
                        self.assertNotRegex(line, "[а-яё]{2}", f.name)

    def test_script_reads_on_old_python(self):
        """We promise Python 3.9, and before 3.12 an f-string cannot hold its own quotes."""
        old = [p for p in ("/usr/bin/python3", *map(shutil.which, ("python3.9", "python3.10", "python3.11"))) if p and Path(p).exists()
               and subprocess.run([p, "-c", "import sys; sys.exit(not (3, 9) <= sys.version_info < (3, 12))"], capture_output=True).returncode == 0]
        if not old:
            self.skipTest("There is no Python 3.9-3.11 here.")
        done = subprocess.run([old[0], "-c", "import sys; compile(open(sys.argv[1], encoding='utf-8').read(), 'df', 'exec')", str(ROOT / "bin/df")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_script_names_its_encoding(self):
        """Without this line Python 3.9 on Windows breaks a long line in the middle of a Russian letter and does not start."""
        self.assertEqual((ROOT / "bin/df").read_text(encoding="utf-8").splitlines()[1], "# coding: utf-8")

    def test_russian_does_not_come_back(self):
        """Everything we ship is English. Outside the quoted words of the human in skills, a file has only the Russian lines that RUSSIAN allows."""
        for f in files():
            if f.startswith((".df/", ".claude/", ".codex/", ".agents/", ".github/", ".scratch/", "lab/")) or f == "README.ru.md" or re.fullmatch(r"docs/media/.*\.ru\.svg", f):
                continue
            raw = (ROOT / f).read_bytes()
            with self.subTest(f):
                self.assertTrue(f.isascii(), "the file name is not ASCII")
                if b"\0" in raw:
                    continue                 # a picture
                text = raw.decode("utf-8")
                if f.startswith("skills/"):
                    text = re.sub(r'«[^»\n]*»|`[^`\n]*`|"[^"\n]*"', "", text)
                found = [f"{n}: {line.strip()[:120]}" for n, line in enumerate(text.split("\n"), 1) if CYRILLIC.search(line)]
                self.assertLessEqual(len(found), RUSSIAN.get(f, 0), "Russian lines:\n" + "\n".join(found))
                if f.endswith(".py") or f == "bin/df":      # a comment has no reason to be Russian unless it quotes the human
                    notes = [t.string for t in tokenize.tokenize(io.BytesIO(raw).readline) if t.type == tokenize.COMMENT]
                    self.assertEqual([c for c in notes if CYRILLIC.search(re.sub(r'«[^»]*»|"[^"]*"|“[^”]*”', "", c))], [])

    def test_nothing_private(self):
        names = os.environ.get("DF_PRIVATE_NAMES"); words = Path(names).read_text().split() if names else []
        own = re.compile("|".join(map(re.escape, words)) or r"(?!)", re.I)
        for f in files():
            if f.startswith((".df", ".scratch")):
                continue
            s = (ROOT / f).read_bytes().decode("utf-8", "replace")
            for x in ("github.com/smixs/fabrika", "Sergey Shima", "Сергей Шима"):       # the address of the kit and the name of the author
                s = s.replace(x, "")
            with self.subTest(f):
                self.assertIsNone(m := None if f in ("LICENSES.md", "tests/test_kit.py") else PRIVATE.search(s), m and m[0])
                if not re.search(r"^LICENSE|/LICENSE|^skills/ax/", f):      # a license must name its author
                    self.assertIsNone(m := own.search(s), m and m[0])

    def kit(self, repo):
        kit = repo.tmp / "kit"; (kit / "bin").mkdir(parents=True); shutil.copy(ROOT / "bin/df", kit / "bin/df")
        for f in ("alpha/SKILL.md", "alpha/references/old.md", "alpha/references/mine.md", "alpha/scripts/run.sh", "gone/SKILL.md"):
            (kit / "skills" / f).parent.mkdir(parents=True, exist_ok=True); (kit / "skills" / f).write_text(f + "\n")
        return kit

    def test_update_drops_what_kit_dropped(self):
        repo = Repo(self, kind=None); kit = self.kit(repo); repo.df("init", "feature", "Line", script=kit / "bin/df", code=0)
        repo.write(".claude/skills/alpha/references/mine.md", "mine\n")
        for f in ("alpha/references/old.md", "alpha/references/mine.md"):
            (kit / "skills" / f).unlink()
        shutil.rmtree(kit / "skills/gone"); (kit / "skills/alpha/scripts/new.sh").write_text("echo\n")
        repo.df("update", script=kit / "bin/df", code=0, message="mine.md")
        have = {p.relative_to(repo.root / ".claude/skills").as_posix() for p in (repo.root / ".claude/skills").rglob("*") if p.is_file()}
        self.assertEqual(have, {"alpha/SKILL.md", "alpha/references/mine.md", "alpha/scripts/run.sh", "alpha/scripts/new.sh"})
        self.assertFalse((repo.root / ".agents/skills/gone").exists()); self.assertEqual(repo.df("status", code=0).stdout.count("debt"), 0)

    def test_drafts_are_not_installed(self):
        repo = Repo(self, kind=None); kit = self.kit(repo); subprocess.run("git init -q . && git add -A", shell=True, cwd=kit, check=True); (kit / "skills/empty").mkdir(); (kit / "skills/empty/SKILL.md").write_text("draft\n"); (kit / "skills/alpha/notes.txt").write_text("draft\n")
        repo.df("init", "feature", "Line", script=kit / "bin/df", code=0)
        self.assertTrue((repo.root / ".claude/skills/alpha/SKILL.md").exists()); self.assertFalse((repo.root / ".claude/skills/alpha/notes.txt").exists() or (repo.root / ".claude/skills/empty").exists())

    def test_uninstall_leaves_no_trace(self):
        repo = Repo(self, kind=None); repo.write(".claude/settings.json", '{"model": "x"}\n'); repo.git("add", "-A"); repo.git("commit", "-qm", "mine")
        before = tree(repo.root); repo.df("init", "feature", "Line", script=ROOT / "bin/df", code=0)
        self.assertTrue((repo.root / ".claude/skills/df-router/SKILL.md").exists())
        repo.words("удали набор df"); repo.df("uninstall", "удали набор df", code=0, message="The kit is removed")
        self.assertEqual(set(tree(repo.root)), set(before)); self.assertEqual(repo.git("status", "--porcelain").stdout, "")
        self.assertFalse(repo.shared.exists())
