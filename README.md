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

## Learn from recent chats

Use `$devloop-retro` to review recent development chats, identify recurring corrections and propose concrete workflow improvements. It recommends changes first and applies only the scope you approve. For example:

```text
$devloop-retro Review recent Pixierge chats and recommend improvements.
```

The canonical skill is `skills/devloop-retro/`. It is included in packaged workspace installs and the local development link sync above, alongside the other DevLoop skills. Portable installs include its UI metadata. It is an on-demand retrospective skill; adding it does not schedule reviews or add another agent to the implementation pipeline.

## Explicit model and reasoning settings

Agent configuration accepts optional `reasoning_effort` (`low`, `medium`, `high`, `xhigh`, `max`, `ultra`); the selected model must support the level. Codex receives an explicit `model_reasoning_effort` override when configured. Omission preserves existing behavior. Invalid values fail before inference. Workflow evidence includes requested model and effort.

`profiles/pixierge.toml` implements the approved Pixierge routing trial. From the Pixierge workspace, inspect a role without calling a model:

```sh
devloop --config /path/to/devloop/profiles/pixierge.toml exec --agent implementer --prompt "Your bounded task" --dry-run
```

Remove `--dry-run` only to execute; add `--write` only for authorised changes. Available roles are `planner`, `contract_planner`, `implementer`, `visual`, `reviewer`, `routine` and `retro`. `plan` uses the planner; the existing approved `run` pipeline uses implementer then reviewer. Other roles are explicit `exec --agent` selections; there is no automatic task classifier or visual-tool provisioning. Validation runs the configured local command. The trial has one implementation attempt and no automatic fallback.

This pins launch requests, not an immutable account policy: another config or a direct Codex launch can override it. Desktop chats still require the matching model picker or explicit model/effort when created. Project defaults do not replace those checks. No paid model call is required for dry-run verification.

All six synced skills check the current task/project model assignment; syncing instructions cannot switch the active desktop model. The Pixierge `retro` role requests Sol low for analysis/recommendations; approved fixes use their appropriate implementation, visual or detailed-contract role. Recheck the active model at that phase boundary. Existing validation/capture scripts run locally without model inference for execution.

## Ticket coordination with local overrides

`devloop-ticket` coordinates natural-language ticket requests using local project memory. Shared skills contain no personal paths or provider assignments. Keep project configuration outside shared skills; see `skills/devloop-ticket/references/project-config.md`.

Resolve a ticket without writes or model calls (Python 3.11+):

```sh
python3 scripts/ticket.py --config /path/to/local-project.toml resolve EX-01-T02
```

Install the canonical skills into an existing Hermes profile using the same conflict-preserving link mechanism:

```sh
python3 scripts/sync_skills.py --link-local /path/to/hermes-profile/skills
```

Configure the local profile to load its project memory and `devloop-ticket` for ticket requests. Skills are instructions, not an enforced lifecycle engine. The resolver never authorizes implementation. `scripts/hermes_rehearse.py --config /path/to/local-project.toml --ticket EX-01-T02 --check` verifies a read-only tool allowlist without inference; omit `--check` for an authorized live coordinator/worker rehearsal. It requires the configured Hermes runtime's Python environment. Capture its output in the local artifact store. Feature execution, independent review, demo capture and recovery still require task-specific evidence; a passing rehearsal does not verify those stages.
