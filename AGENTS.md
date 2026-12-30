# Fabrika: a map for the agent

Fabrika is a Dark Factory made of runbooks, skills and hooks: agents write the code and prove that it works. The whole script is one file with no dependencies: Python 3.9 and git.

| You need | Where |
|---|---|
| the script: gates, hooks, git hooks, release | `bin/df` |
| the rules and what checks them | [INVARIANTS.md](INVARIANTS.md) |
| what the kit does not hold | [LIMITS.md](LIMITS.md) |
| decisions and what was rejected | `docs/adr/` |
| words | [GLOSSARY.md](GLOSSARY.md) |
| skills that go into a project | `skills/` |

- Tests: `python3 tests/run.py`, all of them in parallel; one group: `python3 tests/run.py test_lock.`.
- Deliberate breaks: `python3 -B tests/mutants.py R17`. A new rule comes together with its own break.
- Models: `specs/tla/`, run them in one thread.
- `bin/df` does not grow: anything new replaces something old.
- Everything is in English. Russian stays only in `README.ru.md`, the `*.ru.svg` pictures and the words the human may say in Russian.
