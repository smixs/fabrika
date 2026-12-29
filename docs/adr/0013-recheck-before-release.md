# 0013. The gates are checked again before a release

A reviewer showed nine ways to release something other than what was accepted: the review command is different now, a check has failed since, a red flag appeared, a question was asked. The cause is the same: the release trusted a record that said "passed".

Decision: `df ship` runs gates 1-10 itself on what lies in the folder now, and only then looks for the human's permission. A failure of any check removes the earlier mark.

Permission is a clear command, such as "ship it" or "release it", and it is the last thing the human wrote in this working copy. If they wrote anything after it, we ask again. If they said it before the review accepted this very code, we ask again too: they have not yet seen what is being released. If the human skipped the review, the word must come after gate 9 for the same code; if they skipped that one too, after the last commit. If the code was edited, we ask again. A repeated review of the same code does not cancel the word. We check before and after running the gates: the human could change their mind while it ran.

A rollback counts when the version being removed has disappeared from the answer and the previous one has appeared.

## Rejected
- Listing everything the mark depends on and comparing fingerprints: the list turned out incomplete every time.
- Trusting the exit code of the rollback command: an empty command also exits with zero.
- Working out from the words whether the human withdrew the permission: in ten minutes the reviewer found "don't", "changed my mind" and "release only tomorrow", and the list of such words has no end.
- Forbidding the human to skip the review of work without money, access and personal data: they are the owner, and the release will say so.

## Consequences
- A release takes longer by the time of the commands from "Done when".
- If the human says thank you after the permission, they are asked once more. One extra word is cheaper than one extra release.
- The author accepts a script "for myself" without red flags, money, access and personal data on their own: nobody promised a second pair of eyes there.
- If the hosting answers without a version number, the release will not pass: the number has to be in the answer.
