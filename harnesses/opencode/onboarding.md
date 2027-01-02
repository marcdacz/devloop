# OpenCode onboarding

Use this checklist on a new machine or when recreating the local DevLoop setup.
DevLoop stores reusable instructions and utilities; machine-specific providers,
models, credentials and private state stay local.

## Prerequisites

- Python 3.11+ and git.
- OpenCode with the native CLI tested by this harness (`run --standalone
  --archived --agent --model --format json`; tested CLI 2.6.4). Check
  `opencode --version`, `opencode run --help` and effective agent permissions.
- Project toolchains needed by the workspace checks (for example Node 24+ and
  Rust); configure their paths locally before verification.
- Local provider/model credentials in your personal OpenCode configuration, never
  in this repository.

## Install

1. Validate the DevLoop checkout:
   ```sh
   cd /path/to/devloop
   python3 -m unittest tests.test_opencode -v
   make validate
   ```
   If system Python is below 3.11, use the checkout's supported interpreter
   (for example `.venv/bin/python` with `make validate PYTHON=.venv/bin/python`).

2. Install complete skills into the workspace (explicit destination):
   ```sh
   python3 scripts/install_skills.py --harness opencode --workspace "$workspace"
   python3 scripts/install_skills.py --verify "$workspace/.opencode/skills"
   ```
   Existing differing skills and custom files are preserved; resolve conflicts
   before retrying.

3. Install the shared workflow instructions into the OpenCode AGENTS file using
   the explicit registry procedure in [workflow/README.md](../../workflow/README.md).
   Create the private registry and neutral locator, inspect `--dry-run`, then
   apply and verify bytes and harness discovery. Do not retarget unrelated
   registries.

4. Add local agent-routing rules to `~/.config/opencode/AGENTS.md` outside the
   managed `devloop:workflow` block. Start from
   [local-agents.example.md](local-agents.example.md), replacing the model and
   path placeholders with your local configuration.

5. Merge the role template in
   [opencode.example.json](opencode.example.json) with existing OpenCode
   settings. Keep permissions narrow; confirm the effective settings with the
   CLI. `devloop-coordinator`/`devloop-reviewer` stay read-only; the worker
   requests only the approved shell/edit capabilities needed for a disposable
   workspace.

## Run a worker slice

Use [slice.py](slice.py) as the single worker dispatch path. Prepare a private
request with the approved revision, explicit file list, task, focused `check`
argv and `size` (`small` 15 minutes, up to one file or tightly coupled pair;
`normal` 30 minutes). Keep private state outside the project.

```sh
python3 slice.py --workspace "$workspace" --state "$private_state" \
  --request "$approved_request" --model "$worker_model" --cli "$opencode_bin"
```

The runner enforces scope, timeout, stall/failure limits, shutdown checks and the
post-slice check, and records evidence. Review the diff and evidence before
committing. On interruption inspect `pending.json` and evidence, confirm the
worker group stopped, then reconcile only after review:

```sh
python3 slice.py --state "$private_state" --reconcile
```

## Commit and verification discipline

- Coordinator may directly apply predecided mechanical edits when no worker is
  active; use workers only when delegation saves tokens or time.
- Before committing each batch: stage the approved files, run the focused check
  through `verify.py` (`--kind focused`), review the diff, and commit. Run the
  full gate through `verify.py --kind full` on a clean committed worktree before
  handoff/push. Do not accumulate unvalidated commits.
- Optional local hooks enforce the stamps:
  ```sh
  git -C "$workspace" config --local core.hooksPath "$PWD/hooks"
  ```
  Back up any existing hook configuration first. Hooks are a backstop; review and
  owner push approval remain required. The tested OpenCode CLI does not expose
  tool-call interception to plugins; `slice.py` is the only approved worker
  dispatch path.
- Never put private ticket/acceptance-criterion/decision IDs in code comments;
  describe behavior directly.
- Push/merge/publication always require separate explicit owner approval.

## Local backup and portability

- Keep the filled local routing block and provider configuration in your private
  dotfiles/password manager or personal journal; do not commit personal paths,
  model IDs or credentials to DevLoop.
- On a new machine, clone DevLoop, repeat the checklist, and copy only your
  private local configuration into place.
- Another person can replicate the same workflow by using the example template
  and `slice.py`; they choose their own worker model, credentials and workspace
  paths.

## Onboarding verification

- `make validate` passes in the DevLoop checkout.
- `scripts/install_skills.py --verify` passes for the workspace.
- Workflow registry `--verify` reports no drift.
- Effective OpenCode agent permissions/models are confirmed.
- A disposable workspace slice passes `slice.py` and leaves no unexpected
  files; interrupted/pending evidence reconciles per the README.
- A purposeful outside-scope change or failed check is rejected by the runner.
