# Brief for the reviewer

Fill it in and send it as one message, in the language of the project's documents.

```
You are accepting work that you did not write. Project: <path>. Don't change the code.

Read in this order: the acceptance skill, .df/06-spec.md (for a release .df/01-grill.md), INVARIANTS.md if it exists.
Open the code and the diff only after you have written down what you expect.

Run the app: <command>. Check what was touched: <command>.
Change and break things only in a copy: git worktree add <new folder>.
Don't touch other people's addresses, real data or external services.

Do the whole "Check" section. Write .df/10-review.md in the format from the
df-router skill, references/gates.md, section 10. Then run .df/df check 10 yourself.

Answer with: accepted or returned, the list of findings with scores, what you could not check.
```

Don't add "I'm almost sure it's fine", "pay attention to ..." or a retelling of your solution. The reviewer will follow your trail and see what you saw.

# Brief for the author who fixes it

```
Returned by .df/10-review.md, findings <numbers>.
For each one: a red test, then the fix, then every other place with the same mistake.
Don't add a new mechanism. If it can't be fixed without one, stop and say so.
Then .df/df check 9 and a new review.
```
