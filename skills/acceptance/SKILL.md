---
name: acceptance
description: >-
  Use when finished work has to be judged by somebody who did not write it: "review this work", "is it ready?", "can we merge?", "accept it", "прими работу", "проверь за другим агентом", "готово ли?", "можно вливать?", a reviewer subagent with a clean context, gate 10 and .df/10-review.md, deciding on red flags from .df/df flags. Do NOT use for checking your own code while writing it (tdd), for a quick read of a diff (code-review) or for watching a release (post-release).
license: MIT
---

# Acceptance

Trust comes from evidence given by someone who did not write the code, not from a report. Authors see what they meant to do, so they read their own mistakes as correct code.

If you wrote the code, hand the work over and give no hints. If you are the reviewer, start at "Check".

## Hand over

1. The candidate is frozen: everything is saved, `.df/df check 9` has passed, and the code doesn't change until the verdict.
2. Reviewers from strongest to weakest: a model from another family; the same model in a new session; a subagent with a clean context. If the author and the reviewer run in the same program, the script marks the review as weak, «Приёмка слабая». They share blind spots, and the human should know that.
3. Take the brief from [brief.md](references/brief.md). It holds neither the author's reasoning nor your opinion.
4. Tell the subagent to write `.df/10-review.md` and run `.df/df check 10` in person: the script takes who accepted from the hook, not from the text.

## Check

The order matters. Expectations first, code second: if you see the code first, you start to expect what it does.

1. Read `.df/06-spec.md` and `INVARIANTS.md`. A release (`feature`) may not have them; then everything is in `.df/01-grill.md`. Write down what the human will see and what has to happen on failure.
2. Run the real app and walk through every item. The author's tests show only what the author thought of.
3. Break it: empty, zero, negative, too long, twice in a row, two people at once, the connection lost halfway, someone else's id in the address.
4. Now read the change and everyone who uses this code: `.df/08-radius.md` and a search by name. Whom did the author forget? If there is no radius file, search by name on your own.
5. `.df/df flags`. Every flag gets an answer: "legitimate, because ..." or a return. A check was weakened to make it green? Return it.
6. See which changed lines no test executed. This is a hint where to look, not a reason to return the work.

| Project | Uncovered lines |
|---|---|
| Python | `python3 -m coverage run -m unittest`, then `python3 -m coverage report -m` |
| Node | `node --test --experimental-test-coverage` |

If there is no coverage tool, skip the step and say so. Don't install one for the sake of a review.

Run the checks of the code that was touched. The full suite on every round isn't needed: it talks about old code and eats time.

## A finding

A finding is something you can repeat: what went in, what came out, what was promised, the file and the line. "I would have done it differently" with no broken promise is not a finding.

Money, access and data: the score is the impact, and rarity doesn't lower it. Everything else: the score is (likelihood + impact) / 2, both from 1 to 10. Likelihood: 2 needs a rare coincidence, 5 happens within a month, 9 happens to everyone. Impact: 2 is ugly, 5 costs a person time, 9 costs them money or data.

| Score | Decision |
|---|---|
| above 5 | return it to the author, who writes a red test first and then fixes |
| 5 and below | stays in the file as a line and doesn't hold the work |

Always return these and score them 6 or more, even if the formula gives less: lost data or money, someone else's access, a broken main path, "it was saved but the person saw an error or nothing", "it silently chose one of two contradictory values".

Returning: send all findings in one message, not one by one. The author fixes every place with the same mistake, not only the one you named. On the second round read only what changed and repeat your scenarios. A third round means the idea is broken, not the code: send the work back to the spec.

## Not evidence

- "Tests are green" without the command and its output.
- A check of another version of the code: there were edits after it.
- Calling a function instead of the real app.
- A comment "there is no race here" instead of a model or a test.
- The author's report, however detailed.

## The lesson

One question for every kind of bug you caught: what will catch it next time without a human? Take the strongest thing possible: a type that makes the wrong code fail to build; a lint rule; a test; a line in `INVARIANTS.md`. Text in the instructions comes last, because it is forgotten first. If earlier reviews (`.df/archive/*/10-review.md`) already had this kind of bug, the `learn` skill takes it from here.

## Pitfalls

- The subagent wrote the verdict, but the author ran `check 10`. The script refused, because the author is not the reviewer. Instead: whoever reviewed runs the check.
- I read the code, agreed with it and ran nothing. Instead: step 2 before step 4.
- I returned the work because of a variable name. Instead: a score below 5, a line in the file.
- I found one bug and stopped. Instead: go to the end of the list and return everything at once.
- I fixed the finding myself. Now I am an author, and someone else has to review.

Based on another author's skill under the MIT license, credited in the `LICENSE` file.
