"""Сборка набора: скиллы целые, лицензии на месте, чужих имён нет, установка и удаление не оставляют следов."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from support import ROOT, Repo

SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
LICENSES = (ROOT / "LICENSES.md").read_text(encoding="utf-8")
THEIRS = {m[1]: m[0] for m in re.finditer(r"^\| ([a-z-]+) \|.*", LICENSES, re.M)}
OURS = [d for d in SKILLS if d.name not in THEIRS]
NOT_SKILLS = {"orchestration", "herdr", "rex"}      # ставит сама среда, мы только называем
PRIVATE = re.compile(r"/Users/(?!you\b|me\b|name\b|username\b)[a-z]\w+/|/home/(?!you\b|user\b)[a-z]\w+/|~/dev/|(?<![\d.])(?!127\.|0\.0\.0\.0|10\.|192\.168\.|169\.254\.|203\.0\.113\.|1\.2\.3\.4)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d./])")


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file() and ".git/" not in f"{p.relative_to(root)}/"}


class KitTest(unittest.TestCase):
    def test_every_skill_is_whole(self):
        self.assertGreater(len(SKILLS), 10)
        for d in SKILLS:
            text = (d / "SKILL.md").read_text(encoding="utf-8"); head = re.match(r"---\n(.*?)\n---\n", text, re.S)
            with self.subTest(d.name):
                self.assertTrue(head, "нет шапки"); self.assertRegex(head[1], rf"(?m)^name: *[\"']?{d.name}[\"']?$")
                about = re.search(r"^description:(.*?)(?=^\w[\w-]*:|\Z)", head[1] + "\n", re.S | re.M)
                self.assertTrue(about and 20 < len(about[1].strip()) <= 1100, "описание пустое или длиннее 1024")
                for f in d.rglob("*.md"):
                    body = re.sub(r"```.*?```|`[^`\n]*`", "", f.read_text(encoding="utf-8"), flags=re.S)
                    for link in re.findall(r"\]\(([^)#\s]+)[^)]*\)", body):
                        if not re.match(r"[a-z]+:|/", link):
                            self.assertTrue((f.parent / link).exists(), f"{f.relative_to(ROOT)}: битая ссылка {link}")

    def test_foreign_skills_carry_license(self):
        for name, row in THEIRS.items():
            with self.subTest(name):
                self.assertTrue(list((ROOT / "skills" / name).glob("LICENSE*")), "нет файла лицензии"); self.assertRegex(row, r"github\.com/.*(MIT|Apache|CC-BY)")
        for d in OURS:                       # у наших либо своя лицензия, либо общая из корня
            self.assertNotRegex((d / "SKILL.md").read_text(encoding="utf-8")[:1500], r"(?i)author:|copyright")

    def test_fabrika_map_names_every_skill_once(self):
        named = re.findall(r"^\| `([a-z-]+)` \|", (ROOT / "skills/fabrika/references/map.md").read_text(encoding="utf-8"), re.M)
        self.assertEqual(sorted(named), sorted(d.name for d in SKILLS if d.name != "fabrika"), "карта фабрики разошлась со скиллами")
        door = (ROOT / "skills/fabrika/SKILL.md").read_text(encoding="utf-8")
        self.assertEqual({n for row in re.findall(r"^\|[^|]*\|([^|]*)\|$", door, re.M) for n in re.findall(r"`([a-z]+(?:-[a-z]+)*)`", row)} - {d.name for d in SKILLS}, set(), "дверь ведёт туда, чего в наборе нет")

    def test_named_skills_are_in_kit(self):
        have = {d.name for d in SKILLS} | NOT_SKILLS
        texts = [ROOT / "bin/df", *(f for d in OURS for f in d.rglob("*.md"))]
        for f in texts:
            s = f.read_text(encoding="utf-8")
            named = set(re.findall(r"скилл(?:а|е|у|ом|ы)? `?([a-z]+(?:-[a-z]+)*)`?", s)) | set(re.findall(r"`([a-z]+(?:-[a-z]+)*)` skill\b", s))
            if f.parent.name == "df-router":
                named |= {n for row in re.findall(r"^\| \d+ \|[^|]*\|([^|]*)\|", s, re.M) for n in re.findall(r"`([a-z-]+)`", row)}
            if f.parent.name == "ux":
                named |= {n for row in re.findall(r"^\| [a-z\"].*?\|([^|]*)\|$", s, re.M) for n in re.findall(r"`([a-z-]+)`", row)}
            self.assertEqual(named - have, set(), f"{f.relative_to(ROOT)} зовёт то, чего в наборе нет")

    def test_our_skills_are_english_and_know_both_languages(self):
        """Текст скилла английский; по-русски в нём только слова скрипта и человека. В описании есть слова на обоих языках."""
        for d in OURS:
            head, body = re.match(r"---\n(.*?)\n---\n(.*)", (d / "SKILL.md").read_text(encoding="utf-8"), re.S).groups()
            with self.subTest(d.name):
                self.assertRegex(head, "[а-яё]"); self.assertRegex(head, r"Do NOT use"); self.assertIn("## Pitfalls", body)
                for f in d.rglob("*.md"):
                    text = body if f.name == "SKILL.md" else f.read_text(encoding="utf-8")
                    for line in re.sub(r"«[^»]*»|`[^`]*`|^\|(?:[^|\n]*\|){4}$", "", text, flags=re.M).splitlines():
                        self.assertNotRegex(line, "[а-яё]{2}", f.name)

    def test_nothing_private(self):
        names = os.environ.get("DF_PRIVATE_NAMES"); words = Path(names).read_text().split() if names else []
        own = re.compile("|".join(map(re.escape, words)) or r"(?!)", re.I)
        ls = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True)
        for f in ls.stdout.split("\n") if ls.returncode == 0 else [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if "__pycache__" not in p.parts]:      # архив без git
            if not f or not (ROOT / f).is_file() or f.startswith((".df", ".scratch")):
                continue
            s = (ROOT / f).read_bytes().decode("utf-8", "replace")
            for x in ("github.com/smixs/fabrika", "Sergey Shima", "Сергей Шима"):       # адрес набора и имя автора
                s = s.replace(x, "")
            with self.subTest(f):
                self.assertIsNone(m := None if f in ("LICENSES.md", "tests/test_kit.py") else PRIVATE.search(s), m and m[0])
                if not re.search(r"^LICENSE|/LICENSE|^skills/ax/", f):      # имя автора в лицензии обязано быть
                    self.assertIsNone(m := own.search(s), m and m[0])

    def kit(self, repo):
        kit = repo.tmp / "kit"; (kit / "bin").mkdir(parents=True); shutil.copy(ROOT / "bin/df", kit / "bin/df")
        for f in ("alpha/SKILL.md", "alpha/references/old.md", "alpha/references/mine.md", "alpha/scripts/run.sh", "gone/SKILL.md"):
            (kit / "skills" / f).parent.mkdir(parents=True, exist_ok=True); (kit / "skills" / f).write_text(f + "\n")
        return kit

    def test_update_drops_what_kit_dropped(self):
        repo = Repo(self, kind=None); kit = self.kit(repo); repo.df("init", "feature", "Строка", script=kit / "bin/df", code=0)
        repo.write(".claude/skills/alpha/references/mine.md", "моё\n")
        for f in ("alpha/references/old.md", "alpha/references/mine.md"):
            (kit / "skills" / f).unlink()
        shutil.rmtree(kit / "skills/gone"); (kit / "skills/alpha/scripts/new.sh").write_text("echo\n")
        repo.df("update", script=kit / "bin/df", code=0, message="mine.md")
        have = {str(p.relative_to(repo.root / ".claude/skills")) for p in (repo.root / ".claude/skills").rglob("*") if p.is_file()}
        self.assertEqual(have, {"alpha/SKILL.md", "alpha/references/mine.md", "alpha/scripts/run.sh", "alpha/scripts/new.sh"})
        self.assertFalse((repo.root / ".agents/skills/gone").exists()); self.assertEqual(repo.df("status", code=0).stdout.count("долг"), 0)

    def test_drafts_are_not_installed(self):
        repo = Repo(self, kind=None); kit = self.kit(repo); subprocess.run("git init -q . && git add -A", shell=True, cwd=kit, check=True); (kit / "skills/empty").mkdir(); (kit / "skills/empty/SKILL.md").write_text("черновик\n"); (kit / "skills/alpha/notes.txt").write_text("черновик\n")
        repo.df("init", "feature", "Строка", script=kit / "bin/df", code=0)
        self.assertTrue((repo.root / ".claude/skills/alpha/SKILL.md").exists()); self.assertFalse((repo.root / ".claude/skills/alpha/notes.txt").exists() or (repo.root / ".claude/skills/empty").exists())

    def test_uninstall_leaves_no_trace(self):
        repo = Repo(self, kind=None); repo.write(".claude/settings.json", '{"model": "x"}\n'); repo.git("add", "-A"); repo.git("commit", "-qm", "моё")
        before = tree(repo.root); repo.df("init", "feature", "Строка", script=ROOT / "bin/df", code=0)
        self.assertTrue((repo.root / ".claude/skills/df-router/SKILL.md").exists())
        repo.words("удали набор df"); repo.df("uninstall", "удали набор df", code=0, message="Набор убран")
        self.assertEqual(set(tree(repo.root)), set(before)); self.assertEqual(repo.git("status", "--porcelain").stdout, "")
        self.assertFalse(repo.shared.exists())
