# DevLoop

Harness-agnostic, local-first software development orchestration. Experimental foundation; not a complete MVP yet.

## Quick start

Requires Python 3.11+, Git, Codex CLI and Ollama for the local profile.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp devloop.example.toml devloop.toml
make validate
devloop doctor
devloop exec --agent implementer --prompt "Explain this repository without changing files."
```

Run from a trusted Git workspace. Read-only is the default. Use --write only in a dedicated worktree when you explicitly want changes. Doctor checks executable availability and basic configuration, not authentication, model availability or actual inference. Verify Codex CLI flags and model identifiers on your installation. Agent output may contain sensitive information; do not publish it. The foundation does not automatically commit, push, create PRs, retry, approve or route failures. It is not an unattended execution service.

## Architecture

- [MVP backlog](docs/mvp-backlog.md)
- [ADR 0001: Harness abstraction](docs/decisions/0001-harness-agnostic.md)
- [Demo skill](skills/devloop-demo/SKILL.md)
- [Demo privacy policy](skills/devloop-demo/references/demoignore.md)

## Status

Initial CLI, registry and Codex adapter with mocked unit tests. Skills installation, workflow orchestration, state, fallback, capture/rendering, notifications and additional harnesses are pending. Real Codex/Ollama smoke tests must run on a configured machine.
