"""Дорога до кода: новая работа проходит восемь ворот, мелкая один файл."""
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

ANSWERS = ("Счёт нужен для одной комнаты", "Имена хранить не надо", "Выкладывать никуда не будем")
FULL = "# Счётчик гостей\n" + "".join(f"\n### Вопрос {n}\nРекомендация: оставить самое простое, развилок меньше.\nОтвет человека: «{q}» (слово {{{n}}})\n" for n, q in enumerate(ANSWERS)) + "\n## Открыто\nнет\n"
AGENTS = "# Счётчик гостей\nПрограмма считает гостей в комнате и печатает число одной строкой.\n\n| Делаешь | Читай |\n|---|---|\n| правишь счёт | [слова](GLOSSARY.md) |\n| меняешь правило | [правила](INVARIANTS.md) |\n\nКоманда проверки: `python3 -m unittest`. Данные на диск не пишем, внешних служб нет.\n"
WORDS = "| Слово | Смысл |\n|---|---|\n| гость | человек, который вошёл в комнату |\n| комната | место со своим пределом мест |\n| предел | сколько гостей помещается сразу |\n"
RULES = "| № | Правило | Признак | Проверка |\n|---|---|---|---|\n| П1 | Гостей в комнате не бывает больше предела | нет | `Tiny!Limit` |\n"
DEPLOY = "---\nchecked_at: {day}\nkind: none\n---\n# Где живёт\nПрограмма запускается на компьютере владельца одной командой, сервера, домена и расходов у неё нет совсем. Поэтому откатывать и наблюдать здесь нечего.\n## Почему не выкладываем\nОтвет человека: «Выкладывать никуда не будем» (слово {word})\n"
SPEC = """# Счётчик гостей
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
TASKS = "| № | Задача | Готово | После | Проверка |\n|---|---|---|---|---|\n| 1 | счёт входа и выхода | 1, 3 | нет | `python3 check.py enter` |\n| 2 | предел комнаты | 2 | 1 | `python3 check.py limit` |\n"
RADIUS = "| Место | Чем задето | Проверка |\n|---|---|---|\n| result.py | печатает число через новый счёт | `python3 result.py` |\n| rooms.py, новый | сам счёт | `python3 check.py enter` |\n"


EN_ANSWERS = ("One room is enough", "No names, just the number", "We will not release it anywhere")
EN_FULL = "# Guest counter\n" + "".join(f"\n### Question {n}\nRecommendation: option {n}, the simplest one.\nHuman's answer: \"{q}\" (word {{{n}}})\n" for n, q in enumerate(EN_ANSWERS)) + "\n## Open\nnone\n"
EN_ADR = "# Starting value\nThe counter starts from zero after every restart, nothing is stored on disk.\n## Rejected\n- A database: one number for one room does not need it.\n## Consequences\n- After a restart the owner enters the number again by hand.\n"
EN_RULES = "| # | Rule | Trait | Check |\n|---|---|---|---|\n| R1 | A room never holds more guests than its limit | states, pii | `Tiny!Limit` |\n"
EN_SPEC = """# Guest counter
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
EN_TASKS = "| # | Task | Done | After | Check |\n|---|---|---|---|---|\n| 1 | count entries and exits | 1, 3 | none | `python3 check.py enter` |\n| 2 | room limit | 2 | 1 | `python3 check.py limit` |\n"
EN_RADIUS = "| Place | How it is touched | Check |\n|---|---|---|\n| result.py | prints the number from the new counter | `python3 result.py` |\n| rooms.py, new | the counter itself | `python3 check.py enter` |\n"
EN_REVIEW = "# Review\nI ran the program with zero, minus and twice in a row, all answers match the promise.\n## Findings\n| # | Score | Finding | Decision |\n|---|---|---|---|\n| 1 | 7 | a refund of zero crashed | {} |\n\n## Done when\n1. The refund is right: `python3 -c \"import result; assert result.payment(2) == 200\"`\n"


def png(width):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, 800) + b"\x08\x02\x00\x00\x00"


def project(test, title="Счётчик гостей", papers=False):
    """Новый проект, у которого пройдены ворота 1–4, а с papers и 6–8."""
    tla_environment(test); repo = Repo(test, kind="new", title=title); repo.said = []
    for q in ANSWERS:
        repo.words(q); repo.said.append(json.loads((repo.shared / "human.jsonl").read_text().splitlines()[-1])["n"])
    repo.alive()
    body = {".df/01-grill.md": FULL.format(*repo.said), "AGENTS.md": AGENTS, "GLOSSARY.md": WORDS, "INVARIANTS.md": RULES, "docs/adr/0001-count.md": ADR,
            "DEPLOY.md": DEPLOY.format(day=datetime.date.today(), word=repo.said[2]),
            "specs/tla/Tiny.tla": MODEL.replace("x = 10 THEN 0", "x = 10 /\\ ~Broken THEN 0"), "specs/tla/Tiny.cfg": CFG, "specs/tla/Tiny-broken.cfg": CFG.replace("FALSE", "TRUE"),
            "specs/tla/Tiny.checks.json": json.dumps({"target": "Tiny", "cases": ["Tiny.cfg", "Tiny-broken.cfg=12:Limit"]})}
    body.update({".df/06-spec.md": SPEC, ".df/07-tasks.md": TASKS, ".df/08-radius.md": RADIUS} if papers else {})
    for f, t in body.items():
        repo.write(f, t)
    if papers:
        repo.df("check", code=0, message="Код открыт"); repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
    return repo


class PathTest(unittest.TestCase):
    def test_english_papers_open_the_code(self):
        """Человек и документы английские: весь путь до кода проходит так же, как русский."""
        repo = project(self, title="Guest counter"); said = []
        for q in EN_ANSWERS:
            repo.words(q); said.append(json.loads((repo.shared / "human.jsonl").read_text().splitlines()[-1])["n"])
        repo.alive()
        deploy = (repo.root / "DEPLOY.md").read_text().split("---")[1]
        for f, t in {".df/01-grill.md": EN_FULL.format(*said), "docs/adr/0001-count.md": EN_ADR, "INVARIANTS.md": EN_RULES, ".df/06-spec.md": EN_SPEC, ".df/07-tasks.md": EN_TASKS, ".df/08-radius.md": EN_RADIUS,
                     "DEPLOY.md": f'---{deploy}---\n# Where it lives\nThe program runs on the owner\'s computer with one command. There is no server, no domain and no bill, so there is nothing to roll back or watch.\n## Why no release\nHuman\'s answer: "{EN_ANSWERS[2]}" (word {said[2]})\n'}.items():
            repo.write(f, t)
        repo.write(".df/01-grill.md", EN_FULL.format(*said).replace("just the number", "only a number")); repo.df("check", code=1, message="такой фразы нет")
        repo.write(".df/01-grill.md", EN_FULL.format(*said).replace("## Open\nnone", "## Open\nwho pays?")); repo.df("check", code=1, message="Открыто")
        repo.write(".df/01-grill.md", EN_FULL.format(*said).replace("## Open\nnone", "").replace("### Question 0", "### Open to everyone or invite only?")); repo.df("check", code=1, message="Открыто")
        repo.write(".df/01-grill.md", EN_FULL.format(*said)); repo.write(".df/08-radius.md", EN_RADIUS.replace("rooms.py, new", "src/new/rooms.py")); repo.df("check", code=1, message="нет в проекте")
        repo.write(".df/08-radius.md", EN_RADIUS); repo.df("check", code=0, message="Код открыт")

    def test_english_words_of_human(self):
        d = runpy.run_path(os.environ.get("DF_TEST_BIN") or str(SOURCE)); yes = d["ship_yes"]
        for t in ("ship it", "Yes, ship it", "ok, release it now", "go ahead and deploy", "you can publish it", "Looks good. Ship it!", "Release the new version", "deploy to production", "выкладывай", "да, выкладывай"):
            self.assertTrue(yes(t), t)
        for t in ("don't ship it", "do not release it", "ship it tomorrow", "ship it when the tests pass", "is it ready to ship?", "should we deploy?", "not yet", "не выкладывай", "выкладывай завтра", "he said: ship it", "I am not sure yet. Ship it", "I want three buttons: save, preview, publish", "I can’t ship it", "never ship it", "You cannot deploy it", "dont ship it"):
            self.assertFalse(yes(t), t)
        for t, want in (("удали набор df", 1), ("Удали набор df, пожалуйста", 1), ("remove fabrika from the project", 1), ("Uninstall df", 1), ("remove the empty rows from df", 0), ("удали строки из df", 0), ("убери фабрику из заголовка", 0), ("should I remove df?", 0), ("Remove Fabrika. Stop, keep it installed.", 0), ("Удали набор df. Хотя оставь", 0), ("Yes, please remove df", 1)):
            self.assertEqual(bool(d["GONE"].fullmatch(t)), bool(want), t)
        self.assertEqual(d["ANSWER"]('Human’s answer: "a "quoted" word" (word 5)'), [('a "quoted" word', "5")])
        self.assertEqual(d["ANSWER"]('Ответ человека: «а»\nОтвет человека: «б "в"» (слово 3)\nHuman\'s answer: “no” (word 4)'), [('б "в"', "3"), ("no", "4")])

    def test_english_refusal_is_never_a_yes(self):
        """«Do not…» и «isn't» не разрешают ничего: ни пропуск ворот, ни признание правок, ни снос набора."""
        for t in ("do not skip gate 1", "don’t skip gate 1", "never skip gate 1", "I can't skip gate 1", "не хочу пропускать ворота 1", "ворота 1 пропускать нельзя", "пропустить ворота 1, если тесты зелёные", "Skip gate 1. No, cancel that.", "пропустить ворота 1. Хотя нет", "skip gate 10"):
            repo = Repo(self); repo.df("init", "new", "Counter", code=0); repo.words(t); repo.alive(); repo.df("skip", "1", t, code=1, message="нет разрешения")
        repo.words("skip gate 1"); repo.alive(); repo.df("skip", "1", "skip gate 1", code=0)
        for t in ("these aren't my changes", "my changes, but not that file", "верни мои правки назад", "is this not a secret?", "this isn’t my edits"):
            repo.words(t); repo.alive(); repo.df("accept", t, code=1, message="нет разрешения")
        repo.words("it is not a secret"); repo.alive(); repo.df("accept", "it is not a secret", code=0)
        for t in ("Do not remove df from the project", "Remove Fabrika. Stop, keep it installed.", "не убери набор df", "don’t uninstall df"):
            repo.words(t); repo.alive(); repo.df("uninstall", t, code=1); self.assertTrue((repo.root / ".df/df").exists())

    def test_new_project_needs_spec_tasks_and_radius(self):
        repo = project(self)
        repo.df("check", code=1, message="Ворота 6, спецификация, закрыты")
        repo.write(".df/06-spec.md", SPEC.replace("3. Выход", "Выход").replace(": `python3 check.py limit`", "").replace(": `python3 check.py empty`", ""))
        out = repo.df("check", code=1).stderr
        self.assertIn("пунктов 2, нужно от трёх", out); self.assertIn("в пункте 2 нет команды", out)
        repo.write(".df/06-spec.md", SPEC)
        repo.write(".df/07-tasks.md", TASKS.replace("1, 3", "1").replace("| 2 | 1 |", "| 2 | 5 |"))
        out = repo.df("check", code=1).stderr
        self.assertIn("пункт 3 из «Готово, когда» не закрывает", out); self.assertIn("стоит после 5", out)
        repo.write(".df/07-tasks.md", TASKS); repo.write(".df/08-radius.md", RADIUS.replace("result.py | печ", "missing.py | печ"))
        repo.df("check", code=1, message="«missing.py» нет в проекте"); repo.pre(code=2, message="Запись кода закрыта")
        repo.write(".df/08-radius.md", RADIUS)
        repo.df("check", code=0, message="Код открыт"); repo.hook("UserPromptSubmit", prompt="Дальше.", code=0); repo.pre(code=0)
        repo.write(".df/06-spec.md", SPEC + "\nДобавили условие.\n"); repo.pre(code=2, message="ворота 6")

    def test_words_of_spec_are_read_as_human_means_them(self):
        repo = project(self, papers=True)
        repo.write(".df/06-spec.md", SPEC.replace("историю посещений", "пароли, оплату, доступ с других устройств").replace("печатает 1: `", "команда `enter` печатает 1: `"))
        out = repo.df("check", code=0, message="Код открыт").stdout
        self.assertNotIn("права доступа", repo.df("status", code=0).stdout + out)                 # чего не делаем, то не признак
        read = runpy.run_path(str(SOURCE))["promises"]
        self.assertEqual([c for _, _, c in read(None, repo.root.joinpath(".df/06-spec.md").read_text())][0], "python3 check.py enter")   # имя в кавычках не команда

    def test_only_a_plain_yes_is_consent(self):
        """Согласие на макет узнаём по всей реплике: лишнее слово, и спрашиваем снова."""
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
            (self.assertIn if ok else self.assertNotIn)("Ворота 6", out); (self.assertNotIn if ok else self.assertIn)("это не согласие", out)

    def test_screen_needs_shots_and_consent(self):
        repo = project(self, "Страница со счётчиком гостей")
        repo.df("check", code=1, message="Ворота 5, макет, закрыты")
        repo.write("BRIEF.md", "# Экран счётчика\nВладелец кафе открывает страницу с телефона и за четыре секунды видит, сколько мест осталось. Одно крупное число и две кнопки.\n## Согласие\nОтвет человека: «Имена хранить не надо» (слово %d)\n" % repo.said[1])
        repo.df("check", code=1, message="нет снимка шириной 1440")
        (repo.root / ".df/shots").mkdir(); (repo.root / ".df/shots/before-390.png").write_bytes(png(780)); (repo.root / ".df/shots/before-1440.png").write_bytes(png(1200))
        out = repo.df("check", code=1).stderr
        self.assertNotIn("шириной 390", out); self.assertIn("шириной 1440", out)
        (repo.root / ".df/shots/before-1440.png").write_bytes(png(1440))
        repo.df("check", code=1, message="раньше, чем появился макет"); repo.words("Макет подходит"); repo.alive(); n = json.loads((repo.shared / "human.jsonl").read_text().splitlines()[-1])["n"]
        repo.write("BRIEF.md", (repo.root / "BRIEF.md").read_text().replace(f"«Имена хранить не надо» (слово {repo.said[1]})", f"«Макет подходит» (слово {n})"))
        repo.df("check", code=1, message="Ворота 6")

    def test_small_bug_is_one_check(self):
        repo = Repo(self, kind="feature"); repo.df("run", "test", "--", "false", code=0); repo.write(".df/01-grill.md", BUG)
        self.assertEqual(repo.df("check", code=0, message="Код открыт").stdout.count("пройдены"), 1)

    def test_markup_in_code_asks_for_mock(self):
        repo = project(self, papers=True)
        repo.pre(code=0); repo.write("result.py", "print('<div class=count>1</div>')\n"); repo.post(code=0)
        self.assertRegex(repo.df("status", code=0).stdout, r"макет +закрыты")

    def test_refusal_offers_short_way_first(self):
        out = Repo(self).pre(code=2).stderr
        self.assertLess(out.index("Короткий путь"), out.index("пропустить")); self.assertNotIn("«пропустить ворота", out)

    def light(self):
        repo = Repo(self, kind=None); repo.df("init", script=repo.script, code=0, message="Обычную правку делайте сразу")
        repo.git("add", "-A"); repo.git("commit", "-qm", "набор"); return repo

    def test_ordinary_edit_is_free(self):
        """Обычная правка: ни вопросов, ни документов; о размере и ключе говорим один раз."""
        repo = self.light()
        self.assertNotIn("гриллинг", repo.hook("SessionStart", code=0).stdout)
        repo.pre(code=0); repo.write("result.py", "value = 1\n"); self.assertEqual(repo.post(code=0).stdout, "")
        repo.git("add", "-A"); repo.git("commit", "-qm", "правка"); repo.df("ci", "--base", repo.base, code=0, message="Обычная правка")
        repo.pre(code=0); repo.write("result.py", "value = 1\n" * 210); self.assertIn("больше 200 строк", repo.post(code=0).stdout)
        repo.pre(code=0); self.assertEqual(repo.post(code=0).stdout, "")
        self.assertFalse((repo.root / ".df/gates.json").exists()); repo.df("next", code=0, message="код открыт")
        repo.write("result.py", "k = '" + "AKIA" + "IOSFODNN7EXAMPLF'\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "ключ"), 1, "Похоже на ключ")
        repo.words("это не секрет"); repo.df("accept", "это не секрет", code=0); repo.git("commit", "-qm", "не ключ")

    REVIEW = "Проверил: пробовал ноль, минус и повтор, всё отвечает как обещано в README проекта\n## Находки\nнет\n\n## Готово, когда\n1. Возврат считает верно: `python3 -c \"import result; assert result.payment(2) == 200\"`\n"

    def test_critical_code_needs_acceptance(self):
        """Деньги, доступ, чужие данные: писать можно, сохранить нельзя, пока это содержимое не принял не автор."""
        repo = self.light(); save = lambda n: repo.expect(repo.run("git", "commit", "-qam", "деньги"), n)
        repo.write("result.py", "def payment(n):\n    k = 100\n    return n * k\n"); repo.git("add", "-A"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "было до набора"); base = repo.git("rev-parse", "HEAD").stdout.strip()
        repo.pre(code=0); repo.write("result.py", "def payment(n):\n    k = 1000\n    return n * k\n"); self.assertIn("запусти одного субагента", repo.post(code=0).stdout)
        repo.pre(code=0); save(1)                                        # слово стоит рядом, а не в изменённой строке
        accept = lambda who, n, msg="": (repo.pre("Bash", who=who, command=".df/df check 10", code=0), repo.df("check", "10", who=who, code=n, message=msg), repo.post("Bash", who=who, command=".df/df check 10"))
        repo.df("init", "feature", "Выпуск", code=0); save(1); repo.df("init", code=0); save(1)
        repo.write(".df/10-review.md", self.REVIEW); accept("a", 1, "ты автор этого кода")          # init не стирает автора
        repo.write("result.py", "def payment(n):\n    k = 100\n    return int(n * k)\n"); repo.write(".df/10-review.md", self.REVIEW)
        accept("a", 1, "ты автор этого кода"); accept("b", 0, "пройдены"); self.assertFalse((repo.root / ".df/10-review.md").exists())
        repo.write("result.py", "def payment(n):\n    k = 100\n    return int(n * k) + 1\n"); save(1)
        repo.write(".df/10-review.md", self.REVIEW); accept("b", 1, "не выполнен")                # команды приёмщика скрипт запускает сам
        repo.write("result.py", "def payment(n):\n    k = 100\n    return int(n * k)\n"); repo.git("add", "-A"); save(0); repo.df("ci", "--base", base, code=0, message="CI зелёный")
        repo.write("result.py", "def payment(n):\n    k = 7\n    return n * k\n"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qam", "мимо"); repo.df("ci", "--base", base, code=1, message="приёмку не проходил")

    def test_english_review_is_accepted(self):
        """Приёмка на английском: «fixed» закрывает находку, «not fixed» и чужое слово нет."""
        repo = self.light(); repo.pre(code=0); repo.write("result.py", "def payment(n):\n    return n * 100\n"); repo.post(code=0); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "pay"), 1)
        accept = lambda n, msg: (repo.pre("Bash", who="b", command=".df/df check 10", code=0), repo.df("check", "10", who="b", code=n, message=msg), repo.post("Bash", who="b", command=".df/df check 10"))
        for said in ("not fixed yet", "fixed? not really, still crashes", "fixed, but it still doesn't work", "fixed, though it can’t handle zero", "will do later"):
            repo.write(".df/10-review.md", EN_REVIEW.format(said)); accept(1, "выше 5 только")
        both = EN_REVIEW.format("fixed, test added"); again = "| № | Балл | Находка | Решение |\n|---|---|---|---|\n| 1 | 9 | списывает дважды | вернуть |\n\n"
        for t in (both.replace("## Done when", "## Находки\n" + again + "## Done when"), re.sub(r"(?s)(## Findings\n).*?(?=## Done)", lambda m: m[1] + "none\n\n## Находки\n" + again, both)):
            repo.write(".df/10-review.md", t); accept(1, "выше 5 только")
        for t in (both.replace("## Done when", "| 9 | charges twice | open |\n\n## Done when"), EN_REVIEW[:EN_REVIEW.index("| #")] + "None of the refunds work, money is charged twice. Score 9, open.\n" + EN_REVIEW[EN_REVIEW.index("## Done"):],
                  EN_REVIEW[:EN_REVIEW.index("| #")] + "Нет, кроме одной: балл 9, списывает дважды\n" + EN_REVIEW[EN_REVIEW.index("## Done"):], *(EN_REVIEW[:EN_REVIEW.index("| #")] + x + "\n" + EN_REVIEW[EN_REVIEW.index("## Done"):] for x in ("none\nScore 9: charges twice", "None.\n- 9: a refund charges the customer twice, open", "None: but a refund charges twice", "нет.\n- 9: списывает дважды")), both.replace("## Done when", "| 2 | 9 | a|b charges twice | open |\n\n## Done when")):
            repo.write(".df/10-review.md", t); accept(1, "одна таблица")            # раздел на двух языках сразу: ошибку из второго не теряем
        repo.write(".df/10-review.md", EN_REVIEW.format("fixed, test added")); accept(0, "пройдены"); repo.git("add", "-A"); repo.git("commit", "-qm", "pay")

    def test_commit_is_judged_by_index(self):
        """Git-хук смотрит на то, что сохраняют: не на рабочий файл и не на соседнюю функцию."""
        repo = self.light(); save = lambda n, msg=None: repo.expect(repo.run("git", "commit", "-qm", "часть"), n, msg)
        repo.write("result.py", "def payment(n):\n    return n\n"); repo.git("add", "-A"); repo.write("result.py", "value = 2\n"); save(1, "приёмки не было: result.py")
        repo.write("result.py", "def payment(n):\n    return n\n\n\ndef show():\n    return 'да'\n"); repo.git("add", "-A"); repo.git("-c", "core.hooksPath=/dev/null", "commit", "-qm", "было")
        repo.write("result.py", "def payment(n):\n    return n\n\n\ndef show():\n    return 'нет'\n"); repo.git("add", "-A"); save(0)
        repo.write(".df/critical.txt", "tests/*.py\n"); repo.write("tests/test_calc.py", "def test_a():\n    assert 1\n"); repo.git("add", "-A"); save(1, "tests/test_calc.py")

    def test_full_path_needs_acceptance_too(self):
        repo = Repo(self, kind="new"); code = "import runpy, sys; d = runpy.run_path(sys.argv[1], run_name='df'); pr = d['here'](); g = pr.gates(); g['gates'] = {str(n): {'status': 'passed', 'mode': 'F', 'files': {}, 'traits': ['money'], 'at': d['now'](), 't': 0} for n in range(1, 9)}; pr.save_gates(g)"
        repo.expect(repo.run(PYTHON, "-c", code, repo.script), 0); repo.pre(code=0); repo.write("result.py", "def payment(n):\n    return n\n"); repo.post(code=0)
        repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "шаг"), 1, "приёмки не было: result.py")

    def test_old_critical_code_can_be_accepted(self):
        """Оплату написали до набора и не сохранили: приёмщик её видит, пустую приёмку не засчитываем."""
        repo = Repo(self, kind=None); repo.write("result.py", "def payment(n):\n    return n * 100\n"); repo.df("init", script=repo.script, code=0); repo.git("add", "-A")
        repo.expect(repo.run("git", "commit", "-qm", "всё"), 1, "приёмки не было"); repo.write(".df/10-review.md", self.REVIEW)
        check = lambda n, msg: (repo.pre("Bash", who="b", command=".df/df check 10", code=0), repo.df("check", "10", who="b", code=n, message=msg), repo.post("Bash", who="b", command=".df/df check 10"))
        check(0, "пройдены"); repo.git("add", "-A"); repo.git("commit", "-qm", "всё"); repo.write(".df/10-review.md", self.REVIEW); check(1, "принимать нечего")
        for body, said in (("value = 1\n", ""), ("value = 2\n", "result.py\n")):       # оплату удалили; файл назвал человек
            repo.write(".df/critical.txt", said); repo.write("result.py", body); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "ещё"), 1, "приёмки не было")
            repo.df("init", code=0); repo.write(".df/10-review.md", self.REVIEW.replace("result.payment(2) == 200", "result")); check(0, "пройдены"); repo.git("add", "-A"); repo.git("commit", "-qm", "ещё")

    def test_test_helper_is_not_a_fake(self):
        repo = self.light(); repo.write("result.py", "class Schedule:\n    def find(self):\n        return 1\n")
        repo.write("tests/test_result.py", "from result import Schedule\n\n\ndef find():\n    return Schedule().find()\n\n\ndef test_a():\n    assert find() == 1\n")
        repo.df("flags", code=0, message="Красных флагов нет")
        repo.write("tests/test_result.py", "from result import Schedule\n\n\ndef find():\n    real = Schedule().find\n    return real()\n\n\ndef test_a():\n    assert find() == 1\n"); repo.df("flags", code=0, message="Красных флагов нет")
        repo.write("result.py", "def find():\n    return 2\n"); repo.write("tests/test_result.py", "from result import find\n\n\ndef find():\n    return 'abc'.find('b')\n\n\ndef test_a():\n    assert find() == 1\n"); repo.df("flags", code=0, message="подменён проверяемый код")
        repo.write("tests/test_result.py", "import result\n\n\ndef find():\n    \"\"\"Замена result.find для теста.\"\"\"\n    return 1\n\n\ndef test_a():\n    assert find() == 1\n"); repo.df("flags", code=0, message="подменён проверяемый код")

    def test_human_names_critical_files(self):
        repo = self.light(); repo.write("shop.py", "price = 1\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "цена"), 1, "critical.txt")
        repo.pre(target=str(repo.root / ".df/critical.txt"), code=2); repo.write(".df/critical.txt", "!shop.py\ntotal.py\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "цена")
        repo.write("total.py", "x = 1\n"); repo.git("add", "-A"); repo.expect(repo.run("git", "commit", "-qm", "итог"), 1, "total.py")
        for i, line in enumerate(("title = 'Контроль качества'", "author = 'редактор'", "battery_charge = 75")):
            repo.git("reset", "-q", "--hard"); repo.write(f"free{i}.py", line + "\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "обычное")

    def test_neighbour_project_is_seen(self):
        """Сессия открыта в одном проекте, а пишет скриптом в соседний клон с закрытыми воротами."""
        here, there = self.light(), Repo(self); there.git("add", "-A"); there.git("commit", "-qm", "ворота")
        clone = here.root.parent / (here.root.name + "-клон"); self.addCleanup(shutil.rmtree, clone, True)
        repo_git = lambda *a: subprocess.run(["git", "-C", str(clone), *a], capture_output=True, text=True)
        subprocess.run(["git", "clone", "-q", str(there.root), str(clone)], check=True)
        for n, cmd in enumerate((f"cd ..; cd {clone.name}; python3 fix.py", f"python3 - <<'E'\nopen('{clone}/result.py','w')\nE", f"git -C {clone} status; python3 /tmp/x.py")):
            here.pre("Bash", command=cmd, code=0); (clone / "result.py").write_text(f"value = {n + 5}\n")
            here.post("Bash", command=cmd, code=2, message="Код изменён при закрытых воротах: result.py"); (clone / "result.py").write_text("value = 0\n"); here.pre("Bash", command=cmd, code=0); here.post("Bash", command=cmd)
        (clone / "result.py").write_text("value = 9\n"); self.assertIn("кто, неизвестно", here.pre("Bash", command=f"cd {clone}; ls", code=0).stdout)
        repo_git("add", "-A"); self.assertIn("закрытых воротах", repo_git("commit", "-m", "мимо").stderr)

    def test_work_begins_and_ends(self):
        repo = Repo(self); repo.pre(code=2, message="Запись кода закрыта"); repo.df("init", code=0); repo.pre(code=0)
        self.assertTrue(list((repo.root / ".df/archive").glob("*/gates.json"))); repo.df("init", "light", "Хитрость", code=1); repo.df("init", "data", "Перенос", code=0); repo.pre(code=2)
        (repo.root / ".df/gates.json").unlink(); repo.pre(code=2, message="Запись кода закрыта")

    def test_work_of_old_type_goes_on(self):
        repo = Repo(self); code = "import runpy, sys, pathlib; d = runpy.run_path(sys.argv[1], run_name='df'); pr = d['here'](); g = pr.gates(); g['work']['type'] = 'bug'; g['seal'] = d['seal'](g); d['save'](pr.df / 'gates.json', g); d['save'](pr.shadow, g)"
        repo.expect(repo.run(PYTHON, "-c", code, repo.script), 0); repo.df("status", code=0, message="фича: «Строка результата»"); repo.pre(code=2)

    def test_release_takes_all_since_last_one(self):
        repo = self.light(); born = repo.git("rev-parse", "HEAD").stdout.strip(); base = lambda: json.loads((repo.root / ".df/gates.json").read_text())["work"]["base"]
        repo.write("result.py", "value = 1\n"); repo.git("add", "-A"); repo.git("commit", "-qm", "правка"); repo.df("init", "feature", "Без выкладки", code=0); self.assertFalse(born.startswith(base()))
        repo.write("DEPLOY.md", "---\nkind: local\n---\n"); repo.df("init", "feature", "Выпуск", code=0); self.assertTrue(born.startswith(base()))
        (repo.root / "DEPLOY.md").unlink(); repo.df("init", "feature", "Описание позже", code=0); self.assertFalse(born.startswith(base())); repo.write("DEPLOY.md", "---\nkind: local\n---\n"); repo.df("check", "9"); self.assertTrue(born.startswith(base()))
        (repo.shared / "release.json").write_text(json.dumps({"version": repo.base[:10], "t": 0, "at": "", "watched": 1}))
        repo.df("init", "feature", "Второй", code=0); self.assertTrue(repo.base.startswith(base()))


if __name__ == "__main__":
    unittest.main()
