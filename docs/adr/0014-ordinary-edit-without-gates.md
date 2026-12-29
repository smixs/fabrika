# 0014. An ordinary change goes without gates, critical code waits for one review

The stage 3 exam: on three small tasks the kit gave no better result, and it worked 10.6 times longer than a bare agent. More than half the time went into documents and into questions that the request had already answered.

Decision: the kit is installed and no work is started, so the code is open, and the agent writes the edit together with a test. The script watches from the side and speaks once: the tests got weaker, the edit is over 200 lines. A key does not get into a commit.

Critical code is money, access and personal data. You can write it, but you cannot save it in git until a fresh agent that did not write it accepts it. The review is tied to the content of the files: change a file and you need a new one. CI checks the same thing.

We look for critical code in the whole changed function and not in a single line. The human can name critical and non-critical files in `.df/critical.txt`; the agent cannot touch that file.

The `init` command with a type starts the gates: `new` and `data` in full, `feature` for a release. A release counts from the previous one, and the first from the installation of the kit, so the accumulated edits get reviewed.

The hook checks every project a command enters or names by path, and not only the one where the session is open.

## Rejected
- The types `bug`, `ui` and `script` with a short file: they took 2-4 minutes instead of 25 seconds, and the edit came out the same.
- All the gates for money: on a training cash register three runs out of five passed both required cases, against two out of three with a single review and a refined scale. There is no visible difference, and it takes 3-6 times longer.
- Asking for a review without requiring it: the agent can stay silent and the human will not know.
- Looking for money only in the changed lines: a multiplier changed inside `payment()`, the line has no such word, and the edit went unnoticed.
- Treating the whole file as critical if the word appears in it: in an ordinary shop that would close almost everything.

## Consequences
- The review has to happen, but the script does not measure its quality: one review out of three missed the receipt lost when printing failed.
- Big work can be done as ordinary changes. The lock does not hold that; `df ship` will not release it without a review.
- The hook does not see a path to another project hidden inside a script. That project's git hook and CI remain.
- The kit promises protection and not better code.
