"""Gates 11 and 12: release by script, version check, rollback, a day of watching."""
import datetime
import json
import unittest

from support import BUG, Repo
from test_accept import TEST, accept, edit, review

DEPLOY = """---
checked_at: {day}
kind: web
provider: own computer
region: nearby
monthly_cost: 0
spend_cap: 0
auto_stop: not needed
data: none
deploy_command: sh {live}/deploy.sh
rollback_command: sh {live}/back.sh
health_url: cat {live}/now
health_expect: guests
console_access: [nearby, over the network]
oncall: owner
---
# Where it lives
The page lies in the folder next door, the release copies the file there and writes the version.
"""
WATCH = "# What we watch\n## Threshold\nMore than 2 errors an hour.\n## Action\n`.df/df ship back`, then I look for the cause in the log.\n"
WATCH_RU = "# За чем смотрим\n## Порог\nБольше 2 ошибок за час.\n## Что делаю\n`.df/df ship back`, потом ищу причину по журналу.\n"
WORD, WORD_RU = "checked, ship it", "проверил, выкладывай"


class ShipTest(unittest.TestCase):
    def accepted(self, deploy='echo "guests $DF_VERSION" > "$(dirname "$0")/now"'):
        repo = Repo(self, kind="feature"); self.live = repo.tmp / "live"; self.live.mkdir()
        (self.live / "deploy.sh").write_text('cp "$(dirname "$0")/now" "$(dirname "$0")/old" 2>/dev/null\n' + deploy + "\n")
        (self.live / "back.sh").write_text('cp "$(dirname "$0")/old" "$(dirname "$0")/now"\n'); (self.live / "now").write_text("guests empty\n"); (self.live / "old").write_text("guests empty\n")
        repo.write("DEPLOY.md", DEPLOY.format(day=datetime.date.today(), live=self.live.as_posix())); self.finish(repo, 1); return repo

    def finish(self, repo, value):
        """Bring the work to the review and save it."""
        repro = f"python3 -B -c 'import result; assert result.value == {value}'"; repo.df("run", "test", "--", repro, code=0, message="exit=1")
        repo.write(".df/01-grill.md", BUG.replace("python3 result.py", TEST)); repo.df("check", code=0, message="The code is open"); repo.hook("UserPromptSubmit", prompt="Go on.", code=0)
        edit(repo, "test_result.py", f"import result\nassert result.value == {value}\n"); edit(repo, "result.py", f"value = {value}\n"); repo.df("run", "test", "--", repro, code=0, message="exit=0")
        repo.df("mutant", "bug", "result.py", f"= {value}", "= 0", "--", TEST, code=0); repo.df("check", "9", code=0)
        repo.git("add", "-A"); repo.git("commit", "-qm", "edit")

    def ship(self, repo, code, message, quote=WORD):
        repo.words(quote); repo.alive(); return repo.df("ship", quote, code=code, message=message)

    def flags_closed(self, repo):
        flags = "".join(f"\n| {l.split()[0]} | legitimate: we check the new value |" for l in repo.df("flags", code=0).stdout.splitlines() if l.startswith("F"))
        review(repo, flags="| Flag | Decision |\n|---|---|" + flags if flags else "none"); repo.expect(accept(repo, "b"), 0, "passed")

    def test_order_word_version_back(self):
        repo = self.accepted()
        self.ship(repo, 1, "pass gate 10"); self.flags_closed(repo)
        self.ship(repo, 1, "before the release settle this"); repo.write(".df/12-watch.md", WATCH)
        for said, quote in (("погоди, не выкладывай", "не выкладывай"), ("wait, do not ship it", "do not ship it")):
            repo.words(said); repo.alive(); repo.df("ship", quote, code=1, message="these words give no permission")
        repo.df("ship", "the human allowed it", code=1, message="the human has not written this")
        first = self.ship(repo, 0, "Gate 11, release: passed").stdout.split("Version ")[1].split()[0]
        self.assertIn(first, (self.live / "now").read_text())
        repo.df("check", "12", code=1, message="look after")
        repo.df("init", "feature", "Second edit", code=0); repo.alive(); self.finish(repo, 2); self.flags_closed(repo); repo.write(".df/12-watch.md", WATCH)
        second = self.ship(repo, 0, "passed", WORD_RU).stdout.split("Version ")[1].split()[0]
        self.assertIn(second, (self.live / "now").read_text())
        repo.df("ship", "back", code=0, message=f"the previous version {first} answers"); self.assertIn(first, (self.live / "now").read_text())
        self.assertRegex(repo.df("status", code=0).stdout, r"release +closed")

    def test_wrong_version_goes_back_itself(self):
        repo = self.accepted('echo "broken" > "$(dirname "$0")/now"; exit 1'); self.flags_closed(repo); repo.write(".df/12-watch.md", WATCH)
        self.ship(repo, 1, "Rolled back"); self.assertEqual((self.live / "now").read_text(), "guests empty\n")

    def test_day_later(self):
        repo = self.accepted(); self.flags_closed(repo); repo.write(".df/12-watch.md", WATCH_RU); self.ship(repo, 0, "passed")
        path = repo.shared / "release.json"; rel = json.loads(path.read_text()); path.write_text(json.dumps({**rel, "t": rel["t"] - 21 * 3600}))
        repo.df("next", code=0, message="Time to look at the release"); repo.df("run", "watch", "--", "echo errors 0", code=0)
        repo.df("check", "12", code=0, message="passed"); self.assertNotIn("Time to look", repo.df("next", code=0).stdout)


if __name__ == "__main__":
    unittest.main()
