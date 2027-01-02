# What the lock does not hold

There is no complete protection on your own machine: the agent runs as your user. This is what we know about.

| Way around | What happens |
|---|---|
| Codex, where the project hooks were not approved in `/hooks` | Not held. Codex silently skips the hooks. `.df/df next` says “THE LOCK IS NOT WORKING”, `check` and `skip` refuse, the git hook and CI still work |
| Antigravity, where our hook is switched off (`"enabled": false` in `.agents/hooks.json`) | Not held, and the program says nothing. `.df/df doctor` names the file at once. A minute and a half after the last call the hook saw, `.df/df next` says “THE LOCK IS NOT WORKING”, and `check` and `skip` refuse. CI is red as soon as the change has code in it. The git hook still works |
| Antigravity on Windows | Hooks do not hold: it starts them through `cmd.exe`, and ours is written for sh. It works as a program without hooks, see below |
| Antigravity: the human's word in the chat | Does not count: its log does not tell a human from `agy -p`. The human types `.df/df say` in their own terminal |
| Antigravity: a notice that is not a refusal | Shown after a tool call and at the start of a turn. Before a call and at the end of a turn the program has no place for it, and it is lost. A refusal is never lost |
| Code written by a command that does not look like a write (`python -c`, a patch from a stream, `cp`) | Not held at the moment of writing: honest commands would suffer. We find it by the facts right after the command, further writes are closed until `undo`, and CI is red |
| A subagent or a child thread writes code while the main session is working | Found, but the owner of the debt may stay unknown (`?`). Undo works only by file name |
| Codex: tools that the program does not show to hooks | Not held at the moment of writing. The next visible call finds the changed file |
| An agent recalculates the checksum of `gates.json` on purpose | Not held, CI catches it: it checks the files and not the records |
| An agent forges `.git/df` or its program's log on purpose | Not held. CI prints the quotes behind every skip, and you compare them |
| A background process waits for the end of the turn and writes code | Not held: edits between turns count as yours. Visible in `.git/df/journal.log` |
| `git commit` and `git push` that bypass the hooks, hidden in a script | Not held at the moment of sending. Right after the command the code becomes a debt, the next write is closed, and CI is red. After a commit past the hook an ordinary push still stops code about money, access and personal data, unless the pre-push hook was edited by you or removed, or `core.hooksPath` leads to other hooks (`.df/df doctor` says so) |
| A direct push to the main branch without branch protection | Not held: CI turns red afterwards. Make the `df` check required |
| The same change also edits the CI file | Not held without branch protection. Set a code owner on `.github/` |
| Inside bb: `bb thread tell` with a cleaned environment | Not held. bb records such a sender as the human. We refuse the obvious form of the command |
| An agent types in another program's terminal in your name | Not held |
| Code in a file that looks like text (`payload.txt`) and is run later | Not held at the moment of writing: letters matter more. CI catches it if the changed code runs or includes that file |
| A file of an unknown type without the executable bit | Not held: we say so in one line and let it through |
| A long background command calls `.df/df check` itself | A false alarm, “THE LOCK IS NOT WORKING”: the hook has not seen a call for more than a minute and a half. Repeat `check` as an ordinary command |
| The flag “the code under test is replaced” is dodged by an extra call of the real function inside the fake | Not held, the reviewer catches it. The reverse also happens: an honest helper with the same name gets a flag, and the reviewer writes “legitimate” |
| A file over 600 lines grows in ordinary changes, in small commits that nobody reviews | We only say so, once per hundred lines. An ordinary change is counted from the last commit, so after the commit the flag is gone and nobody has to answer it. Work with gates and a release are counted from their start: there the whole growth is visible and needs an answer |
| A large file is code in a data format, a style, a test, a migration, or lies in `generated`, `vendor` or `third_party` | No flag: we do not count the lines there |
| A few very long lines instead of many, or ten files of 599 lines | No flag. The reviewer catches it |
| The hook itself fails | Not held, we do not close the session. The git hook and CI hold |
| A copy of the project in another folder without git | Not held, and we do not try: bringing the code back into the project is still a write |
| Product code hidden in `deploy/` | Not held, the reviewer catches it |
| An agent does big work as an ordinary change, or closes started work with a bare `init` | Not held: an ordinary change is always open. After 200 lines we give a hint, and closed work is visible in `.df/archive`. `df ship` will not release it without a review |
| An agent's program without hooks (anything but Claude Code, Codex and Antigravity) | We do not hold code writes on the fly. The commit, CI and the release hold: keys, the review of critical code, the human's word. The script does not know who wrote the code there, so it marks the review as weak |
| An agent without hooks opens a terminal and types `.df/df say` itself | We cannot tell it from the human |
| Critical code written in words the script does not know | Not held: we look for the word in the whole changed function, but we miss a calculation without familiar words. Add the file to `.df/critical.txt` |
| Critical code passed the review and the error stayed | We hold only the fact of the review and the commands the reviewer wrote down. On a training cash register one review out of three missed a lost receipt |
| An agent wrote critical code and did not save it in git | We say so once. The commit and CI hold, the conversation does not |
| A path to a neighbouring project hidden inside a script | The hook does not hold it. That project's git hook and CI remain |
| A new task disguised as old work that is already open | Not held, the reviewer catches it |
| The model is honest but about something else | Not held, the reviewer catches it: the script sees only traits and rules |
| The human's answers are genuine but the questions are empty | Not held, the reviewer catches it |
| Two agents in one working copy | We refuse the write tool on a file that is taken. We cannot tell apart writes by commands at the same instant: the debt has no owner. Give each agent its own working copy |
| A picture outside the interface folders, translated strings in `.csv` | Free: we count them as text |
| A trait named with a word the script does not know | Not held, the reviewer catches it |
| Another agent writes into a bb thread and the program does not mark the sender | A message signed at the start (“[name] …”) does not count as the human's word. Without a signature we cannot tell: such an agent can “allow” a release or a skip. Check the quote in `skips.log` and `.df/11-release.md` |
| An agent retells the human's words from another thread | Held: they never count, even with a number and a link. The human writes it themselves, in one line |
| Two subagents of one session write at the same time | We record both as the author, or the wrong one. The error is on the strict side: you will be asked for another reviewer |
| A reviewer from the same program with a clean slate | Held, but marked “weak review”: it has the same blind spots |
| The main branch was merged in after the review | Gates 9 and 10 close: the code is different now. You need a new run and a short review |
| The project's own checks in CI | The kit does not run them, it only verifies the gates. Add your check command to your CI |
| Rolling back data | `ship back` brings back the code. It will not bring back database rows, letters or payments |
| A page prints the expected version next to the live one | Not held at the first release: there is no previous version to compare with. Held after that: the previous version must disappear from the response |
| Hundreds of lines deleted and one added | We measure size by added lines, so there is no “big change” hint. Styles (CSS) do not count at all. We do see money and access in what was deleted |
| An ordinary push asks for a review that is already there | It happens with `git subtree push` (the history of a subfolder has no `.df`) and, in a project where the kit was installed by an earlier version, on the first push to an empty server or next to a main branch that is not called `main` or `master`. The human pushes in person with `--no-verify` |
| Gates 9 and 10 were skipped and the commit date was forged | Not held: we take the commit time from git |
| A release by hand, past `df ship` | Not held. The script will not know which version to go back to |
| On Windows a file was changed to the same size and its modification time was set back | Not held: there is no real ctime there, and git does not see such an edit either |
| On Windows the agent works through PowerShell | Partly: the debt, the commit and the push are held. We read the command as sh, so `Remove-Item` on a file of the gates is not recognized |

Checked on macOS and on native Windows 11 with Git for Windows. Antigravity was checked as its command line program `agy` 1.6.7 on macOS, its desktop app and editor were not. Linux and Windows WSL have not been checked.
