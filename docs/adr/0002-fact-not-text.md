# 0002. We hold a write by the facts and not by the text of the command

Context: a code write can hide in `python -c`, `git apply`, MCP or a background process. Parsing the text of a command will not catch everything.

Decision: the kit remembers the fingerprint of the code files it last accepted and whether the gates were open then. It compares on every hook event. If the code changed while the gates were closed at the start of the call, that is a debt. What a debt closes is decided in 0006. We refuse an obvious write (the Write tool, `>`, `tee`) in advance, so that nobody has to undo it.

## Rejected
- Parsing the command alone: it catches only an obedient agent.
- Removing write permission from the files: the agent restores it with one command, and the human's editor breaks.
- Comparing only before and after a single call: it misses a background process that writes later.

## Consequences
- Edits between the end of a turn and a new message count as the human's edits, and we write that in the log. A background process that waits for the end of the turn gets through this way: the log and CI catch it.
- An edit the human makes in an editor in the middle of a turn, with the gates closed, becomes a debt without an owner: it does not disturb the agent, but it will not get into a commit. The human's words clear it (`.df/df accept`).
