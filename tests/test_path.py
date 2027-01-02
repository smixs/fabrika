"""The path to the code: new work goes through eight gates, a small one through one file."""
import datetime
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
import unittest

from support import ADR, BUG, CFG, GRILL, MODEL, PYTHON, SOURCE, Repo, tla_environment

ANSWERS = ("One room is enough", "No names, just the number", "We will not release it anywhere")
FULL = "# Guest counter\n" + "".join(f"\n### Question {n}\nRecommendation: option {n}, the simplest one.\nHuman's answer: \"{q}\" (word {{{n}}})\n" for n, q in enumerate(ANSWERS)) + "\n## Open\nnone\n"
RULES = "| # | Rule | Trait | Check |\n|---|---|---|---|\n| R1 | A room never holds more guests than its limit | states, pii | `Tiny!Limit` |\n"
AGENTS = "# Guest counter\nThe program counts the guests in a room and prints the number as one line.\n\n| You do | Read |\n|---|---|\n| change the count | [words](GLOSSARY.md) |\n| change a rule | [rules](INVARIANTS.md) |\n\nThe check command: `python3 -m unittest`. Nothing is stored on disk, there are no outside services.\n"
WORDS = "| Word | Meaning |\n|---|---|\n| guest | a person who came into the room |\n| room | a place with its own limit of seats |\n| limit | how many guests fit in at once |\n"
DEPLOY = "---\nchecked_at: {day}\nkind: none\n---\n# Where it lives\nThe program runs on the owner's computer with one command. There is no server, no domain and no bill, so there is nothing to roll back or watch.\n## Why no release\nHuman's answer: \"We will not release it anywhere\" (word {word})\n"
SPEC = """# Guest counter
## What we build
The program takes entries and exits and prints how many guests are in the room now.
## Done when
1. Two came in, one left, it prints 1: `python3 check.py enter`
2. A guest over the limit is refused: `python3 check.py limit`
3. Leaving an empty room keeps the counter at zero: `python3 check.py empty`
## Not doing
No names of guests and no history of visits.
## On failure
An unknown command prints a hint and changes nothing.
"""
TASKS = "| # | Task | Done | After | Check |\n|---|---|---|---|---|\n| 1 | count entries and exits | 1, 3 | none | `python3 check.py enter` |\n| 2 | room limit | 2 | 1 | `python3 check.py limit` |\n"
RADIUS = "| Place | How it is touched | Check |\n|---|---|---|\n| result.py | prints the number from the new counter | `python3 result.py` |\n| rooms.py, new | the counter itself | `python3 check.py enter` |\n"
REVIEW = "# Review\nI ran the program with zero, minus and twice in a row, all answers match the promise.\n## Findings\n| # | Score | Finding | Decision |\n|---|---|---|---|\n| 1 | 7 | a refund of zero crashed | {} |\n\n## Done when\n1. The refund is right: `python3 -c \"import result; assert result.payment(2) == 200\"`\n"


# The same papers in Russian: the human and the agent may write in either language.
RU_ANSWERS = ("Счёт нужен для одной комнаты", "Имена хранить не надо", "Выкладывать никуда не будем")
RU_FULL = "# Счётчик гостей\n" + "".join(f"\n### Вопрос {n}\nРекомендация: оставить самое простое, развилок меньше.\nОтвет человека: «{q}» (слово {{{n}}})\n" for n, q in enumerate(RU_ANSWERS)) + "\n## Открыто\nнет\n"
RU_AGENTS = "# Счётчик гостей\nПрограмма считает гостей в комнате и печатает число одной строкой.\n\n| Делаешь | Читай |\n|---|---|\n| правишь счёт | [слова](GLOSSARY.md) |\n| меняешь правило | [правила](INVARIANTS.md) |\n\nКоманда проверки: `python3 -m unittest`. Данные на диск не пишем, внешних служб нет.\n"
RU_WORDS = "| Слово | Смысл |\n|---|---|\n| гость | человек, который вошёл в комнату |\n| комната | место со своим пределом мест |\n| предел | сколько гостей помещается сразу |\n"
RU_RULES = "| № | Правило | Признак | Проверка |\n|---|---|---|---|\n| П1 | Гостей в комнате не бывает больше предела | нет | `Tiny!Limit` |\n"
RU_DEPLOY = "---\nchecked_at: {day}\nkind: none\n---\n# Где живёт\nПрограмма запускается на компьютере владельца одной командой, сервера, домена и расходов у неё нет совсем. Поэтому откатывать и наблюдать здесь нечего.\n## Почему не выкладываем\nОтвет человека: «Выкладывать никуда не будем» (слово {word})\n"
RU_SPEC = """# Счётчик гостей
## Что делаем
Программа принимает вход и выход гостя и печатает, сколько человек сейчас в комнате.
## Готово, когда
1. Вошли двое, один вышел, печатает 1: `python3 check.py enter`
2. Гость сверх предела не входит: `python3 check.py limit`
3. Выход из пустой комнаты не уводит счёт ниже нуля: `python3 check.py empty`
## Не делаем
Имена гостей и историю посещений не храним.
## При отказе
Непонятная команда печатает подсказку и ничего не меняет.
"""
RU_TASKS = "| № | Задача | Готово | После | Проверка |\n|---|---|---|---|---|\n| 1 | счёт входа и выхода | 1, 3 | нет | `python3 check.py enter` |\n| 2 | предел комнаты | 2 | 1 | `python3 check.py limit` |\n"
RU_RADIUS = "| Место | Чем задето | Проверка |\n|---|---|---|\n| result.py | печатает число через новый счёт | `python3 result.py` |\n| rooms.py, новый | сам счёт | `python3 check.py enter` |\n"
RU_ADR = """# Вывод результата
Начальное значение берём из примера входного файла.
## Отвергнуто
- Запрашивать значение при запуске дольше одной команды.
## Последствия
- Строку вывода проверяем на исходном примере во временной папке.
"""
RU_REVIEW = "Проверил: пробовал ноль, минус и повтор, всё отвечает как обещано в README проекта\n## Находки\n{}\n\n## Готово, когда\n1. Возврат считает верно: `python3 -c \"import result; assert result.payment(2) == 200\"`\n"


def png(width):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, 800) + b"\x08\x02\x00\x00\x00"


def say(repo, answers):
    """The human writes the answers; returns their word numbers."""
    said = []
    for q in answers:
        repo.words(q); said.append(json.loads((repo.shared / "human.jsonl").read_text().splitlines()[-1])["n"])
    repo.alive(); return said


def project(test, title="Guest counter", papers=False):
    """A new project that has passed gates 1–4, and with papers also 6–8."""
    tla_environment(test); repo = Repo(test, kind="new", title=title)
    repo.said = say(repo, ANSWERS)
    body = {".df/01-grill.md": FULL.format(*repo.said), "AGENTS.md": AGENTS, "GLOSSARY.md": WORDS, "INVARIANTS.md": RULES, "docs/adr/0001-count.md": ADR,
            "DEPLOY.md": DEPLOY.format(day=datetime.date.today(), word=repo.said[2]),
            "specs/tla/Tiny.tla": MODEL.replace("x = 10 THEN 0", "x = 10 /\\ ~Broken THEN 0"), "specs/tla/Tiny.cfg": CFG, "specs/tla/Tiny-broken.cfg": CFG.replace("FALSE", "TRUE"),
            "specs/tla/Tiny.checks.json": json.dumps({"target": "Tiny", "cases": ["Tiny.cfg", "Tiny-broken.cfg=12:Limit"]})}
    body.update({".df/06-spec.md": SPEC, ".df/07-tasks.md": TASKS, ".df/08-radius.md": RADIUS} if papers else {})
    for f, t in body.items():
        repo.write(f, t)
    if papers:
        repo.df("check", code=0, message="The code is open"); repo.hook("UserPromptSubmit", prompt="Go on.", code=0)
    return repo


class PathTest(unittest.TestCase):
    def test_russian_papers_open_the_code(self):
        """The human and the papers are Russian: the whole path to the code goes the same way as in English."""
        repo = project(self, title="Счётчик гостей"); day = datetime.date.today()
        for answers, full, spec, tasks, radius, other, wrong, opened, asks, new, fixed in (
                (ANSWERS, FULL, SPEC, TASKS, RADIUS, {}, ("just the number", "only a number"), ("## Open\nnone", "## Open\nwho pays?"), ("### Question 0", "### Open to everyone or invite only?"), ("rooms.py, new", "src/new/rooms.py"), DEPLOY),
                (RU_ANSWERS, RU_FULL, RU_SPEC, RU_TASKS, RU_RADIUS, {"AGENTS.md": RU_AGENTS, "GLOSSARY.md": RU_WORDS, "INVARIANTS.md": RU_RULES, "docs/adr/0001-count.md": RU_ADR}, ("хранить не надо", "хранить надо"), ("## Открыто\nнет", "## Открыто\nкто платит?"), ("### Вопрос 0", "### Открыто всем или по приглашению?"), ("rooms.py, новый", "src/новый/rooms.py"), RU_DEPLOY)):
            said = say(repo, answers); grill = full.format(*said)
            for f, t in {**other, ".df/06-spec.md": spec, ".df/07-tasks.md": tasks, ".df/08-radius.md": radius, "DEPLOY.md": fixed.format(day=day, word=said[2])}.items():
                repo.write(f, t)
            repo.write(".df/01-grill.md", grill.replace(*wrong)); repo.df("check", code=1, message="this message has no such phrase")
            repo.write(".df/01-grill.md", grill.replace(*opened)); repo.df("check", code=1, message="the section “Open”")
            repo.write(".df/01-grill.md", grill.replace(opened[0], "").replace(*asks)); repo.df("check", code=1, message="the section “Open”")
            repo.write(".df/01-grill.md", grill); repo.write(".df/08-radius.md", radius.replace(*new)); repo.df("check", code=1, message="is not in the project")
            repo.write(".df/08-radius.md", radius); repo.df("check", code=0, message="The code is open")

    def test_english_words_of_human(self):
        d = runpy.run_path(os.environ.get("DF_TEST_BIN") or str(SOURCE)); yes = d["ship_yes"]
        for t in ("ship it", "Yes, ship it", "ok, release it now", "go ahead and deploy", "you can publish it", "Looks good. Ship it!", "Release the new version", "release this version", "deploy to production", "выкладывай", "да, выкладывай"):
            self.assertTrue(yes(t), t)
        for t in ("don't ship it", "do not release it", "ship it tomorrow", "ship it when the tests pass", "is it ready to ship?", "should we deploy?", "not yet", "не выкладывай", "выкладывай завтра", "he said: ship it", "I am not sure yet. Ship it", "I want three buttons: save, preview, publish", "I can’t ship it", "never ship it", "You cannot deploy it", "dont ship it", "unless broken, ship it", "hold off. ship it"):
            self.assertFalse(yes(t), t)
        for t, want in (("удали набор df", 1), ("Удали набор df, пожалуйста", 1), ("remove fabrika from the project", 1), ("Uninstall df", 1), ("remove the empty rows from df", 0), ("удали строки из df", 0), ("убери фабрику из заголовка", 0), ("should I remove df?", 0), ("Remove Fabrika. Stop, keep it installed.", 0), ("Удали набор df. Хотя оставь", 0), ("Yes, please remove df", 1)):
            self.assertEqual(bool(d["GONE"].fullmatch(t)), bool(want), t)
        self.assertEqual(d["ANSWER"]('Human’s answer: "a "quoted" word" (word 5)'), [('a "quoted" word', "5")])
        self.assertEqual(d["ANSWER"]('Ответ человека: «а»\nОтвет человека: «б "в"» (слово 3)\nHuman\'s answer: “no” (word 4)'), [('б "в"', "3"), ("no", "4")])

    def test_english_refusal_is_never_a_yes(self):
        """“Do not…” and “isn't” permit nothing: no gate skip, no accepted edits, no removal of the kit."""
        for t in ("do not skip gate 1", "don’t skip gate 1", "never skip gate 1", "I can't skip gate 1", "не хочу пропускать ворота 1", "ворота 1 пропускать нельзя", "пропустить ворота 1, если тесты зелёные", "Skip gate 1. No, cancel that.", "пропустить ворота 1. Хотя нет", "skip gate 10"):
            repo = Repo(self); repo.df("init", "new", "Counter", code=0); repo.words(t); repo.alive(); repo.df("skip", "1", t, code=1, message="these words give no permission")
        repo.words("skip gate 1"); repo.alive(); repo.df("skip", "1", "skip gate 1", code=0)
        for t in ("these aren't my changes", "my changes, but not that file", "верни мои правки назад", "is this not a secret?", "this isn’t my edits"):
            repo.words(t); repo.alive(); repo.df("accept", t, code=1, message="these words give no permission")
        repo.words("it is not a secret"); repo.alive(); repo.df("accept", "it is not a secret", code=0)
        for t in ("Do not remove df from the project", "Remove Fabrika. Stop, keep it installed.", "не убери набор df", "don’t uninstall df"):
            repo.words(t); repo.alive(); repo.df("uninstall", t, code=1); self.assertTrue((repo.root / ".df/df").exists())

    def test_new_project_needs_spec_tasks_and_radius(self):
        repo = project(self)
        repo.df("check", code=1, message="Gate 6, spec, closed")
        repo.write(".df/06-spec.md", SPEC.replace("3. Leaving", "Leaving").replace(": `python3 check.py limit`", "").replace(": `python3 check.py empty`", ""))
        out = repo.df("check", code=1).stderr
        self.assertIn("has 2 items, three or more are needed", out); self.assertIn("item 2 has no command in backticks", out)
        repo.write(".df/06-spec.md", SPEC)
        repo.write(".df/07-tasks.md", TASKS.replace("1, 3", "1").replace("| 2 | 1 |", "| 2 | 5 |"))
        out = repo.df("check", code=1).stderr
        self.assertIn("item 3 of “Done when” is not covered by any task", out); self.assertIn("stands after 5", out)
        repo.write(".df/07-tasks.md", TASKS); repo.write(".df/08-radius.md", RADIUS.replace("result.py | pri", "missing.py | pri"))
        repo.df("check", code=1, message="“missing.py” is not in the project"); repo.pre(code=2, message="Writing code is closed")
        repo.write(".df/08-radius.md", RADIUS)
        repo.df("check", code=0, message="The code is open"); repo.hook("UserPromptSubmit", prompt="Go on.", code=0); repo.pre(code=0)
        repo.write(".df/06-spec.md", SPEC + "\nWe added a condition.\n"); repo.pre(code=2, message="current gate is 6")

    def test_words_of_spec_are_read_as_human_means_them(self):
        repo = project(self, papers=True); read = runpy.run_path(str(SOURCE))["promises"]
        for spec in (SPEC.replace("history of visits", "passwords, payments or access from other devices").replace("it prints 1: `", "the command `enter` prints 1: `"),
                     RU_SPEC.replace("историю посещений", "пароли, оплату, доступ с других устройств").replace("печатает 1: `", "команда `enter` печатает 1: `")):
            repo.write(".df/06-spec.md", spec); out = repo.df("check", code=0, message="The code is open").stdout
            self.assertNotIn("access rights", repo.df("status", code=0).stdout + out)                 # what we are not doing is not a trait
            self.assertEqual([c for _, _, c in read(None, spec)][0], "python3 check.py enter")   # a name in backticks is not a command

    def test_only_a_plain_yes_is_consent(self):
        """Consent to the mockup is judged by the whole message: one extra word, and we ask again."""
        yes = runpy.run_path(os.environ.get("DF_TEST_BIN") or str(SOURCE))["agrees"]
        for t in ("да", "Да, подходит!", "хорошо, делай", "Макет посмотрел, всё нравится. Делай дальше", "yes", "LGTM", "Looks good, ship it", "Yes, no changes needed", "That’s great, thanks!", "I looked at the mockup and I like it, go ahead."):
            self.assertTrue(yes(t), t)
        for t in ("не супер", "это не да", "да нет", "Не отлично, честно говоря", "Мне не очень. Хорошо бы крупнее", "Да, кнопку крупнее", "Too dark. Make it look great", "It would be great if you started over", "This is far from perfect",
                  "Yes, make the button bigger", "looks like the mockup", "I like the old one", "ok?", ""):
            self.assertFalse(yes(t), t)

    def test_english_approval_is_understood(self):
        repo = project(self, "Guest counter page")
        (repo.root / ".df/shots").mkdir(); [(repo.root / f".df/shots/before-{w}.png").write_bytes(png(w)) for w in (390, 1440)]
        for text, ok in (("I don't like it", 0), ("No, it is not what I asked for", 0), ("This isn't good", 0), ("Not great", 0), ("I don’t like it", 0), ("nope, make a good one", 0), ("Good, but the button is too small", 0), ("LGTM", 1), ("Looks great, go ahead", 1)):
            repo.words(text); repo.alive(); n = json.loads((repo.shared / "human.jsonl").read_text().splitlines()[-1])["n"]
            repo.write("BRIEF.md", f'# Counter screen\nThe cafe owner opens the page on a phone and sees within four seconds how many seats are left. The main thing is one large number, with two buttons below it.\n## Approval\nHuman\'s answer: "{text}" (word {n})\n')
            out = repo.df("check", code=1).stderr
            (self.assertIn if ok else self.assertNotIn)("Gate 6", out); (self.assertNotIn if ok else self.assertIn)("this is not a plain yes", out)

    def test_screen_needs_shots_and_consent(self):
        repo = project(self, "Страница со счётчиком гостей")          # the screen, the brief and the consent are all in Russian
        repo.df("check", code=1, message="Gate 5, mockup, closed")
        repo.write("BRIEF.md", "# Экран счётчика\nВладелец кафе открывает страницу с телефона и за четыре секунды видит, сколько мест осталось. Одно крупное число и две кнопки.\n## Согласие\nОтвет человека: «No names, just the number» (слово %d)\n" % repo.said[1])
        repo.df("check", code=1, message="there is no shot of width 1440")
        (repo.root / ".df/shots").mkdir(); (repo.root / ".df/shots/before-390.png").write_bytes(png(780)); (repo.root / ".df/shots/before-1440.png").write_bytes(png(1200))
        out = repo.df("check", code=1).stderr
        self.assertNotIn("width 390", out); self.assertIn("width 1440", out)
        (repo.root / ".df/shots/before-1440.png").write_bytes(png(1440))
        repo.df("check", code=1, message="was said before the mockup existed"); repo.words("Макет подходит"); repo.alive(); n = json.loads((repo.shared / "human.jsonl").read_text().splitlines()[-1])["n"]
        repo.write("BRIEF.md", (repo.root / "BRIEF.md").read_text().replace(f"«No names, just the number» (слово {repo.said[1]})", f"«Макет подходит» (слово {n})"))
        repo.df("check", code=1, message="Gate 6")

    def test_small_bug_is_one_check(self):
        repo = Repo(self, kind="feature"); repo.df("run", "test", "--", "false", code=0); repo.write(".df/01-grill.md", BUG)
        self.assertEqual(repo.df("check", code=0, message="The code is open").stdout.count(": passed."), 1)

    def test_markup_in_code_asks_for_mock(self):
        repo = project(self, papers=True)
        repo.pre(code=0); repo.write("result.py", "print('<div class=count>1</div>')\n"); repo.post(code=0)
        self.assertRegex(repo.df("status", code=0).stdout, r"mockup +closed")

    def test_refusal_offers_short_way_first(self):
        out = Repo(self).pre(code=2).stderr
        self.assertLess(out.index("The short way"), out.index("skip")); self.assertNotIn("skip gate", out)

    def light(self):
        repo = Repo(self, kind=None); repo.df("init", script=repo.script, code=0, message="Make ordinary changes right away")
        repo.git("add", "-A"); repo.git("commit", "-qm", "kit"); return repo

    def test_ordinary_edit_is_free(self):
        """An ordinary change: no questions, no documents; about the size and a key we speak once."""
        repo = self.light()
        self.assertNotIn("1, questions", repo.hook("SessionStart", code=0).stdout)
        repo.pre(code=0); repo.write("result.py", "value = 1\n"); self.assertEqual(repo.post(code=0).stdout, "")
        repo.git("add", "-A"); repo.git("commit", "-qm", "edit"); repo.df("ci", "--base", repo.base, code=0, message="An ordinary change")
        repo.pre(code=0); repo.write("result.py", "value = 1\n" * 210); self.assertIn("over 200 lines", repo.post(code=0).stdout)
        repo.pre(code=0); self.assertEqual(repo.post(code=0).stdout, "")
        self.assertFalse((repo.root / ".df/gates.json").exists()); repo.df("next", code=0, message="the code is open")
        repo.write("result.py", "k = '" + "AKIA" + "IOSFODNN7EXAMPLF'\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "key"), 1, "Looks like a key")
        repo.words("это не секрет"); repo.df("accept", "это не секрет", code=0); repo.git("commit", "-qm", "not a key")

    REVIEW = "I tried zero, a minus and the same call twice, everything answers as the README of the project promises\n## Findings\nnone\n\n## Done when\n1. The refund is right: `python3 -c \"import result; assert result.payment(2) == 200\"`\n"

    def test_critical_code_needs_acceptance(self):
        """Money, access, personal data: writing is allowed, saving is not until someone other than the author has accepted this content."""
        repo = self.light(); save = lambda n: repo.expect(repo.run("git", "commit", "-qam", "money"), n)
        repo.write("result.py", "def payment(n):\n    k = 100\n    return n * k\n"); repo.git("add", "-A"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "before the kit"); base = repo.git("rev-parse", "HEAD").stdout.strip()
        repo.pre(code=0); repo.write("result.py", "def payment(n):\n    k = 1000\n    return n * k\n"); self.assertIn("start one subagent", repo.post(code=0).stdout)
        repo.pre(code=0); save(1)                                        # the word stands nearby, not in the changed line
        accept = lambda who, n, msg="": (repo.pre("Bash", who=who, command=".df/df check 10", code=0), repo.df("check", "10", who=who, code=n, message=msg), repo.post("Bash", who=who, command=".df/df check 10"))
        repo.df("init", "feature", "Release", code=0); save(1); repo.df("init", code=0); save(1)
        repo.write(".df/10-review.md", self.REVIEW); accept("a", 1, "you are the author of this code")          # init does not erase the author
        repo.write("result.py", "def payment(n):\n    k = 100\n    return int(n * k)\n"); repo.write(".df/10-review.md", self.REVIEW)
        accept("a", 1, "you are the author of this code"); accept("b", 0, "passed"); self.assertFalse((repo.root / ".df/10-review.md").exists())
        repo.write("result.py", "def payment(n):\n    k = 100\n    return int(n * k) + 1\n"); save(1)
        repo.write(".df/10-review.md", self.REVIEW); accept("b", 1, "of “Done when” fails")                # the script runs the reviewer's commands itself
        repo.write("result.py", "def payment(n):\n    k = 100\n    return int(n * k)\n"); repo.git("add", "-A"); save(0); repo.df("ci", "--base", base, code=0, message="CI is green")
        repo.write("result.py", "def payment(n):\n    k = 7\n    return n * k\n"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qam", "bypass"); repo.df("ci", "--base", base, code=1, message="was not reviewed in this form")

    PAST = "there was no review of it in this form"; PAY = "def payment(n):\n    return n * {}\n"

    def sender(self, repo, *servers):
        """Servers next to the repository, a commit past our hook, a push that must end with this code."""
        for name in servers:
            repo.git("init", "-q", "--bare", repo.tmp / name); repo.git("remote", "add", name, repo.tmp / name)
        save = lambda *a: (repo.git("add", "-A"), repo.git("commit", "--no-verify", "-qm", "past", *a))
        return save, lambda f, body, *a: (repo.write(f, body), save(*a)), lambda n, msg=None, *a, to="origin", what="HEAD": repo.expect(repo.run("git", "push", "-q", *a, to, what), n, msg).stderr

    def test_push_stops_what_went_past_the_commit(self):
        """git commit --no-verify skips our hook, so the push looks at what the server will get, like CI. The human has a way out."""
        pay, past = self.PAY.format, self.PAST; repo = Repo(self, kind=None); repo.write("old.py", pay(1)); repo.git("add", "-A"); repo.git("commit", "-qm", "before the kit"); repo.df("init", script=repo.script, code=0)
        save, skip, push = self.sender(repo, "origin", "second"); repo.write("src/pay.py", pay(100)); repo.git("add", "src"); repo.git("commit", "--no-verify", "-qm", "payment"); save()
        said = push(1, past); self.assertIn("src/pay.py", said); self.assertNotIn("old.py", said); self.assertEqual(repo.git("ls-remote", "origin").stdout, "")      # the kit came into git after the payment, and the server is empty
        skip("label.py", "value = 1\n"); repo.git("commit", "-q", "--amend", "-m", "through the hook"); push(1, "git push --no-verify")
        push(0, None, "--no-verify"); skip("result.py", "value = 1\n"); push(0); self.assertNotIn("reset --soft", push(1, past, to="second"))      # the human sent it in person, but only there: that history is not rewritten; an ordinary change is free
        skip("src/pay.py", pay(7), "--date=1970-01-01T00:00:00Z"); repo.git(*re.search(r"git (reset --soft \w+\^)", push(1, past))[1].split())
        repo.expect(repo.run("git", "commit", "-qm", "again"), 1, "there was no review: src/pay.py"); repo.write(".df/10-review.md", self.REVIEW.replace("import result; assert result.payment(2) == 200", "import sys; sys.path.insert(0, 'src'); import pay; assert pay.payment(2) == 14"))
        repo.pre("Bash", who="b", command=".df/df check 10", code=0); repo.df("check", "10", who="b", code=0); repo.git("add", "src"); repo.git("commit", "-qm", "again"); push(1, "save .df in git too"); save(); push(0)
        skip("src/pay.py", pay(8)); repo.write("src/pay.py", pay(7)); repo.write(".df/critical.txt", "!src/pay.py\n"); push(1, past)      # the folder holds the accepted version and an exception, but something else goes out
        save(); push(0); repo.write(".df/critical.txt", "\n"); repo.git("mv", "src/pay.py", "src/helper.py"); save(); push(1, "src/helper.py")

    def test_push_compares_with_the_server(self):
        """What the server already has is not asked about again, whichever branch or address it is, and nobody else's work is taken back."""
        pay, past = self.PAY.format, self.PAST; repo = self.light(); save, skip, push = self.sender(repo, "origin"); to = lambda b: {"what": f"HEAD:{b}"}; push(0, **to("main")); repo.git("push", "-q", repo.tmp / "origin", "HEAD:direct")
        main = repo.git("branch", "--show-current").stdout.strip(); repo.git("switch", "-qc", "topic"); skip("two.py", "value = 2\n"); push(0, **to("topic")); repo.git("switch", "-q", main); skip("src/one.py", pay(3)); push(1, past, **to("main"))
        repo.git("push", "-q", "origin", "--delete", "direct"); push(0, None, "--no-verify", to=repo.tmp / "origin", **to("direct")); skip("note.txt", "text\n"); push(0, to=repo.tmp / "origin", **to("direct")); push(1, past, **to("main")); push(0, None, "--no-verify", **to("main"))
        repo.git("switch", "-q", "topic"); repo.git("merge", "-q", "--no-edit", main); push(0, **to("topic")); base = repo.git("rev-parse", main).stdout      # the payment came from the main branch of the server
        skip("src/pay.py", pay(4)); push(0, None, "--no-verify", **to("topic")); push(1, past, **to("main")); push(1, past, **to("another")); skip("note.txt", "a draft\n"); push(0, **to("topic"))      # the human let it out only as a draft
        repo.git("switch", "-q", main); skip("three.py", "value = 3\n"); push(0, **to("main")); repo.git("switch", "-q", "topic"); repo.git("merge", "-q", "--no-edit", main); base = repo.git("rev-parse", main).stdout; said = push(1, past, **to("main")); self.assertIn(" && git merge --squash ", said)
        for command in re.search(r"git (switch -c \S+ \w+) && git (merge --squash \w+)", said).groups():
            repo.git(*command.split())
        self.assertEqual(repo.git("rev-parse", "HEAD").stdout, base); self.assertEqual(repo.git("diff", "--cached", "--name-only").stdout, "note.txt\nsrc/pay.py\ntwo.py\n")

    def test_push_looks_at_the_first_commit_too(self):
        """A history that starts anew has no common ancestor with the server: its first commit is compared as well. The advice is followed to the end."""
        pay, past = self.PAY.format, self.PAST; repo = self.light(); repo.git("branch", "-M", "main"); repo.write("old.py", pay(1)); repo.git("add", "-A"); repo.git("commit", "--no-verify", "-qm", "by hand"); save, skip, push = self.sender(repo, "origin", "second")
        anew = lambda name, f, body: (repo.git("checkout", "-q", "--orphan", name), skip(f, body)); push(0, None, "--no-verify", what="HEAD:main"); anew("same", "note.txt", "text\n"); push(0, None, "--force", what="HEAD:main")      # the history is new, the code is the one the server has
        advice = re.compile(r"git switch -c for-review (\w+) && git reset --soft \$\(git commit-tree (\w+) -m start\)")
        def back(at, said):                    # the history has no common ancestor with the server and begins with the payment
            self.assertRegex(said, advice); tip, empty = advice.search(said).groups(); tree = at.git("rev-parse", "HEAD^{tree}").stdout; at.git("switch", "-qc", "for-review", tip); at.git("reset", "--soft", at.git("commit-tree", empty, "-m", "start").stdout.strip())
            self.assertEqual(at.git("write-tree").stdout, tree); at.expect(at.run("git", "commit", "-qm", "again"), 1, "src/pay.py")
        anew("clean", "src/pay.py", pay(4)); said = push(1, past, "--force", what="HEAD:main"); self.assertNotIn("old.py", said); push(1, "src/pay.py", to="second"); push(1, past, what="HEAD:draft"); back(repo, said); repo.git("reset", "-q", "--hard")
        repo.git("switch", "-q", "same"); skip("free.py", "value = 1\n"); push(0, what="HEAD:main"); repo.git("switch", "-qc", "draft", "HEAD^"); repo.git("commit", "-q", "--amend", "-m", "its own history"); skip("src/new.py", pay(5)); said = push(1, past, what="HEAD:draft")
        self.assertRegex(said, r"git reset --soft \w+\^"); repo.git(*re.search(r"git (reset --soft \w+\^)", said)[1].split()); self.assertEqual(repo.git("diff", "--cached", "--name-only").stdout, "src/new.py\n")      # main went ahead: nobody's work there is taken back
        one = Repo(self, kind=None); one.df("init", script=one.script, code=0); save, skip, push = self.sender(one, "origin"); skip("src/pay.py", pay(4), "--amend"); push(1, past)      # the payment was added to the only commit
        (one.shared / "start").write_text("1" * 40); back(one, push(1, past))      # git has cleaned up the commit we started from

    def test_push_is_judged_by_what_goes_out(self):
        """A draft on the server does not stand for its main branch, and the folder does not stand for the commit."""
        pay, past = self.PAY.format, self.PAST; repo = self.light(); save, skip, push = self.sender(repo, "origin"); main = repo.git("branch", "--show-current").stdout.strip(); skip("src/pay.py", pay(1)); push(0, None, "--no-verify", what="HEAD:draft"); push(1, past, what="HEAD:main")
        (repo.shared / "start").unlink(); push(1, past, what="HEAD:main")      # the kit was installed by an earlier version
        push(0, None, "--no-verify", what="HEAD:main"); skip("src/pay.py", pay(2)); push(0, None, "--no-verify", to=repo.tmp / "origin", what="HEAD:main"); skip("src/pay.py", pay(1)); push(1, past, what="HEAD:main")      # our copy of origin/main is behind the server
        push(0, None, "--no-verify", what="HEAD:main"); repo.git("switch", "-qc", "side"); skip("bin/task", "#!/bin/sh\npayment=42\n"); repo.git("switch", "-q", main); push(1, "bin/task", what="side:main")
        skip("bin/task", "payment of a guest\n"); push(0, what="HEAD:main"); repo.write("bin/task", "#!/bin/sh\npayment=42\n"); push(0, what="HEAD:main"); repo.git("checkout", "-q", "--", "bin/task")
        repo.git("switch", "-qc", "draft"); skip("src/pay.py", pay(3)); push(0, None, "--no-verify", "--force"); repo.git("switch", "-q", main); skip("note.txt", "text\n"); push(0, what="HEAD:main"); repo.git("switch", "-q", "draft"); repo.git("rebase", "-q", main); [push(0, None, "--force", to=x, what="HEAD:draft") for x in ("origin", repo.tmp / "origin")]      # the draft moved, the payment in it is the same
        repo.git("switch", "-q", main); skip("src/main.py", pay(4)); push(0, None, "--no-verify", what="HEAD:main"); repo.git("switch", "-q", "draft"); repo.git("rebase", "-q", main); push(0, None, "--force", to=repo.tmp / "origin", what="HEAD:draft")      # the server is named by its address, the payment came from its main branch

    def test_push_hook_of_the_project_still_gets_its_input(self):
        """The project had a pre-push of its own (git-lfs is one): it reads from stdin what is being sent, and can refuse."""
        repo = Repo(self, kind=None); hook = repo.root / ".git/hooks/pre-push"; hook.parent.mkdir(exist_ok=True); hook.write_text('#!/bin/sh\ncat > "$1.txt"; exit 3\n'); hook.chmod(0o755)
        repo.df("init", script=repo.script, code=0); repo.git("init", "-q", "--bare", repo.tmp / "server.git"); repo.git("remote", "add", "origin", repo.tmp / "server.git")
        self.assertEqual(repo.run("git", "push", "-q", "origin", "HEAD:main").returncode, 1); self.assertEqual((repo.root / "origin.txt").read_text().split(), ["HEAD", repo.base, "refs/heads/main", "0" * 40])

    def test_web_address_is_not_a_path(self):
        """On Windows //host/path is a network folder: a look at it makes the computer call the host from a web address. A real one is seen as before."""
        repo = Repo(self, kind=None); ask = "import json, os, runpy, sys; d = runpy.run_path(sys.argv[1]); seen = []; os.path.exists = lambda x: seen.append(x); [d['places'](c, d['shell'](c), '/work') for c in sys.argv[2:]]; print(json.dumps(seen))"
        look = lambda *c: json.loads(repo.expect(repo.run(PYTHON, "-c", ask, repo.script, *c), 0).stdout)
        net = lambda *c: [x for x in look(*c) if x.startswith("//")]
        self.assertEqual(net("curl https://api.example.invalid/graphql/v1", "curl -X POST 'HTTP://h.invalid/a?b=1&c=//d.invalid/e'", "git clone ssh://git@h.invalid/x.git", "wget --url=https://h.invalid/a//b", 'curl "https:"//h.invalid/a', 'curl "https://h.invalid/a;b=//c.invalid/d"', 'curl "https://h.invalid/a(b)//c.invalid/d"', 'curl "https"://h.invalid/a', "curl \"https://h.invalid/o'b?c=//c.invalid/d\"", "curl 'https://h.invalid/a;/b?c=//c.invalid/d'", "python3 - <<'E'\nget('https://h.invalid/a')\nget(\"https://h.invalid/o'b?c=//c.invalid/d\")\nE", 'curl -d @- "https"://h.invalid/a <<E\nx\nE', "git clone git+ssh://h.invalid/a", 'echo "see https://h.invalid/a"'), [])
        self.assertEqual(net("cat //server/share/a.py", "cp a.py --to=//server/share", "curl https://h.invalid/a -o //server/share/b", "cat file://server/share/c", "robocopy a b /LOG://server/share/d", "X=/usr/bin://server/share/e f", "curl https://h.invalid/a&&//server/share/g", "python3 - <<'E'\nopen('//server/share/h')\ncopy('https://h.invalid/a','//server/share/i')\nE"),
                         ["//server/share/a.py"] * 2 + ["//server/share", "//server/share/b", "//server/share/b", *(f"//server/share/{x}" for x in "cdeghi")])
        self.assertFalse([x for x in look("curl https://h.invalid/a", "sed 's#https://h.invalid/a#b#' c") if "h.invalid" in x])
        for command in ("curl https://h.invalid/a -o /srv/b", "curl https://h.invalid/a;/srv/b", "curl https://h.invalid/a&&/srv/b", "curl https://h.invalid/a>/srv/b", "echo $(curl https://h.invalid/a) /srv/b"):
            self.assertIn("/srv/b", look(command), command)

    def test_english_review_is_accepted(self):
        """A review in English, in Russian or in both: “fixed” closes a finding, “not fixed” and any other word do not."""
        repo = self.light(); repo.pre(code=0); repo.write("result.py", "def payment(n):\n    return n * 100\n"); repo.post(code=0); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "pay"), 1)
        accept = lambda n, msg: (repo.pre("Bash", who="b", command=".df/df check 10", code=0), repo.df("check", "10", who="b", code=n, message=msg), repo.post("Bash", who="b", command=".df/df check 10"))
        for said in ("not fixed yet", "fixed? not really, still crashes", "fixed, but it still doesn't work", "fixed, though it can’t handle zero", "will do later"):
            repo.write(".df/10-review.md", REVIEW.format(said)); accept(1, "above 5 the only decision is")
        both = REVIEW.format("fixed, test added"); again = "| № | Балл | Находка | Решение |\n|---|---|---|---|\n| 1 | 9 | списывает дважды | вернуть |\n\n"
        for t in (both.replace("## Done when", "## Находки\n" + again + "## Done when"), re.sub(r"(?s)(## Findings\n).*?(?=## Done)", lambda m: m[1] + "none\n\n## Находки\n" + again, both)):
            repo.write(".df/10-review.md", t); accept(1, "above 5 the only decision is")
        for t in (both.replace("## Done when", "| 9 | charges twice | open |\n\n## Done when"), REVIEW[:REVIEW.index("| #")] + "None of the refunds work, money is charged twice. Score 9, open.\n" + REVIEW[REVIEW.index("## Done"):],
                  REVIEW[:REVIEW.index("| #")] + "Нет, кроме одной: балл 9, списывает дважды\n" + REVIEW[REVIEW.index("## Done"):], *(REVIEW[:REVIEW.index("| #")] + x + "\n" + REVIEW[REVIEW.index("## Done"):] for x in ("none\nScore 9: charges twice", "None.\n- 9: a refund charges the customer twice, open", "None: but a refund charges twice", "нет.\n- 9: списывает дважды")), both.replace("## Done when", "| 2 | 9 | a|b charges twice | open |\n\n## Done when")):
            repo.write(".df/10-review.md", t); accept(1, "holds one table")            # the section is there in two languages at once: a mistake in the second one is not lost
        repo.write(".df/10-review.md", REVIEW.format("fixed, test added")); accept(0, "passed"); repo.git("add", "-A"); repo.git("commit", "-qm", "pay")
        for n, good in enumerate((again.replace("вернуть", "исправлено, тест добавлен"), "нет"), 1):
            repo.pre(code=0); repo.write("result.py", f"def payment(n):\n    return n * 100 + {n} - {n}\n"); repo.post(code=0); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "pay"), 1)
            for bad in ("не исправлено", "исправлено, но не до конца"):
                repo.write(".df/10-review.md", RU_REVIEW.format(again.replace("вернуть", bad))); accept(1, "above 5 the only decision is")
            repo.write(".df/10-review.md", RU_REVIEW.format(good)); accept(0, "passed"); repo.git("add", "-A"); repo.git("commit", "-qm", "pay")

    def test_commit_is_judged_by_index(self):
        """The git hook looks at what is being saved: not at the working file and not at the function next to it."""
        repo = self.light(); save = lambda n, msg=None: repo.expect(repo.run("git", "commit", "-qm", "part"), n, msg)
        repo.write("result.py", "def payment(n):\n    return n\n"); repo.git("add", "-A"); repo.write("result.py", "value = 2\n"); save(1, "there was no review: result.py")
        repo.write("result.py", "def payment(n):\n    return n\n\n\ndef show():\n    return 'yes'\n"); repo.git("add", "-A"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "before")
        repo.write("result.py", "def payment(n):\n    return n\n\n\ndef show():\n    return 'no'\n"); repo.git("add", "-A"); save(0)
        repo.write(".df/critical.txt", "tests/*.py\n"); repo.write("tests/test_calc.py", "def test_a():\n    assert 1\n"); repo.git("add", "-A"); save(1, "tests/test_calc.py")

    def test_full_path_needs_acceptance_too(self):
        repo = Repo(self, kind="new"); code = "import runpy, sys; d = runpy.run_path(sys.argv[1], run_name='df'); pr = d['here'](); g = pr.gates(); g['gates'] = {str(n): {'status': 'passed', 'mode': 'F', 'files': {}, 'traits': ['money'], 'at': d['now'](), 't': 0} for n in range(1, 9)}; pr.save_gates(g)"
        repo.expect(repo.run(PYTHON, "-c", code, repo.script), 0); repo.pre(code=0); repo.write("result.py", "def payment(n):\n    return n\n"); repo.post(code=0)
        repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "step"), 1, "there was no review: result.py")

    def test_old_critical_code_can_be_accepted(self):
        """The payment was written before the kit and not saved: the reviewer sees it, an empty review does not count."""
        repo = Repo(self, kind=None); repo.write("result.py", "def payment(n):\n    return n * 100\n"); repo.df("init", script=repo.script, code=0); repo.git("add", "-A")
        repo.expect(repo.run("git", "commit", "-qm", "all"), 1, "there was no review"); repo.write(".df/10-review.md", self.REVIEW)
        check = lambda n, msg: (repo.pre("Bash", who="b", command=".df/df check 10", code=0), repo.df("check", "10", who="b", code=n, message=msg), repo.post("Bash", who="b", command=".df/df check 10"))
        check(0, "passed"); repo.git("add", "-A"); repo.git("commit", "-qm", "all"); repo.write(".df/10-review.md", self.REVIEW); check(1, "nothing to accept")
        for body, said in (("value = 1\n", ""), ("value = 2\n", "result.py\n")):       # the payment was deleted; the human named the file
            repo.write(".df/critical.txt", said); repo.write("result.py", body); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "more"), 1, "there was no review")
            repo.df("init", code=0); repo.write(".df/10-review.md", self.REVIEW.replace("result.payment(2) == 200", "result")); check(0, "passed"); repo.git("add", "-A"); repo.git("commit", "-qm", "more")

    def test_test_helper_is_not_a_fake(self):
        repo = self.light(); repo.write("result.py", "class Schedule:\n    def find(self):\n        return 1\n")
        repo.write("tests/test_result.py", "from result import Schedule\n\n\ndef find():\n    return Schedule().find()\n\n\ndef test_a():\n    assert find() == 1\n")
        repo.df("flags", code=0, message="No red flags.")
        repo.write("tests/test_result.py", "from result import Schedule\n\n\ndef find():\n    real = Schedule().find\n    return real()\n\n\ndef test_a():\n    assert find() == 1\n"); repo.df("flags", code=0, message="No red flags.")
        repo.write("result.py", "def find():\n    return 2\n"); repo.write("tests/test_result.py", "from result import find\n\n\ndef find():\n    return 'abc'.find('b')\n\n\ndef test_a():\n    assert find() == 1\n"); repo.df("flags", code=0, message="code under test was replaced")
        repo.write("tests/test_result.py", "import result\n\n\ndef find():\n    \"\"\"A stand-in for result.find in the test.\"\"\"\n    return 1\n\n\ndef test_a():\n    assert find() == 1\n"); repo.df("flags", code=0, message="code under test was replaced")

    def test_human_names_critical_files(self):
        repo = self.light(); repo.write("shop.py", "price = 1\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "price"), 1, "critical.txt")
        repo.pre(target=str(repo.root / ".df/critical.txt"), code=2); repo.write(".df/critical.txt", "!shop.py\ntotal.py\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "price")
        repo.write("total.py", "x = 1\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "total"), 1, "total.py")
        for i, line in enumerate(("title = 'Контроль качества'", "author = 'редактор'", "title = 'Quality control'", "author = 'editor'", "battery_charge = 75")):
            repo.git("reset", "-q", "--hard"); repo.write(f"free{i}.py", line + "\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "ordinary")

    def test_neighbour_project_is_seen(self):
        """The session is open in one project but writes with a script into a clone next to it whose gates are closed."""
        here, there = self.light(), Repo(self); there.git("add", "-A"); there.git("commit", "-qm", "gates")
        clone = here.root.parent / (here.root.name + "-клон"); self.addCleanup(shutil.rmtree, clone, True)
        repo_git = lambda *a: subprocess.run(["git", "-C", str(clone), *a], capture_output=True, encoding="utf-8")
        subprocess.run(["git", "clone", "-q", str(there.root), str(clone)], check=True)
        for n, cmd in enumerate((f"cd ..; cd {clone.name}; python3 fix.py", f"python3 - <<'E'\nopen('{clone.as_posix()}/result.py','w')\nE", f"git -C {clone.as_posix()} status; python3 /tmp/x.py")):
            here.pre("Bash", command=cmd, code=0); (clone / "result.py").write_text(f"value = {n + 5}\n")
            here.post("Bash", command=cmd, code=2, message="Code changed while the gates were closed: result.py"); (clone / "result.py").write_text("value = 0\n"); here.pre("Bash", command=cmd, code=0); here.post("Bash", command=cmd)
        (clone / "result.py").write_text("value = 9\n"); self.assertIn("by whom is unknown", here.pre("Bash", command=f"cd {clone.as_posix()}; ls", code=0).stdout)
        repo_git("add", "-A"); self.assertIn("while the gates were closed", repo_git("commit", "-m", "bypass").stderr)

    def test_work_begins_and_ends(self):
        repo = Repo(self); repo.pre(code=2, message="Writing code is closed"); repo.df("init", code=0); repo.pre(code=0)
        self.assertTrue(list((repo.root / ".df/archive").glob("*/gates.json"))); repo.df("init", "light", "Trick", code=1); repo.df("init", "data", "Migration", code=0); repo.pre(code=2)
        (repo.root / ".df/gates.json").unlink(); repo.pre(code=2, message="Writing code is closed")

    def test_work_of_old_type_goes_on(self):
        repo = Repo(self); code = "import runpy, sys, pathlib; d = runpy.run_path(sys.argv[1], run_name='df'); pr = d['here'](); g = pr.gates(); g['work']['type'] = 'bug'; g['seal'] = d['seal'](g); d['save'](pr.df / 'gates.json', g); d['save'](pr.shadow, g)"
        repo.expect(repo.run(PYTHON, "-c", code, repo.script), 0); repo.df("status", code=0, message="feature: “Result line”"); repo.pre(code=2)

    def test_release_takes_all_since_last_one(self):
        repo = self.light(); born = repo.git("rev-parse", "HEAD").stdout.strip(); base = lambda: json.loads((repo.root / ".df/gates.json").read_text())["work"]["base"]
        repo.write("result.py", "value = 1\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "edit"); repo.df("init", "feature", "No release", code=0); self.assertFalse(born.startswith(base()))
        repo.write("DEPLOY.md", "---\nkind: local\n---\n"); repo.df("init", "feature", "Release", code=0); self.assertTrue(born.startswith(base()))
        (repo.root / "DEPLOY.md").unlink(); repo.df("init", "feature", "Described later", code=0); self.assertFalse(born.startswith(base())); repo.write("DEPLOY.md", "---\nkind: local\n---\n"); repo.df("check", "9"); self.assertTrue(born.startswith(base()))
        (repo.shared / "release.json").write_text(json.dumps({"version": repo.base[:10], "t": 0, "at": "", "watched": 1}))
        repo.df("init", "feature", "Second", code=0); self.assertTrue(repo.base.startswith(base()))


if __name__ == "__main__":
    unittest.main()
