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

## Developing skills locally

Install live development links from your local Codex skills directory to this checkout:

```bash
python3 scripts/sync_skills.py --link-local ~/.codex/skills
```

Edits through either `skills/` or the local links change the same files immediately. Keep the checkout at its current path while using the links. New skills become available in Codex on the next turn. Existing local directories and unrelated links are preserved and reported as conflicts. This development helper is separate from `devloop skills install`, which installs portable copies into a workspace.

After editing a skill, run `make sync-skills` to refresh the packaged copies, then `make validate`. The repository instructions require this for future agent edits; validation checks that packaged and canonical Markdown match. To remove a development installation, remove only its local symlink; the canonical source stays in this checkout.
