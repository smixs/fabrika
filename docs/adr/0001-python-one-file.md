# 0001. The script is Python 3.9+, one file, kept in the project as `.df/df`

Context: we need one file without dependencies for macOS, Linux and Windows WSL. The hooks call it for every tool call, and so do the git hook and CI.

Decision: Python 3.9+, the standard library only. On macOS git comes together with Python (Command Line Tools), Linux and WSL almost always have Python 3, and GitHub machines have it ready. One copy lies in the project (`.df/df`), the second in the shared git folder (`.git/df/df`): if the first is deleted, the hook still works.

## Rejected
- Node: Claude Code and Codex now install as a single binary, so the human may not have Node.
- Bash: parsing JSON without `jq` is unreliable, and `jq` is a dependency.
- Go or Rust: four builds for different machines, and the human cannot read what guards their door.

## Consequences
- About 40 ms to start on every tool call.
- Native Windows runs the same file. There the hooks take `python` if `python3` is the stub of the Store, and the commands from the papers go to the `sh` of Git for Windows.
- `df` is already a system command, so we call the script by its full path: `.df/df status`.
