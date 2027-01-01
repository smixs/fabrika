# Checks: faster, and they catch more

Slow checks, bugs that get through green ones and useless tests are one hunt. Every step moves the same two numbers, and both are measured together:

- **time:** how long a person waits from a push to an answer;
- **breaks caught:** which deliberate mistakes in the code turn the checks red.

The order of the [hunt](../SKILL.md) stays. Here is what checks add to it.

## The order

1. **Breaks first.** Collect at least twenty: every rule in `INVARIANTS.md`, every promise in the README, every bug from the last month of `git log`. Keep them as a script that breaks one place in a copy, runs the checks and writes down the number of the break and the test that turned red. Freeze the list. No breaks, no deleting.
2. **A few more in secret.** Authors don't see the gaps in their own tests, so another agent makes five breaks of its own, runs them before and after, and tells you only the numbers of those you lost. At the end it shows all that got through, and each gets a test.
3. **Measure the time.** In the cloud take the last 50 runs, or as many as there are: waiting for a machine, install, build, tests, repeated runs, which job ends last, the sum of machine minutes. Everywhere: the time of every test, and how much of the slowest ones is preparation. People wait for the longest chain of steps and you pay for the sum of all of them, so write down both.
4. **Find the cause** in the table below and fix in this order: work done twice, work that could run side by side, checks that run at the wrong moment, tests that something cheaper can replace.
5. **After every edit write down the time and the numbers of the breaks caught.** What was caught before is caught after. The same count is not enough: one lost and one new is a lost one, bring the test back.
6. **Every break that slips through gets a test,** for the rule and not for this one case. Otherwise the checks became faster and no better.

**Red counts only when the right assertion failed.** Zero tests found and a broken import are red too, and they caught nothing. A break that is missing from the output wasn't run: that's not a pass either.

## Where the time goes

| You see | Look here first |
|---|---|
| jobs wait in a queue | runs of old commits that nobody cancelled, many tiny jobs |
| the first test starts after minutes | install, a repeated build, an image, a cache that never hits |
| one part ends long after the others | tests split by the number of files and not by their time, one giant file |
| slow tests with instant assertions | preparation: starting the app, a database from scratch, logging in |
| the processor is idle | real pauses and timers, polling, tests one after another |
| more parallel parts don't help | each of them prepares the same things again, or the slow job is a different one |
| many minutes in all, no slow job | one thing is built or tested in several jobs |

Start with the preparation that all tests share: one slow helper slows every file. Build expensive data once and give each test a cheap copy. Instead of a pause take a clock the test controls, or wait for the event itself. Tests written to run one after another share files and ports: separate them before you run them side by side.

**A cache** is checked twice. One commit, cold and warm: the same answer. Then change something it has to notice, a data file or a setting: the work that depends on it must run again, or an old result passes for a new one.

## What runs when

| Moment | What runs |
|---|---|
| while writing | format, types, the tests of the touched files |
| a push | all fast checks and the tests that use the changed code |
| before merging | every test the change can reach, on code already joined with the main branch. Money, access and stored data: everything |
| at night, and before a release on exactly the commit that goes out | everything, nothing skipped, nothing from a cache |

- A part of the tests is never plain "green": the answer says how many were chosen, how many ran and what was skipped. Zero is red, and so is a chosen test that didn't run.
- Choosing tests by imports misses files read from disk, templates, SQL and settings. For those, for the lock file, the build, the shared preparation and the checks' own settings run everything.
- Before you trust the choice, replay the old red runs: how many would it have caught? When the night run finds a bug, fix the choice too.
- On GitHub a required workflow skipped by a path filter waits forever and blocks the merge, and a job skipped by a condition counts as passed. So make one last job the required one: with `if: always()` it runs in any case and fails if one of the others failed, was cancelled or was skipped and shouldn't have been. A merge queue also needs the `merge_group` trigger.

## One owner for every behavior

Make a table. Rows: what the program promises, who may see what, past bugs. Columns: type or lint rule, unit test, database, screen. Mark who catches a break in this row.

- **An empty row** is a hole: add a test, even though it takes time.
- **Several marks:** the cheapest one that catches the real break is the owner. Cut the others down to what only they can prove: that the parts are connected, the real SQL, the real answer of an outside service.
- **Two marks on purpose:** money, access, personal data, loss of data.

Report every deleted test as a pair: this one goes, that one stays instead. First write down the condition each of them guards: two limits that look like twins are two tests. Then, in a copy without the first one, bring back every mistake it caught: the second must turn red in the same command that runs in the cloud. One got through: keep the part that caught it. Deleting may raise flags in `.df/df flags`: that's how it should be, the reviewer answers each.

Delete without regret what can't fail, what tests the framework, what repeats the implementation. But a test that has never failed is not a useless one.

**Better than a test** is a mistake that can't be written: a type of its own for every kind of id, a match that the compiler checks for gaps, a lint rule against a forbidden import, a constraint in the database. Put the old violations into a list with names that may only get shorter. It doesn't replace tests of the rules themselves, of access, and of two people acting at once.

## Red now and then

Such a test costs (how often it fails) × (how long a repeat takes): start with the most expensive one. Usual causes: real time and time zones, shared state, order, ports, random data, work that nobody waited for. Repeat the suite in random order with the seed written down and fix the cause. Only then decide whether to delete it: it often catches a real race, and an automatic retry hides it.

## Careful

The checks must not get weaker. Look for `|| true`, a pipe or a wrapper that swallows the exit code. `.df/df mutant ci src/calc.py "n > 0" "n >= 0" -- <the new check>` breaks one place and waits for an exit code that isn't zero. It doesn't say which test turned red, and without words it repeats only what the gates of a running work recorded. That's why your list lives in your own script.

## The prompts

Give the worker the one that matches the complaint, together with the order above.

Slow, by [Theo](https://x.com/theo/status/2136193768747589704), without the parts about his own project:

```text
I am tired of our CI being so slow. I know we can make it at least 2x faster. Aim for 4x.

Find places to break things up and parallelize.

Open PRs for the wins you find. Label each one "CI Win" at the top of the description, and clearly state the following near the top:

1. The immediate improvement, i.e. "2m31s -> 1m54s (x% reduction)"
2. Estimated time and cost savings over 30 days in the codebase
3. Risk associated with merging (high, medium or low)

Rank all the PRs you open in your response to me, sorted by size of win and risk (high win low risk at top).
```

Slow and bugs get through, author unknown:

```text
Make this repo's verification loop 10x faster while catching more real bugs. Measure a baseline first.

Cut tests that check implementation instead of behavior. Before deleting any, have a second agent try to prove it's needed.
Speed up what's left: caching, parallel runs, faster linters.
Write property tests for the rules that must never break, then run the app and click through the main user flows.
Break the code on purpose to prove the tests catch it.

Don't stop at small wins. Open a PR with before/after numbers, bugs found, and what you still couldn't verify.
```

Useless tests, by [Theo](https://x.com/theo/status/2136193767246094538). In a large suite three runs instead of ten are enough for a first look:

```text
The tests in this repo are slow, flaky and full of junk. I want a purge. I bet half of them could go and nobody would notice.

Get a baseline first: total test time, CI wall time and how often CI fails for no good reason. Run the full suite 10 times to catch the flakes.

After that, I want you to hunt through all the CI failures we've had in real PRs and my own agent use locally over the last 30 days. Find tests that actually caught mistakes or prevented regressions. Flag those as "good tests"

Then mark remaining tests as keep, trim or delete. Delete tests that can't fail, repeat what the types already prove, test the framework instead of our code or check that a removed feature is still gone (yes those really exist).

Don't come back until you have one PR with before and after numbers. If CI wall time didn't drop, find out what's holding it up and fix that too.
```

Retold from Gary Basin's [CI guide](https://gist.github.com/gbasin/14e1ca2d909ba4bfd388e09a7a9b11fe): both tables, one owner for every behavior, secret breaks, types instead of tests, the price of a test that is red now and then. Its second file has hints for Docker, databases, browsers and the common languages. Open it when the slow place is inside one of them.
