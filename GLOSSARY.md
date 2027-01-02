# Glossary

| Word | What it means |
|---|---|
| Gate | A check you cannot move on without. There are 12. |
| Lock | The product code is closed until the gates before the code are passed. |
| Ordinary change | A clear change without `init` and without money, access or personal data: code and a test at once, no gates. |
| Work | A project, a data migration, money or a release: from `init` to the release. |
| Trait | A word or a construct that calls for a model: money, access, a webhook, a queue. |
| Debt | Code changed while the gates were closed. The only way on is to undo it. |
| Word | A message from the human, recorded by the hook, with a number. |
| Trail | The agents' log in the shared git folder. |
| Claim | “I am doing this task and these files now”, valid for a limited time. |
| Call | A message to another agent. It can get lost. |
| Break | A deliberate error in one place of the code. The tests must notice it, then the file is restored. |
| Flag | There are fewer checks, they got weaker, or a code file over 600 lines is new or grew. A question to the reviewer, not a ban. |
| Reviewer | An agent that did not write this code. |
| Release | A version that `df ship` put live: its number, the previous number, whose word it was. |
| Threshold | The number after which we roll back. Written down before the release. |
