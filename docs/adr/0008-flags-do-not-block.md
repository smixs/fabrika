# 0008. A red flag holds neither a write nor a turn

An agent can turn tests green without fixing the code: delete a check, weaken it, switch it off, replace a module. The script compares all the tests before and after the work: for every old test it looks for a pair by name, by the same checks, by a similar body. What it did not find, or what became weaker, is a red flag.

Decision: a flag shows up at once in one line and stops nothing. The reviewer closes it, not the author: "legitimate, because..." or a return. While a flag is open, gate 10 is closed. There is one exception: something that looks like a key does not get into a commit until the human says it is not a secret.

## Rejected
- Stopping a write on a flag: an honest edit (a test deleted together with its function) looks the same, and someone would have to let the agent through by hand.
- Comparing pieces of the diff, as `code-quality` does: a move or new formatting gave a false flag, while a rename into something that is not a test went through silently.
- Code complexity as a gate: it is expensive and does not catch cheating.

## Consequences
- One honest edit costs the reviewer at most one line of explanation per file.
- The script does not see cheating inside a test that keeps the number and the kind of checks: that is the job of the reviewer and the breaks.
