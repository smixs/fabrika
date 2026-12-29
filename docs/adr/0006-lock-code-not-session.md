# 0006. The lock holds code writes and not the session

Context: the author's previous kit fired on the request "rewrite this letter", and so it stopped blocking at all. The first version of this lock did the same: it closed everything except `.md`, and a debt closed every command.

Decision: code is a list and not "everything else": code extensions, executable files, migrations and schemas, build and release settings. Texts, tables, documents and pictures outside the interface are always free. We let an unknown type through and say so in one line. A debt closes only code writes, a commit with that code and a push, and only for the session that made it. We do not hold the end of a turn.

## Rejected
- Closing everything except a list of texts: every unfamiliar file becomes a refusal, and the human turns the kit off.
- Closing every command while there is a debt: someone else's debt stops a session that is writing a letter.
- Only advising: then the promise "the agent writes no code before the gates" rests on obedience.

## Consequences
- A hidden code write does not stop the agent that very second: it learns about the debt but can still read and run commands. That code will not get into the history: the git hook and CI hold.
- Code in a `.txt` file gets through. CI catches it if the file is run or included.
- A failure of the hook itself does not close the session. The git hook and CI hold.
