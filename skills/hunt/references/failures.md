# Failures and repetition

## bugs

Fix the kind of bug, not the case. By [Lauren Tan](https://youtu.be/9QQpiqUG7HU?t=224), [joshuamck](https://x.com/joshuamck/status/2136844300650762597), [Steve Ruiz](https://aiforui.dev/prompts):

```text
Turn every bug we've ever fixed into a property test.

Find all the recent bug fixes and fix all the same class of bug in a batch, and then find ways to turn that so incremental work into a generalized inability to make that same sort of error.

Look at the last week of bugfixes. If we were to start this project over from scratch, what architecture decisions or feature adjustments would totally obviate those problems?
```

1. Take a month of fixes from `git log` and sort them by kind. Start with the kind that came back most often.
2. Find the other places with the same mistake.
3. Close the kind with the strongest means possible: a type that makes the wrong code fail to build; a lint rule; a property test (`property-based-testing`).
4. A numbered rule in `INVARIANTS.md` and a break that it catches.

The answer to the third prompt is a record in `docs/adr/`, not a reason to rewrite everything.

## chaos

How the app behaves when everything around it breaks. The idea is by [MartinHN](https://x.com/MartinHN/status/2136549155132821659).

Only on a copy: its own database, its own keys, no real emails and no real money. You need a log, otherwise you won't see what was lost.

| I break | I look at |
|---|---|
| the connection drops in the middle of a request | it was saved whole or not at all |
| a neighboring service is silent for a minute | the person sees an error, not endless loading |
| a neighboring service sent garbage | the garbage didn't get into the database |
| the process is killed while writing | the data is intact after a restart |
| the request is repeated | no second order appeared |
| the disk is full, the clock is shifted | a clear refusal |

Five times per row: a rare race doesn't show the first time. A loss or a duplicate is a finding even if it happened once. Don't blame the load until you have found the cause.

## states

Sets of flags that change together. By [Steve Ruiz](https://aiforui.dev/prompts):

```text
Find all implicit state machines in my app.
```

The second half of the same hunt, by [Lauren Tan](https://aiforui.dev/prompts): the rules everything rests on that nobody wrote down.

```text
find all implicit invariants, formally prove them or find counterexamples
```

A rule you find gets a number in `INVARIANTS.md`, a counterexample becomes a red test.

1. Look for the fields `isX`, `hasY`, `status` that are set in one place and checked in three.
2. Write down which combinations are possible and which make no sense: "loading" and "error" at once.
3. If the rule isn't obvious, have the human confirm it in words. A model copied from the code makes its bug permanent.
4. A TLA+ model (`create-formal-verification-skill`): the correct one is green, the break is red.
5. One state field in the code instead of the flags.

A form with two independent flags is not a finding.

## evals

The agent's failures become a check. By [Theo](https://x.com/theo/status/2136193760891724100), shortened:

```text
I want you to go through my entire history, take all the failure cases you see popping up regularly, and help me turn them into an eval we can use to improve the quality of the tooling inside of this project. Ideally, we should be able to recreate the specific failure points our agents ran into with everything from the skills to the tools to the system prompt all included in a simple to edit and modify test environment.

Once you have stripped these use cases out and turned them into an eval, confirm that they still fail the way they did in my real-world usage. Once you have succeeded in this, I want to make them better.
```

A smaller model, [same author](https://youtu.be/vndWIXZtD1A?t=2149):

```text
I want you to go through my history of things I requested high xhigh and max to do. Turn those into evals, and then see where low and medium could actually have completed the work without a meaningful regression in the quality of the output. Create at least 10 evals like this and help me build a better internal barometer for when I should switch to a lower reasoning level.
```

Compress, when everything already passes:

```text
okay, now that we have a perfect score, trim down the context to be as little as possible without compromising on our perfect score.
```

1. **Turn a failure into a case.** A folder `evals/<name>/`: what was given, what is expected, the command that judges. First it has to fail the same way as in real life, otherwise it catches nothing.
2. **Fix** the skill, the rule or the tool. Run all the cases and not just one: fixing one easily breaks another.
3. **A smaller model.** Ten real tasks, the same checks, a smaller model or a lower reasoning level. Write down the kinds of work where there is no difference.
4. **Compress.** Only when everything passes: remove the lines of the rules one by one and watch the score.

Three runs per case: one lucky answer from a model means nothing.
