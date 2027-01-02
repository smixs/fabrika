# 0008. A red flag holds neither a write nor a turn

An agent can turn tests green without fixing the code: delete a check, weaken it, switch it off, replace a module. The script compares all the tests before and after the work: for every old test it looks for a pair by name, by the same checks, by a similar body. What it did not find, or what became weaker, is a red flag.

Decision: a flag shows up at once in one line and stops nothing. The reviewer closes it, not the author: "legitimate, because..." or a return. While a flag is open, gate 10 is closed. There is one exception: something that looks like a key does not get into a commit until the human says it is not a secret.

A large file is a flag too. Agents grow one file in small commits, and no single commit looks wrong: in one project a file reached 12,659 lines. A code file over 600 lines raises a flag when it is new or longer than before the work. When it shrinks or keeps its length there is no flag, so cutting an old file up costs nothing. A moved file is compared with itself, and one old file explains only one new file: a copy next to it is new. A file cut into large parts and removed in one change raises a flag for every part over 600 lines, except a part that is nearly the whole old file.

## Rejected
- Refusing a write above 600 lines: old projects already have such files, and a fix in one of them would stop.
- A limit in a settings file: one more thing to set up, and an agent can raise it.
- Stopping a write on a flag: an honest edit (a test deleted together with its function) looks the same, and someone would have to let the agent through by hand.
- Comparing pieces of the diff, as `code-quality` does: a move or new formatting gave a false flag, while a rename into something that is not a test went through silently.
- Code complexity as a gate: it is expensive and does not catch cheating.

## Consequences
- The number of a large file flag changes once per hundred lines: the agent is not told after every edit, and the reviewer's answer does not cover endless growth.
- One honest edit costs the reviewer at most one line of explanation per file.
- The script does not see cheating inside a test that keeps the number and the kind of checks: that is the job of the reviewer and the breaks.
