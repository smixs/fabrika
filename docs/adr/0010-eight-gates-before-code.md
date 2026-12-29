# 0010. The code is closed until gate 8, small work needs one file

The plan keeps the code closed until eight gates are passed. For a new project these are eight different decisions; for a small bug eight files would be a punishment.

Decision: for a bug, a screen or a script, the spec, the tasks and the radius live in the file of gate 1: "Done when", "Affected places". They pass together with it, in one check. An edit over 200 lines becomes a feature and gets separate files; the script warns in advance that the limit is near.

A refusal names the short way and the time first, and about a skip it says that only the human can decide. The ready-made skip phrase is gone from the refusal: the agent repeated it to the human, and the gates turned into an "ok" button.

## Rejected
- Separate empty files for small work: they would be filled with the same words.
- File templates from the script: the format is needed once and lives in the skill's reference, while in the script it would take a hundred lines.

## Consequences
- We recognize a screen by the title of the work, the "What we build" section and the markup in the code. If nobody named it at once, gate 5 closes when the markup appears.
- An agent without the skill does not see the file format, so every check says what is missing.
