# 0011. The hook decides who accepted the work, not a signature in a file

The author does not accept their own work. A signature in a file is easy to forge, so the script takes the reviewer from the hook's record: which session or which subagent has just run `.df/df check 10`. It knows the authors the same way: these are the ones whose calls changed the code in this work.

Decision: the reviewer must not be on the list of authors. A main session whose subagent wrote the code is an author too. The same program as the author's gives the mark "weak review", and the gate still opens: the human may have only one subscription. The script runs the commands from "Done when" itself at the moment of the review and does not trust a retelling.

## Rejected
- Requiring another company's model: with one subscription the work would stop forever.
- Trusting the DF_AGENT variable at the review: the agent sets it itself in one line.

## Consequences
- The author can start a reviewer with a ready answer in the assignment. The script does not see that, so it counts the red flags, the breaks and the commands itself.
- Accepted content is remembered file by file: an edit after the review closes gates 9 and 10 again, and CI compares every changed file.
