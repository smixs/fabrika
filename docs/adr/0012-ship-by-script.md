# 0012. The script releases, not the agent

A release cannot be undone for the people who already use the app, so gate 11 does not check a story about the release, it makes the release. `df ship` makes sure that gates 1-10 are passed and that the human wrote it is time to release. It runs the command from `DEPLOY.md` with the variable `DF_VERSION`, waits for an answer at the check address and compares the version in it. If there is no answer or the version is different, it runs the rollback command at once and checks that the previous version answers again.

## Rejected
- Forbidding the agent the release command in the hook: every hosting has its own, and one line gets around a ban on the text of a command. A release past the script simply does not pass gate 11.
- Trusting the exit code of the release command: it is green even when the old version answers.

## Consequences
- The app must show its version at the check address: the script passes it in `DF_VERSION`.
- If only a command can check it (a bot, a background job), a command goes in place of the address, and its output is read the same way.
- A rollback brings back the code and not the data: data needs a backup, and gate 4 rehearses restoring it.
