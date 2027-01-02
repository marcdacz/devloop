# OpenCode workspace integration

For a new machine or another person replicating this setup, follow
[onboarding.md](onboarding.md) and start the local routing block from
[local-agents.example.md](local-agents.example.md).

These optional tools use native OpenCode roles and the CLI. They require
Python 3.11+, POSIX file locking and process groups, and OpenCode with
`run --standalone --archived --agent --model --format json`. The tested
CLI was 2.6.4. Check `opencode --version`, `opencode run --help` and
`opencode debug agents --standalone` in your workspace. Check effective
permissions and model assignments before dispatch.

## Install in an explicit workspace

Use `python3 scripts/install_skills.py --harness opencode --workspace "$workspace"`
from the DevLoop checkout. This installs complete skills under
`.opencode/skills`. Verify with `python3 scripts/install_skills.py --verify
"$workspace/.opencode/skills"`. Use the existing [workflow sync procedure](../../workflow/README.md)
with an explicit registry for the workspace's AGENTS.md. Do not retarget an
existing global registry.

The [role template](opencode.example.json) uses the OpenCode v2 `agents`
format. Review it with the project's existing settings. Use a new workspace
or merge the roles explicitly with the owner. Keep local provider definitions
and credentials in the user's existing configuration. The coordinator and
reviewer are read-only. The worker requests permission for shell and edit
actions. For unattended operation, grant only the exact approved resources
in a disposable project. Never use blanket auto-approval. Confirm effective
settings via the CLI, including any inherited rules.

## Direct edits and cost control

The coordinator may directly apply predecided exact mechanical edits (renames,
literal replacements, path moves, comment removals) when no worker is active.
Use a worker slice only when delegation saves tokens or time. For delegated
mechanical work, the coordinator supplies the exact old-to-new mapping and the
worker applies it with a terse report; do not ask the worker to invent names or
emit mapping tables. Do not embed private ticket IDs, acceptance-criterion
numbers or decision IDs in code comments; describe behavior directly.

## Run a bounded slice

The coordinator inspects the project, approvals, actual entry points and
tests and prepares one specific request. This [slice.py](slice.py) runner is the
worker slice mechanism; keep it the single dispatch path rather than adding a
parallel wrapper. The tested OpenCode CLI does not expose tool-call interception
to plugins, so dispatch discipline and [verify.py](verify.py) plus git hooks are
the enforcement boundary. A trusted operator verifies approval
against the current revision and supplies the request file. The matching IDs
are a consistency check. They do not authenticate approval. Use existing
regular files and a trusted, reviewed check command. This is not a sandbox.

```json
{
  "revision": "approved-1",
  "approval": "approved-1",
  "files": ["sample.txt"],
  "task": "Replace the value in sample.txt and preserve the key. Read back the result.",
  "check": ["python3", "-B", "check.py"],
  "size": "small"
}
```

Run from this directory with explicit private paths and a locally selected
model. Use one state directory per local worker across all projects. The lock
serializes calls sharing this directory. Avoid other writers or uncoordinated
sessions. A small slice has 15 minutes and a normal slice has 30 minutes.
The [policy](orchestration.example.json) sets the stall and failure limits.

```sh
python3 slice.py --workspace "$workspace" --state "$private_state"   --request "$approved_request" --model "$worker_model" --cli "$opencode_bin"
```

Monitor completed edit events and file changes. The wrapper stops on repeated
tool errors, inactivity, timeouts, cancellation and observed scope violations.
It checks the local process group and runs the approved focused command after
a successful edit. Small slices list one file or a tightly coupled pair; a
worker keeps reports terse and does not run tests the caller runs. Inspect
actual changes, tool logs and test evidence before acceptance and before
committing each batch; do not accumulate unvalidated commits. Use a fresh read-only reviewer with the approved model and the
actual diff. A successful check still requires independent review.

On interruption, inspect pending.json, the evidence directory, current
files and provider activity. Confirm that the worker and external inference
have stopped. Reconcile only after review. When the process cannot be verified,
leave dispatch blocked. Never replay the same failed preflight. Escalation
and model changes require owner approval.

```sh
python3 slice.py --state "$private_state" --reconcile
```

## Verification stamps and git hooks

Use [verify.py](verify.py) to run an approved check and stamp the verified tree:

```sh
git add <approved files>
python3 verify.py --workspace "$workspace" --kind focused --check '<approved check>'
# then review and commit
```

For the complete pre-PR/push gate, run on a clean committed worktree:

```sh
python3 verify.py --workspace "$workspace" --kind full --check '<full gate>'
```

Install the optional local hooks for a repository (back up any existing hook
configuration first):

```sh
git -C "$workspace" config --local core.hooksPath "$PWD/hooks"
```

`hooks/pre-commit` requires a passing `focused` stamp matching the staged tree;
`hooks/pre-push` requires a passing `full` stamp matching `HEAD^{tree}`. The
hooks are backstops; they do not replace review or owner push approval.

## Copy and restore skills

Use the canonical installer to copy complete skills to a directory and later
install from that copy. Choose explicit paths and preserve the copy privately.
Existing matching skills are left in place; conflicts stop the install before
writing. Unrelated files remain untouched.

```sh
python3 scripts/install_skills.py --target "$skills_copy"
python3 scripts/install_skills.py --source "$skills_copy" --target "$skills_directory"
python3 scripts/install_skills.py --source "$skills_copy" --verify "$skills_directory"
```

These commands copy skills only. The installer does not back up settings,
models, roles, workflow instructions or other workspace data.
