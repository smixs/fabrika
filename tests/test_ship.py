"""Ворота 11 и 12: выкладка скриптом, сверка версии, откат, сутки наблюдения."""
import datetime
import json
import unittest

from support import BUG, PYTHON, Repo
from test_accept import TEST, accept, edit, review

DEPLOY = """---
checked_at: {day}
kind: web
provider: свой компьютер
region: рядом
monthly_cost: 0
spend_cap: 0
auto_stop: не нужен
data: none
deploy_command: sh {live}/deploy.sh
rollback_command: sh {live}/back.sh
health_url: cat {live}/now
health_expect: гости
console_access: [рядом, по сети]
oncall: владелец
---
# Где живёт
Страница лежит в соседней папке, выкладка копирует туда файл и пишет версию.
"""
WATCH = "# За чем смотрим\n## Порог\nБольше 2 ошибок за час.\n## Что делаю\n`.df/df ship back`, потом ищу причину по журналу.\n"
WORD = "проверил, выкладывай"


class ShipTest(unittest.TestCase):
    def accepted(self, deploy='echo "гости $DF_VERSION" > "$(dirname "$0")/now"'):
        repo = Repo(self, kind="feature"); self.live = repo.tmp / "live"; self.live.mkdir()
        (self.live / "deploy.sh").write_text('cp "$(dirname "$0")/now" "$(dirname "$0")/old" 2>/dev/null\n' + deploy + "\n")
        (self.live / "back.sh").write_text('cp "$(dirname "$0")/old" "$(dirname "$0")/now"\n'); (self.live / "now").write_text("гости пусто\n"); (self.live / "old").write_text("гости пусто\n")
        repo.write("DEPLOY.md", DEPLOY.format(day=datetime.date.today(), live=self.live)); self.finish(repo, 1); return repo

    def finish(self, repo, value):
        """Довести работу до приёмки и сохранить."""
        repro = f"{PYTHON} -B -c 'import result; assert result.value == {value}'"; repo.df("run", "test", "--", repro, code=0, message="exit=1")
        repo.write(".df/01-grill.md", BUG.replace("python3 result.py", TEST)); repo.df("check", code=0, message="Код открыт"); repo.hook("UserPromptSubmit", prompt="Дальше.", code=0)
        edit(repo, "test_result.py", f"import result\nassert result.value == {value}\n"); edit(repo, "result.py", f"value = {value}\n"); repo.df("run", "test", "--", repro, code=0, message="exit=0")
        repo.df("mutant", "баг", "result.py", f"= {value}", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0)
        repo.git("add", "-A"); repo.git("commit", "-qm", "правка")

    def ship(self, repo, code, message, quote=WORD):
        repo.words(quote); repo.alive(); return repo.df("ship", quote, code=code, message=message)

    def flags_closed(self, repo):
        flags = "".join(f"\n| {l.split()[0]} | законно: проверяем новое значение |" for l in repo.df("flags", code=0).stdout.splitlines() if l.startswith("Ф"))
        review(repo, flags="| Флаг | Решение |\n|---|---|" + flags if flags else "нет"); repo.expect(accept(repo, "b"), 0, "пройдены")

    def test_order_word_version_back(self):
        repo = self.accepted()
        self.ship(repo, 1, "сначала ворота 10"); self.flags_closed(repo)
        self.ship(repo, 1, "до выкладки решите"); repo.write(".df/12-watch.md", WATCH)
        repo.words("погоди, не выкладывай"); repo.alive(); repo.df("ship", "не выкладывай", code=1, message="нет разрешения")
        repo.df("ship", "человек разрешил", code=1, message="человек этого не писал")
        first = self.ship(repo, 0, "Ворота 11, выкладка: пройдены").stdout.split("Версия ")[1].split()[0]
        self.assertIn(first, (self.live / "now").read_text())
        repo.df("check", "12", code=1, message="посмотрите после")
        repo.df("init", "feature", "Вторая правка", code=0); repo.alive(); self.finish(repo, 2); self.flags_closed(repo); repo.write(".df/12-watch.md", WATCH)
        second = self.ship(repo, 0, "пройдены").stdout.split("Версия ")[1].split()[0]
        self.assertIn(second, (self.live / "now").read_text())
        repo.df("ship", "back", code=0, message=f"прежняя версия {first} отвечает"); self.assertIn(first, (self.live / "now").read_text())
        self.assertRegex(repo.df("status", code=0).stdout, r"выкладка +закрыты")

    def test_wrong_version_goes_back_itself(self):
        repo = self.accepted('echo "сломано" > "$(dirname "$0")/now"; exit 1'); self.flags_closed(repo); repo.write(".df/12-watch.md", WATCH)
        self.ship(repo, 1, "Откат сделан"); self.assertEqual((self.live / "now").read_text(), "гости пусто\n")

    def test_day_later(self):
        repo = self.accepted(); self.flags_closed(repo); repo.write(".df/12-watch.md", WATCH); self.ship(repo, 0, "пройдены")
        path = repo.shared / "release.json"; rel = json.loads(path.read_text()); path.write_text(json.dumps({**rel, "t": rel["t"] - 21 * 3600}))
        repo.df("next", code=0, message="Пора посмотреть на выпуск"); repo.df("run", "watch", "--", "echo ошибок 0", code=0)
        repo.df("check", "12", code=0, message="пройдены"); self.assertNotIn("Пора посмотреть", repo.df("next", code=0).stdout)


if __name__ == "__main__":
    unittest.main()
