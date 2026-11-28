# DevLoop

Local-first AI software development. Plan, approve, implement, validate and review changes using your preferred models, with configurable cloud fallback.

**Early preview:** Codex execution is supported; additional harnesses, automated demos and mobile notifications are in development.

## Quick start

Requirements: Python 3.11+, Git, Codex CLI and Ollama for local inference.

```bash
git clone https://github.com/marcdacz/devloop.git
cd devloop
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp devloop.example.toml devloop.toml
devloop doctor
```

Edit `devloop.toml` to select available models. From a trusted Git workspace, use the configuration for that project.

```bash
devloop skills install
devloop exec --agent implementer --prompt "Explain this repository"
```

Execution is read-only by default. Use `--write` only in a trusted, dedicated worktree.

## Development workflow

```bash
devloop plan 142 --request "Add a search feature"
devloop status 142
devloop approve 142 --revision <plan-hash>
devloop run 142
devloop status 142
```

Inspect the plan before approving, and review the evidence before accepting changes. Cloud fallback is opt-in. No automatic commits, pushes or merges.

Run `devloop --help` to explore commands, or `make validate` to run the tests.
