# Needless and broken

## slop

Junk and green checks that can't fail. By [Theo](https://x.com/theo/status/2136193762397438207):

```text
I'm sending you deep on a SLOP AUDIT. Use a workflow with tons of subagents. Leave no stone unturned.

1. Search the web for real examples of the junk LLMs add to codebases and turn them into a catalog: tests that can't fail, wrappers that do nothing, comments that repeat the code, "legacy" support nobody needs, handling for cases that can't happen, the same logic written three times.
2. Read every source and test file in full against that catalog. No sampling.
3. Give every finding to a second agent whose job is to prove the code is needed. Imports aren't the only callers. Check config, entry points, build scripts, dynamic loading and anything other people install or fork.
4. Merge duplicates so each line is only counted once.

Don't change any code yet. Come back with the types of slop, where they are, how many lines can go, how risky each group is and any real bugs you found along the way.
```

The second half, by [akt199009](https://x.com/akt199009/status/2136326498420462002):

```text
Find every place in this repo where a test, build or lint can fail but still exit 0. Check package scripts, CI, Makefiles and hooks for pipes without pipefail, || true, continue-on-error and skipped tests. Prove each one in a scratch copy by breaking something and showing the exit code. List file, line and fix. Don't change anything until I say so.
```

The report comes first, the edits after the human's word, one group per PR.

## simplify

To halve the code in one place and not in the whole project, put a folder instead of `<folder>` (the authors mean the whole project). By [Boris Cherny, Lauren Tan](https://youtu.be/9QQpiqUG7HU) and [DHH](https://aiforui.dev/prompts):

```text
Knowing everything you know now, scrap this and implement the elegant solution.
Delete half the code in <folder> without breaking anything.
could this be simpler?
```

- Record the program's answers on real data before the edit and compare after. If this place has no tests, write one first.
- Fewer lines doesn't mean lines glued together. Count concepts, files and dependencies.
- If behavior changed even in one place, that is a separate item and the human's word.

## tests

By [Theo](https://x.com/theo/status/2136193767246094538):

```text
The tests in this repo are slow, flaky and full of junk. I want a purge. I bet half of them could go and nobody would notice.

Get a baseline first: total test time, CI wall time and how often CI fails for no good reason. Run the full suite 10 times to catch the flakes.

After that, I want you to hunt through all the CI failures we've had in real PRs and my own agent use locally over the last 30 days. Find tests that actually caught mistakes or prevented regressions. Flag those as "good tests"

Then mark remaining tests as keep, trim or delete. Delete tests that can't fail, repeat what the types already prove, test the framework instead of our code or check that a removed feature is still gone (yes those really exist).

Don't come back until you have one PR with before and after numbers. If CI wall time didn't drop, find out what's holding it up and fix that too.
```

- For a large suite three runs are enough.
- Before you delete a test, break the code it guards. If only this test turns red, keep it.
- Fix a flaky test first. It often catches a real race.
- Deleting tests raises flags in `.df/df flags`. That's how it should be: the reviewer answers each one.

## broken

A new model or a big update is out. By [Alex Albert](https://aiforui.dev/prompts):

```text
Read this entire project and find everything that's broken, inconsistent, inefficient, or no longer needed. Fix what you're sure about and list the rest for me to review.
```

"Sure" means there is a test that was red before the fix. The rest goes into a list with the risk.

## stale

PRs and issues have piled up. By [Theo](https://x.com/theo/status/2136193765660610755), shortened:

```text
This repo has too many PRs and open issues right now. Help me close as many as possible without losing anything important. Review every issue and PR currently open in this repo. Every single one. Make sure each reviewer reads the whole pr/issue, checks it against the current code, recent commits and past closed items. Close it if it's fixed, a duplicate, stale, out of scope or too small to matter. Lean toward closing. We can always reopen.
```

Nothing gets closed until the human has answered:

1. Read each one in full and compare it with the current code: fixed, duplicate, outdated, off topic.
2. Don't touch anything a person wrote in during the last seven days.
3. Show the numbers, twenty examples including the most disputable ones, and three sample comments. Wait for the word.
4. Check once more before closing. The comment gives the reason and "if we got it wrong, we'll reopen".

## context

The rules have grown and the agent skips them. By [Lauren Tan](https://youtu.be/9QQpiqUG7HU?t=271):

```text
Audit all unstructured agent-facing text in this repo. And replace as much of it as possible with executable code, types, lints, and tests, and prove empirically what text actually earns its spot in the context window.
```

The `ax` skill leads it. A rule that a machine can check becomes a check with a clear refusal text. Remove a line only after an experiment: the same task for a fresh agent with it and without it. The human confirms new lines.
