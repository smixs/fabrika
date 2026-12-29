# 0009. We make a break right in the working folder

To learn whether a test holds a rule, you break the code in one place and see whether the check turns red. The script changes the file in place, runs the command and restores the previous content.

Decision: the previous content first goes into the git storage, and a record of the break goes into the state of the working copy. If the process is killed, the next call of the script or the hook restores the file. If someone wrote on top of the break, their edit stays, and the log says where the previous text is. While a break is running, the comparison treats the broken file as the previous one, and nobody gets a debt.

## Rejected
- A separate working copy: it has no installed dependencies, and for a Node project that means minutes and gigabytes.
- A generator of thousands of breaks: it is expensive, a project has about ten rules, and one precise break per rule is enough.

## Consequences
- The file's modification time changes together with the content and is restored too, otherwise Python would take the old compiled file.
- While a break is running, a neighbouring session will read the broken file. It lasts seconds, and a working copy runs one break at a time.
