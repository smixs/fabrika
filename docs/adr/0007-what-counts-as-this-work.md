# 0007. What counts as a change of this work

The script takes the traits and the size of the work from the changed code. The very first run on the kit itself showed three false alarms: six thousand old files outside git were counted as new work, a file without an extension could not be named as the cause of a bug, and the word "payment" a thousand lines away from the error called for a model.

Decision: a file that lay outside git at `init` and has not changed since does not belong to the work. The cause of a bug is named as `file:line`, and we look for traits in the 40 lines around it; without a line number we look at the whole file.

## Rejected
- Trusting the ignore rules in `.git/info/exclude`: anyone can write them without a trace, and one line would hide the code.
- Looking only at the changed lines of a bug: before the fix there are none, and the trap with money would open after the code was written.

## Consequences
- The line number may be wrong, so the traits of the edit itself are counted separately and close the gates again.
- The snapshot of old files lies in the state of the working copy. The server does not have it, and it does not have those files either.
