#!/usr/bin/env python3
"""Finds the words and tricks on a screen that make people think. It only reads.

python3 copy_gate.py [files or folders] [--all] [--json]

FIX is a mistake: exit code 1. LOOK is a question for you. No screens found: exit code 2.
"""
import argparse
from bisect import bisect_left
from collections import defaultdict
import html
import json
import os
from pathlib import Path
import re
import sys

SCREENS = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro"}
WORDS = {".json", ".yml", ".yaml", ".po", ".arb", ".strings"}; WORD_FOLDERS = {"locales", "locale", "i18n", "lang", "langs", "messages", "translations"}
SKIP = {"venv", "node_modules", "vendor", "dist", "build", "out", "coverage", "__pycache__", "__tests__"}


def any_of(*parts):
    return re.compile("(?:" + "|".join(parts) + ")", re.I)


SAYS = [       # (level, name, what to look for in the words, what to do)
    ("FIX", "a greeting nobody reads", any_of(
        r"\bwelcome\s+to\s+(?:our|the|your)\b", r"\bwe(?:'re|’re|\s+are)\s+(?:excited|thrilled|glad|happy)\s+to\b", r"\bteam\s+of\s+(?:dedicated\s+|experienced\s+)?professionals\b", r"\bwe\s+value\s+(?:each|every)\s+customer\b",
        "добро\\s+пожаловать\\s+(?:на|в)\\b", "мы\\s+рады\\s+(?:приветствовать|видеть|предложить)", "команда\\s+(?:опытных\\s+)?профессионалов", "индивидуальн\\w+\\s+подход", "широк\\w+\\s+спектр\\s+услуг"),
     "delete it and start with what the person came for"),
    ("FIX", "the page explains itself", any_of(
        r"\bin\s+this\s+section,?\s+(?:you|we)\b", r"\b(?:here|below|above)\s+you\s+(?:can|will|'ll)\s+(?:find|see|manage|choose|select|view)\b", r"\bas\s+(?:shown|you\s+can\s+see)\s+(?:above|below|here)\b",
        r"\b(?:select|click|choose|switch)\s+(?:on\s+)?(?:a|the)\s+(?:tab|category|filter|card)s?\s+(?:below|above|to)\b", r"\bscroll\s+(?:down\s+)?to\s+(?:explore|discover|learn|see)\b",
        "в\\s+этом\\s+разделе\\s+(?:вы|мы|собран|показан|представлен)", "здесь\\s+вы\\s+(?:можете|найд[её]те|увидите)", "ниже\\s+(?:представлен|показан|привед[её]н|вы\\s+)", "как\\s+видно\\s+(?:на|из)\\b", "выберите\\s+(?:вкладку|категорию|фильтр)\\s+(?:ниже|выше|чтобы)", "листайте\\s+(?:дальше|вниз)"),
     "delete the sentence. If the screen makes no sense without it, fix the layout"),
    ("FIX", "a slogan instead of a fact", any_of(
        r"\b(?:unlock|unleash)\s+(?:the\s+|your\s+)?(?:full\s+)?(?:power|potential)\b", r"\bsupercharge\s+your\b", r"\bgame[- ]chang(?:er|ing)\b", r"\bseamless(?:ly)?\s+(?:integrat|collaborat|experience|workflow|connect)", r"\bin\s+today['’]?s\s+(?:fast[- ]paced|digital|modern)\b", r"\btake\s+your\s+[^.<>\n]{2,40}\s+to\s+the\s+next\s+level\b", r"\bnot\s+just\s+(?:a|an|another)\s+[^.<>\n]{2,40}[,.–—-]\s*(?:it['’]s|but)\b",
        "раскро\\w+\\s+потенциал", "на\\s+новый\\s+уровень", "в\\s+современном\\s+(?:быстром\\s+|цифровом\\s+)?мире", "нового\\s+поколения", "без\\s+компромиссов", "будущее\\s+уже\\s+здесь", "\\bбесшовн\\w+"),
     "say what it does, with a number, a price or a time"),
    ("LOOK", "a counter over a short list", any_of(
        r"\ball\s*\(\s*(?:[1-9]|10)\s*\)", r"\bshowing\s+(?:[1-9]|10)\s+of\s+(?:[1-9]|10)\b(?!\d)", "(?<!\\w)все\\s*\\(\\s*(?:[1-9]|10)\\s*\\)", "показано\\s+(?:[1-9]|10)\\s+из\\s+(?:[1-9]|10)\\b(?!\\d)"),
     "up to ten things are found by eye: remove the filter and the counter"),
]
DECOR = re.compile(r"(?:eyebrow|kicker|hero-(?:badge|pill|kicker|stats|metrics|kpi)|(?:live|pulse|online)-dot|status-pulse)", re.I)
CURLY = r"\{(?:[^{}]|\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\})*\}"; VALUE = r"\"[^\"]*\"|'[^']*'|" + CURLY
TAG = re.compile(r"<([a-z][\w.-]*)(?=[\s/>])((?:[^<>\"'{}]|" + VALUE + r")*)>", re.I); ATTR = re.compile(r"([^\s=\"'{}<>/]+)\s*=\s*(" + VALUE + r"|[^\s\"'{}>]+)"); PLACE = re.compile("class(?:Name)?|style|type|aria-hidden|initial", re.I)
NOTE = re.compile(r"<!--.*?(?:-->|\Z)", re.S); SCRIPT = re.compile(r"/\*.*?(?:\*/|\Z)|(?:^|(?<=[\s;,(){}]))//[^\n]*", re.S | re.M)
DEAD = re.compile(r"<(title|script|style|svg|code|pre|kbd|samp)\b[^>]*>.*?</\1\s*>", re.I | re.S); STYLE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
CONTENT = re.compile(r"data-(?:reveal|aos|scroll|anim)|\breveal\b|(?<![\w-])fade(?:-in|-up)?\b|\b(?:section|article|main|card|item|row|hero|grid)\b", re.I)
PASSING = re.compile(r"\.(?:has-)?js\b|motion-ready|popup|skip-link|sr-only|visually-hidden|modal|drawer|dialog|popover|tooltip|toast|dropdown|menu|backdrop|overlay|spinner|loader|skeleton|caret|badge|grain|noise|glow|::?(?:before|after|hover|focus|active|checked|not)|\[hidden|\[aria-hidden|\[data-state|\[open", re.I)
NOT_TEXT = {"checkbox", "radio", "hidden", "range", "submit", "button", "reset", "file", "color", "image"}; ZERO = r"(?<![\w-])(?:opacity\s*:\s*[\"']?0(?:\.0+)?(?=\s*(?:[,;!}\"']|$))|visibility\s*:\s*[\"']?hidden\b)"
SIZE = re.compile(r"(?<![\w-])(?:font-size\s*:\s*(\d*\.?\d+)(px|rem)\b|fontSize\s*:\s*[\"']?(\d*\.?\d+)(px|rem|)(?=\s*[,}\"']))")
GENERIC = {"inherit", "initial", "unset", "system-ui", "-apple-system", "blinkmacsystemfont", "sans-serif", "serif", "monospace", "ui-monospace", "ui-sans-serif", "ui-serif"}
HOLE, ZOOM = ("FIX", "content is hidden until a script shows it", "show it at once: without the script, on paper and on a full shot this is an empty hole"), ("FIX", "the phone zooms the page", "the font of a field starts at 16px")


def blank(m):
    """The same place without the text, so that line numbers stay true."""
    return re.sub(r"[^\n]", " ", m[0])


def lines(text):
    ends = [m.start() for m in re.finditer("\n", text)]; return lambda at: bisect_left(ends, at) + 1


def pixels(m):
    return float(m[1] or m[3]) * (16 if "rem" in m.groups() else 1)


def typed(selector):
    """A field where people type, and not the label next to it or the hint inside."""
    last = re.split(r"[\s>+~]+(?![^\[(]*[\])])", selector)[-1]; m = re.search(r"\[\s*type\s*=\s*[\"']?(\w+)", re.sub(r":not\([^)]*\)", "", last), re.I)
    return bool(re.match(r"(?:input|textarea|select)(?![\w-])", last, re.I)) and "::" not in last and not (m and m[1].lower() in NOT_TEXT)


def rules(text):
    """(selectors with their parents, the @ blocks around, [(where, declaration)]) of every block, nested ones too."""
    stack, since = [([""], (), [])], 0
    for m in re.finditer(r"[{};]", text):
        part, where = text[since:m.start()].strip(), since + len(text[since:m.start()]) - len(text[since:m.start()].lstrip()); since = m.end(); parents, around, body = stack[-1]
        if m[0] == "{":
            if part.startswith("@"):
                stack.append((parents, (*around, part), []))
            else:
                stack.append(([" ".join((c.replace("&", p[-300:]) if "&" in c else f"{p[-300:]} {c}").split()) for p in parents for c in re.split(r",(?![^(]*\))", part)][:200], around, []))
            continue
        if part:
            body.append((where, part))
        if m[0] == "}" and len(stack) > 1:
            stack.pop(); yield parents, around, body


def css(text, first, add, seen):
    """False when this is a built file: one endless line that nobody edits."""
    text = re.sub(r"/\*.*?(?:\*/|\Z)", blank, text, flags=re.S); text = re.sub(r"url\([^)]*\)|\"[^\"\n]*[{};][^\"\n]*\"|'[^'\n]*[{};][^'\n]*'", lambda m: " " * len(m[0]), text); at = lines(text)
    if max(len(x.strip()) for x in text.split("\n")) > 5000:
        return False
    for names, around, body in rules(text):
        if any(re.match(r"@(?:-webkit-)?keyframes|@font-face", x, re.I) for x in around + tuple(names)):
            continue
        paper = any(re.match(r"@media\s+print", x, re.I) for x in around); moves = any(re.match("animation", x, re.I) for _, x in body); wide = any(re.search(r"pointer:\s*fine|hover:\s*hover", x, re.I) or any(float(n) * (1 if u == "px" else 16) >= 600 for n, u in re.findall(r"(?:min-width\s*:|width\s*>=?)\s*([\d.]+)(px|r?em)", x.lower())) for x in around); shown = ", ".join(names)[:60]
        for where, x in body:
            tell = lambda kind: add(kind[0], kind[1], first + at(where) - 1, f"{shown} {{ {x} }}", kind[2])
            if re.match(r"transition(?:-property)?\s*:\s*all\b", x, re.I):
                tell(("FIX", "everything is animated", "name what moves: transition: transform 180ms ease-out"))
            if re.match(ZERO, x, re.I) and not moves and not paper and any(CONTENT.search(n) and not PASSING.search(n) for n in names):
                tell(HOLE)
            if m := SIZE.match(x):
                if pixels(m) < 16 and not wide and not paper and any(map(typed, names)):
                    tell(ZOOM)
                if 12 <= pixels(m) <= 25:
                    seen["sizes"].add(f"{pixels(m):g}px")
            if m := re.match(r"(?:font-family|--[\w-]*font[\w-]*)\s*:\s*(.+)", x, re.I | re.S):
                face = m[1].split(",")[0].strip().strip("\"'").lower()
                if face and face not in GENERIC and not re.match(r"var\(|\d|bold|normal|inherit", face):
                    seen["fonts"].add(face)
    return True


def tag(name, at, inside, add):
    """What the attributes of one tag do to the person."""
    has = {m[1].lower().replace("classname", "class"): (m[2], m[0]) for m in ATTR.finditer(inside) if PLACE.fullmatch(m[1])}; classes = re.findall(r"[^\s\"'`{}(),?]+", has.get("class", ("",))[0]); style = has.get("style", ("",))[0]
    tell = lambda kind, what: add(kind[0], kind[1], at, f"<{name} … {what}>", kind[2])
    if name.lower() in ("input", "textarea", "select") and has.get("type", ("",))[0].strip("\"'{}").lower() not in NOT_TEXT:
        small = [c for c in classes if (m := re.fullmatch(r"!?text-(?:xs|sm|\[(\d*\.?\d+)(px|rem)\])!?", c)) and (not m[1] or float(m[1]) * (16 if m[2] == "rem" else 1) < 16)]; m = SIZE.search(style)
        if pixels(m) < 16 if m else small:          # the style wins over the class
            tell(ZOOM, m[0] if m else small[0])
    if name.lower() in ("section", "article", "main", "li", "p", "h1", "h2", "h3", "h4", "h5", "h6") and has.get("aria-hidden", ("false",))[0].strip("\"'{}") == "false":
        gone = {"opacity-0"} & set(classes); m = re.search(ZERO, style, re.I)
        if gone and not any(re.search(r"opacity-(?!0$)|animate-", c) for c in classes) or m and "animation" not in style:
            tell(HOLE, m[0] if m else gone.pop())
    if "initial" in has and re.search(r"\bopacity:\s*0\b(?!\.)", has["initial"][0]):
        tell(("LOOK", "content waits for a script", "does the first screen stay empty until the script loads?"), has["initial"][1])
    for c in classes:
        if DECOR.fullmatch(c):
            tell(("LOOK", "decoration that says nothing", "a label above a heading, a light that shows nothing real, a strip of numbers: does anyone need it?"), c)


def look(path, text, add, seen):
    """False when there is nothing here that a person wrote."""
    kind = path.suffix.lower()
    if kind == ".css":
        return css(text, 1, add, seen)
    if kind in WORDS:
        views = [text]
    else:
        text = NOTE.sub(blank, SCRIPT.sub(blank, text) if kind in (".jsx", ".tsx") else text)
        for m in STYLE.finditer(text):
            css(m[1], text.count("\n", 0, m.start(1)) + 1, add, seen)
        live = DEAD.sub(blank, text); at = lines(live)
        words = re.sub(r"&#?\w+;", lambda m: html.unescape(m[0]).replace("\n", " "), re.sub(r"</?[a-zA-Z][^<>]*>", blank, live)); views = [live, words]          # with the attributes, and the words across tags
        for m in TAG.finditer(live):
            tag(m[1], at(m.start()), m[2], add)
        same = defaultdict(list)
        for m in re.finditer(r">([^<>{}]+)<", live):
            said = " ".join(html.unescape(m[1]).split())
            if len(re.findall(r"[^\W\d_]{2,}", said)) >= 4 and not re.search(r"<t[dh]\b[^<>]*$", live[max(0, m.start() - 200):m.start()], re.I):
                same[said.casefold()].append((at(m.end(1) - len(m[1].lstrip())), said))
        for places in same.values():
            if len(places) in (2, 3):               # more is a list of the same cards
                add("LOOK", "said twice", places[1][0], f"line {places[0][0]} has it too: {places[1][1]}", "leave it where the person decides")
        for m in re.finditer(r"<p\b[^>]*>(.{0,9000}?)</p\s*>", live, re.I | re.S):
            n = len(re.findall(r"\w+", re.sub(r"<[^>]+>|\{[^{}]*\}", " ", m[1])))
            if n > 60:
                add("LOOK", "a wall of text", at(m.start()), f"{n} words: " + re.sub(r"<[^>]+>", " ", m[1]), "more than 60 words in one paragraph: cut it in half, then once more")
    for view in views:
        at = lines(view)
        for level, name, what, do in SAYS:
            for m in what.finditer(view):
                add(level, name, at(m.start()), m[0], do)
    return True


def files(targets):
    """Named files are always read. In a folder: screens, styles and the texts of translations."""
    for t in targets:
        if t.is_file():
            yield t
        for folder, dirs, names in os.walk(t) if t.is_dir() else ():
            dirs[:] = sorted(d for d in dirs if d not in SKIP and d[0] != ".")
            for p in (Path(folder) / n for n in sorted(names)):
                kind = p.suffix.lower()
                if (kind in SCREENS | {".css"} or kind in WORDS and WORD_FOLDERS & {x.lower() for x in p.relative_to(t.parent if t.name else t).parts[:-1]}) and not re.search(r"\.(?:test|spec|stories|min)\.\w+$", p.name):
                    yield p


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="*", type=Path, default=[Path(".")]); ap.add_argument("--all", action="store_true"); ap.add_argument("--json", action="store_true"); a = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    gone = [str(t) for t in a.targets if not t.exists()]
    if gone:
        ap.error("there is no " + ", ".join(gone))
    found, seen, read, unread = {}, defaultdict(set), 0, []
    for p in dict.fromkeys(q.resolve() for q in files(a.targets)):
        shown = os.path.relpath(p) if Path.cwd() in p.parents else str(p)

        def add(level, name, line, what, do):
            found.setdefault((shown, line, name), {"level": level, "file": shown, "line": line, "what": name, "text": " ".join(what.split())[:110], "do": do})
        try:
            if look(p, p.read_bytes().decode("utf-8"), add, seen):
                read += 1
            else:
                unread.append(f"{shown}: a built file, nobody edits it by hand")
        except (OSError, UnicodeDecodeError) as e:
            unread.append(f"{shown}: {type(e).__name__}")
    if not read:
        print("copy_gate: there are no screens here" + "".join(f"\nNOT READ {u}" for u in unread), file=sys.stderr); return 2
    rows = sorted(found.values(), key=lambda r: (r["level"], r["file"], r["line"]))
    for key, most, name, do in (("fonts", 2, "too many fonts", "two are enough, digits in columns take tabular-nums"), ("sizes", 5, "too many text sizes", "three below the heading are enough")):
        if len(seen[key]) > most:
            rows.append({"level": "LOOK", "file": "", "line": 0, "what": name, "text": ", ".join(sorted(seen[key], key=lambda s: (len(s), s))), "do": do})
    bad = sum(r["level"] == "FIX" for r in rows); kinds = defaultdict(list)
    for r in rows:
        kinds[r["level"], r["what"], r["do"]].append(r)
    if a.json:
        print(json.dumps({"files": read, "found": rows, "unread": unread}, ensure_ascii=False, indent=2)); return 1 if bad else 0
    print(f"{read} files: {bad} to fix, {len(rows) - bad} to look at")
    for (level, name, do), group in kinds.items():
        print(f"\n{level} {name}: {len(group)}. {do[0].upper() + do[1:]}"); shown = group if a.all else group[:10]
        for r in shown:
            print(f"  {r['file'] + ':' + str(r['line']) + '  ' if r['file'] else ''}{r['text']}")
        if len(shown) < len(group):
            print(f"  and {len(group) - len(shown)} more, see --all")
    for u in unread:
        print("NOT READ " + u)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
