# 0005. The agents' trail: one log in the shared git folder

Decision: `.git/df/trail.jsonl` (every working copy sees the shared git folder). Only the command writes to it, under a file lock. A message to another agent is a call, the fact lies in the note. A claim on a task lasts for a limited time; if the owner died and the time is up, someone else takes it. A code write checks who holds the claim now.

## Rejected
- A file in the working copy: neighbouring copies do not see it, and it conflicts on a merge.
- An sqlite database: nobody can read the log with their eyes, and one machine gains nothing from it.
- A claim without a time limit: a dead agent locks the task forever.

## Consequences
- It works on one machine. A second machine or a long backlog calls for a board, and that is another product.
