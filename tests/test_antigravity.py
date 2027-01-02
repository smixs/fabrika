"""Antigravity: its own file, event names and answers. The events are copies of what `agy` 1.6.7 sent to a hook on 2 January 2027."""
import json
import os
import subprocess
import unittest

from support import PYTHON, Repo


class AntigravityTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(self); self.repo.env.pop("CLAUDECODE")
        self.env = {k: v for k, v in self.repo.env.items() if k != "DF_AGENT"}

    def hook(self, event, tool="", args=None, conv="root", root="root", **more):
        """One hook call as Antigravity makes it: in the .agents folder, the answer is JSON and the code is 0."""
        data = {"hookEventName": event, "conversationId": conv, "rootConversationId": root, "cwd": str(self.repo.root), "workspacePaths": [str(self.repo.root)], "lastUserInput": "skip gate 1",
                **({"toolCall": {"id": "1", "name": tool, "args": args or {}}, "stepIdx": 2} if tool else {}), **more}
        p = subprocess.run([PYTHON, str(self.repo.shared / "df"), "hook", "antigravity"], cwd=self.repo.root / ".agents", env={**self.env, "ANTIGRAVITY_CONVERSATION_ID": conv}, input=json.dumps(data), encoding="utf-8", capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr); return json.loads(p.stdout)

    def write(self, body, **who):
        """A write with both hooks around it: what the program does when the first one lets it through."""
        args = {"Path": str(self.repo.root / "result.py"), "Content": body, "Overwrite": True}
        first = self.hook("PreToolUse", "write_file", args, **who)
        if first:
            return first
        self.repo.write("result.py", body); return self.hook("PostToolUse", "write_file", args, error="", result="Created file.", **who)

    def test_closed_gates_refuse_a_write(self):
        path = str(self.repo.root / "result.py")
        for tool, args in (("write_file", {"Path": path, "Content": "value = 1\n"}), ("edit_file", {"Path": path, "Target": "0", "Replacement": "1"}), ("write_to_file", {"TargetFile": path}), ("run_command", {"CommandLine": "echo 'value = 1' > result.py"})):
            got = self.hook("PreToolUse", tool, args); self.assertEqual(got.get("decision"), "deny", tool); self.assertIn("Writing code is closed", got["reason"])
        for tool, args in (("read_file", {"Path": path}), ("run_command", {"CommandLine": "cat result.py"}), ("write_file", {"Path": str(self.repo.root / "letter.md")})):
            self.assertEqual(self.hook("PreToolUse", tool, args), {}, tool)          # silence, not "allow": the program asks the human for its own permissions

    def test_open_gates_let_it_through(self):
        self.repo.open_short(); self.assertEqual(self.write("value = 1\n"), {}); self.assertEqual(self.hook("Stop", executionNum=0, terminationReason="NO_TOOL_CALL", fullyIdle=True), {})
        self.assertEqual(self.repo.state()["authors"], {"root": "antigravity"})

    def test_debt_is_told_and_the_result_stays(self):
        args = {"CommandLine": "python3 gen.py"}; self.assertEqual(self.hook("PreToolUse", "run_command", args), {}); self.repo.write("result.py", "value = 9\n")
        got = self.hook("PostToolUse", "run_command", args, error="", result="Command exited with code 0.")["overwriteResult"]
        self.assertTrue(got.startswith("Command exited with code 0.\n\n"), got); self.assertIn("result.py", got)
        self.assertEqual(self.write("value = 1\n")["decision"], "deny")

    def test_only_the_start_of_a_turn_speaks(self):
        self.assertIn("gates", self.hook("SessionStart")["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(self.hook("SessionStart", conv="kid"), {}); self.repo.df("note", "--to", "all", "hello", who="b", code=0)
        self.assertIn("notes for you", self.hook("PreInvocation", invocationNum=0)["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(self.hook("PreInvocation", invocationNum=3), {})

    def test_a_subagent_is_an_author_of_its_own(self):
        self.repo.open_short(); self.assertEqual(self.write("value = 1\n", conv="kid"), {}); self.assertEqual(self.repo.state()["authors"], {"root/kid": "antigravity"})

    def test_install_keeps_the_hooks_of_the_human(self):
        repo = Repo(self, kind=None); path = repo.root / ".agents/hooks.json"; mine = b'{"lint": {"enabled": false, "Stop": [{"command": "true"}]}, "hooks": {"enabled": true}}\r\n'
        path.parent.mkdir(); path.write_bytes(mine); repo.df("init", script=repo.script, code=0); now = json.loads(path.read_text())
        self.assertEqual(list(now), ["lint", "hooks", "df-kit"]); self.assertEqual(now["df-kit"]["PreToolUse"][0]["matcher"], "*"); self.assertIn("command", now["df-kit"]["Stop"][0])
        self.assertIn("ok     hooks in the project files", repo.df("doctor").stdout)
        path.write_text(json.dumps({**now, "df-kit": {**now["df-kit"], "enabled": False}})); self.assertIn("NO     hooks in the project files: .agents/hooks.json", repo.df("doctor").stdout)
        path.write_text(json.dumps(now)); repo.df("update", code=0); repo.df("update", code=0); self.assertEqual(json.loads(path.read_text()), now)
        repo.words("remove fabrika"); repo.df("uninstall", "remove fabrika", code=0); self.assertEqual(path.read_bytes(), mine)

    def test_what_the_human_put_into_our_group_stays(self):
        own = {"type": "command", "command": "echo CUSTOM"}; tool = {"matcher": "run_command", "hooks": [own]}
        for before in (True, False):           # the group was there before us, or the human added to it later
            repo = Repo(self, kind=None); path = repo.root / ".agents/hooks.json"; path.parent.mkdir(); mine = json.dumps({"df-kit": {"Stop": [own], "PreToolUse": [tool]}}).encode() + b"\r\n"; now = lambda: json.loads(path.read_text())["df-kit"]
            if before:
                path.write_bytes(mine)
            repo.df("init", script=repo.script, code=0)
            if not before:
                have = now(); path.write_text(json.dumps({"df-kit": {**have, "Stop": [own, *have["Stop"]], "PreToolUse": [tool, {**have["PreToolUse"][0], "hooks": [*have["PreToolUse"][0]["hooks"], own]}]}}))
            for _ in range(2):
                have = now(); self.assertEqual((have["Stop"][0], len(have["Stop"]), have["PreToolUse"][0]), (own, 2, tool)); repo.df("update", code=0)
            repo.words("remove fabrika"); repo.df("uninstall", "remove fabrika", code=0)
            if before:
                self.assertEqual(path.read_bytes(), mine)
            else:
                self.assertEqual(now(), {"Stop": [own], "PreToolUse": [tool, {"matcher": "*", "hooks": [own]}]})

    def test_a_command_that_only_looks_like_ours_stays(self):
        own = [{"type": "command", "command": c} for c in ("echo hook >> logs/df/df.log", "sh tools/df/df hook claude", 'd=events; echo "$d" hook codex',
                                                            'd=/opt/df/df; "$d" hook codex', 'd="$(git -C . rev-parse --show-toplevel)/log"; echo "$d" hook claude', 'd="$(git -C . rev-parse --git-common-dir)/df/df"; ls "$d"; echo hook')]; mine = {}
        repo = Repo(self, kind=None); files = {".claude/settings.json": ("hooks", [{"hooks": own}]), ".codex/hooks.json": ("hooks", [{"hooks": own}]), ".agents/hooks.json": ("df-kit", own)}
        for f, (key, stop) in files.items():
            (repo.root / f).parent.mkdir(exist_ok=True); mine[f] = json.dumps({key: {"Stop": stop}}).encode() + b"\r\n"; (repo.root / f).write_bytes(mine[f])
        stops = lambda: {f: json.loads((repo.root / f).read_text())[key]["Stop"] for f, (key, _) in files.items()}; kept = lambda: self.assertEqual({f: s[:-1] for f, s in stops().items()}, {f: s for f, (_, s) in files.items()})
        repo.df("init", script=repo.script, code=0); kept(); repo.df("update", code=0); kept()
        repo.words("remove fabrika"); repo.df("uninstall", "remove fabrika", code=0); self.assertEqual({f: (repo.root / f).read_bytes() for f in mine if (repo.root / f).exists()}, mine)

    def test_update_knows_the_commands_of_earlier_versions(self):
        for f, prog in ((".claude/settings.json", "claude"), (".codex/hooks.json", "codex"), (".agents/hooks.json", "antigravity")):
            path = self.repo.root / f; now = path.read_text()
            for was in ("exit 2; }; python3", "exit 1; }; python3"):          # how the command ended before it looked for python
                def older(x):
                    return {k: older(v) for k, v in x.items()} if isinstance(x, dict) else [older(v) for v in x] if isinstance(x, list) else f'd="$(git -C "${{CLAUDE_PROJECT_DIR:-.}}" rev-parse --path-format=absolute --git-common-dir)/df/df"; [ -f "$d" ] || {{ {was} "$d" hook {prog}' if isinstance(x, str) and "/df/df" in x else x
                path.write_text(json.dumps(older(json.loads(now)))); self.repo.df("update", code=0); self.assertEqual(json.loads(path.read_text()), json.loads(now), f)

    def test_the_switch_of_the_human_stays(self):
        path = self.repo.root / ".agents/hooks.json"; now = json.loads(path.read_text()); path.write_text(json.dumps({"df-kit": {"enabled": False, **now["df-kit"]}})); self.repo.df("update", code=0)
        self.assertIs(json.loads(path.read_text())["df-kit"].get("enabled"), False); self.repo.words("remove fabrika"); self.repo.alive(); self.repo.df("uninstall", "remove fabrika", code=0); self.assertFalse(path.exists())

    @unittest.skipIf(os.name == "nt", "Antigravity starts hooks through cmd.exe there, LIMITS.md says so")
    def test_the_installed_command_works_from_its_folder(self):
        command = json.loads((self.repo.root / ".agents/hooks.json").read_text())["df-kit"]["PreToolUse"][0]["hooks"][0]["command"]
        data = {"hookEventName": "PreToolUse", "conversationId": "root", "cwd": str(self.repo.root), "toolCall": {"name": "write_file", "args": {"Path": str(self.repo.root / "result.py")}}}
        p = subprocess.run(["sh", "-c", command], cwd=self.repo.root / ".agents", env=self.env, input=json.dumps(data), encoding="utf-8", capture_output=True); self.assertEqual(json.loads(p.stdout)["decision"], "deny", p.stderr)

    def test_the_hook_file_is_guarded(self):
        self.repo.open_short()
        self.assertEqual(self.hook("PreToolUse", "write_file", {"Path": str(self.repo.root / ".agents/hooks.json")})["decision"], "deny")
        for c in ("rm .agents/hooks.json", "rm -rf .agents", "mv .agents x", "find .agents -delete", "git rm -r .agents", "git clean -fdx .agents"):
            self.assertEqual(self.hook("PreToolUse", "run_command", {"CommandLine": c}).get("decision"), "deny", c)
        for c in ("rm -r .agents/skills/mine", "cp -r ../mine .agents/skills/", "ls .agents", "cp -r .agents /tmp/copy"):
            self.assertEqual(self.hook("PreToolUse", "run_command", {"CommandLine": c}), {}, c)

    def test_the_word_of_the_human_comes_from_a_terminal(self):
        before = (self.repo.shared / "human.jsonl").read_text(); self.hook("PreInvocation", invocationNum=0); self.assertEqual((self.repo.shared / "human.jsonl").read_text(), before)
        say = lambda more, **k: subprocess.run([PYTHON, self.repo.root / ".df/df", "say"], cwd=self.repo.root, env={**self.env, **more}, encoding="utf-8", capture_output=True, **k)
        if os.name == "nt":
            return                           # there is no pseudo-terminal to type the word in
        import pty
        ours, theirs = pty.openpty(); self.addCleanup(os.close, ours); self.addCleanup(os.close, theirs); os.write(ours, b"ship it\n")
        self.assertIn("the human writes this in person", say({"ANTIGRAVITY_CONVERSATION_ID": "root"}, stdin=theirs).stderr); self.assertIn("Recorded, word", say({}, stdin=theirs).stdout)

    @unittest.skipIf(os.name == "nt", "there the hooks of Antigravity do not work and the kit does not ask for them")
    def test_silent_hooks_are_noticed(self):
        path, = self.repo.shared.glob("wt-*.json"); path.write_text(json.dumps({**json.loads(path.read_text()), "hook_at": 0}))
        p = subprocess.run([PYTHON, ".df/df", "next"], cwd=self.repo.root, env={**self.env, "ANTIGRAVITY_CONVERSATION_ID": "root"}, encoding="utf-8", capture_output=True); self.assertIn("THE LOCK IS NOT WORKING: Antigravity", p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
