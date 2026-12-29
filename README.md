<p align="center"><img src="docs/media/hero.en.svg" width="100%" alt="Fabrika, a Dark Factory: a trust system for coding agents. An agent writes the code, a model, tests and a review prove that it works, and the code reaches users"></p>

<p align="center"><b>English</b> · <a href="README.ru.md">Русский</a></p>

**Fabrika is a Dark Factory: a trust system for coding agents.** Agents write the code and prove that it works. You set the task and decide when to ship.

The factory is made of runbooks, skills and hooks. It lives in your repository and works everywhere: Claude Code, Codex, bb, Orca, Herdr, Rex.

**[Where to start](#where-to-start)**: say "fabrika" to your agent.

## How trust is built

<img src="docs/media/flow.en.svg" width="100%" alt="You set the task, an agent writes code with tests, the factory breaks the code on purpose, a second agent reviews the work, you say ship it, a repeated mistake becomes a check">

| The agent says | The factory checks |
|---|---|
| "I understand the task" | writes down your answers and unlocks the code only after them |
| "The logic is right" | walks through every state of a TLA+ model |
| "The tests are green" | breaks the code on purpose and expects the test to turn red |
| "I checked everything" | calls a second agent, who tries to break the program |
| "You approved it" | looks for your words in the chat |
| "It is live" | asks the server for its version and rolls back a broken release |
| "I will not do it again" | turns a repeated mistake into a check that catches it |

What the factory cannot catch is listed in [LIMITS.md](LIMITS.md).

A new product goes through the whole line. A small fix goes straight to code, with a test. A second agent always reviews code about money, access and personal data.

## Twelve steps

<img src="docs/media/gates.en.svg" width="100%" alt="Questions, context, TLA+ model, hosting, mockup, spec, tasks, blast radius, code, review, release, watch">

## What it is made of

- **[Runbooks](skills/df-router/references/gates.md)** lead the agent from the first questions to watching the release.
- **[64 skills](skills)** teach it to design, write, debug, draw screens and ship.
- **[Hunts](skills/hunt/SKILL.md)** speed up and polish what already works. There are 16 of them, built on prompts by Theo, Tobi Lütke, DHH and Emil Kowalski: the agent measures, fixes one thing at a time and measures again.
- **[Hooks](bin/df)** check every step. They are one Python file.

## Works everywhere

<img src="docs/media/harness.en.svg" width="100%" alt="Claude Code, Codex, bb, Orca, Herdr, Rex and your own agent work on the same factory">

## Start

```sh
git clone https://github.com/smixs/fabrika.git ~/fabrika
cd my-project && python3 ~/fabrika/bin/df init
```

Restart Claude Code. In Codex, open `/hooks` and approve the hooks.

On Windows you need Python and [Git for Windows](https://gitforwindows.org). Run the commands in Git Bash and write `python` instead of `python3`, and `python .df/df` instead of `.df/df`.

## Where to start

Say **"fabrika"** to your agent and ask for one of three things:

> Fabrika, explain in simple words how you work.

> Fabrika, look at my project and tell me how to fit you into it.

> Fabrika, let's start from scratch: I want an app for booking a doctor.

From there the factory leads: it asks questions, picks the skills and shows the proof. You don't have to remember commands or skills. Write in English, Russian or any other language, and it answers in yours.

| You can also say | What the factory does |
|---|---|
| "Polish it like fabrika" | measures, fixes one thing at a time and shows the numbers before and after |
| "Fabrika, why is it so slow?" | finds where the time goes and speeds it up |
| "Fabrika" | says which step the project is on and what to do next |

`.df/df status` shows the current step. `python3 ~/fabrika/bin/df update` updates the factory, `.df/df uninstall` removes it.

## Author

Sergey Shima. The full scheme of the big factory is in the talk [Dark Factory: the whole scheme, all the secrets of AI SDLC](https://youtu.be/HZXkTetyarU) (in Russian).

## Contributors

- [@eseninik](https://github.com/eseninik): the search for replaced functions no longer hangs ([#1](https://github.com/smixs/fabrika/pull/1))
- [@IbrohimBahodirov](https://github.com/IbrohimBahodirov): the factory runs on native Windows ([#2](https://github.com/smixs/fabrika/pull/2))

Send a pull request: once it is merged, your name goes here.

## License

[Apache 2.0](LICENSE), with the author named in [NOTICE](NOTICE). Skills by other authors and their licenses are in [LICENSES.md](LICENSES.md).
