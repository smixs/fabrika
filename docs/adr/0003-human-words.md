# 0003. The program's own log confirms the human's words

Context: skipping a gate rests on the exact words of the human. The hook receives a message as "a user message" both from the human and from another agent. Checked on 2026-12-28: the first message of a spawned bb thread and a `bb thread tell` with a cleaned environment arrive with no mark at all.

Decision: the hook writes the message into `.git/df/human.jsonl`. On a skip the script looks for it again in the program's log (Claude Code, Codex) or in the bb log and checks who sent it. These do not count: a subagent, `claude -p`, `codex exec`, a message marked as coming from another agent, the first message of a bb thread. A skip needs the words "skip gate N" and not just any consent.

## Rejected
- Trusting the hook's record: an agent can call the hook itself with invented text.
- Signing with a key: the key belongs to the same user, so the agent can read it.

## Consequences
- "Just do it quickly" does not open the gates. The agent asks for one exact phrase.
- bb records `bb thread tell` with a cleaned environment as the human. The hook refuses the obvious form of that command; we do not hold it completely.
