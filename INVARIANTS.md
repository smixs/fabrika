# Rules

| # | Rule | Trait | Check | If broken |
|---|---|---|---|---|
| R1 | Code is accepted only if the gates were open at the start of the call that wrote it | states | `Lock!CodeOnlyWhenOpen` | the agent wrote code without asking anything |
| R2 | While a session has a debt, its new code writes, commits with that code and pushes do not go through | states | `Lock!DebtStopsCode` | the agent “did not notice” the refusal and keeps saving |
| R3 | An accepted file changed: the gates are closed | states | `Lock!StaleIsClosed` | one idea was accepted, another was built |
| R4 | A trait appeared in the code of a new project or a data migration: the gates are closed until it is accounted for | states, money | `Lock!TraitCloses` | a “small edit” touched money without a model |
| R5 | A skip happens only with the human's words | access rights | `Lock!SkipNeedsHuman` | the agent gave itself permission |
| R6 | Nobody skips money, access, personal data or a release | money, access rights | `Lock!CriticalNeverSkipped` | a double charge “by request” |
| R7 | One agent holds a task | two writers | `Trail!OneOwner` | two agents edit the same thing |
| R8 | A write to a file held by someone else is not accepted | two writers | `Trail!OnlyOwnerWrites` | an agent that woke up overwrote someone else's work |
| R9 | An unanswered note stays visible to its addressee even if the call was lost | queue | `Trail!UnansweredVisible` | one agent waits forever, the other does not know |
| R10 | Gates do not pass while a question has no answer | states | `Trail!NoPassWithQuestion` | the work was handed in with a question hanging |
| R11 | A dead owner does not lock the task | two writers | `Trail!DeadCanBeReplaced` | the task stands still until the human notices |
| R12 | A session that writes no code never gets a refusal | states | `Lock!PeaceNeverRefused` | the human asked to rewrite a letter and the kit closed everything |
| R13 | Whoever wrote the code does not accept it. If a subagent wrote it, its session counts as an author too. A fresh subagent may accept, marked “weak review”. When work with gates begins, the author of the ordinary changes stays an author | none | `python3 tests/mutants.py R` | the author agreed with themselves |
| R14 | Only accepted code can be released, and only on a clear word from the human in this work, if it is the last thing they wrote. The gates are checked again before the release. If the version does not match, the script rolls back by itself. The human may skip the review of work without money, access and personal data, and then the release itself says so | none | `python3 tests/mutants.py S11` | people are using something other than what was checked |
| R15 | A break made to test the tests always restores the file and never overwrites someone else's edit | none | `python3 tests/mutants.py B` | a deliberate error stayed in the project |
| R17 | Code about money, access and personal data does not get into a commit, out with an ordinary push or through CI until someone other than the author accepts exactly this content. The `init` command does not lift this | money, access rights, personal data | `python3 tests/mutants.py R17` | refunds are broken and the human was told “done” |
| R18 | The hook checks every project a command enters or names by path | two writers | `python3 tests/mutants.py R18` | an agent writes into a neighbouring folder past closed gates |
| R16 | A red flag locks nothing, but the work is not accepted without the reviewer's answer to it. A weaker check is a flag, and so is a code file over 600 lines that is new or grew. A file that shrinks or keeps its length raises none | none | `python3 tests/mutants.py F` | a check was weakened, or one file grew to twelve thousand lines in small steps, and nobody noticed |
| R19 | In an agent's program without hooks, the commit, CI and the release hold the line. There we accept the human's word only from their terminal and mark the review “weak”: the script does not know the author | access rights | `python3 tests/mutants.py R19` | an agent from an unknown program allowed itself to release |
| R20 | Gate papers and the human's words are accepted in Russian and in English alike: the language causes neither a refusal nor a concession | none | `python3 tests/mutants.py R20` | an English-speaking human got stuck at the gates, or “not fixed” passed for “fixed” |
| R21 | In Antigravity the hooks hold the same rules as in Claude Code and Codex. The human's word still comes only from their terminal: the program's log does not say whether a human or a script wrote the message | states, access rights | `python3 tests/mutants.py A` | the lock guarded one agent's program and not the one next to it |

Assumptions: one machine, the clock moves forward, the program calls the hook for every tool, and sessions in one working copy do not write the same file at the same instant.
Outside the model: files forged past the hook, CI catches that. `LIMITS.md` lists what we do not hold.
