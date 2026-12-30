# OpenCode workspace integration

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

## Run a bounded slice

The coordinator inspects the project, approvals, actual entry points and
tests and prepares one specific request. A trusted operator verifies approval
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
a successful edit. Inspect actual changes, tool logs and test evidence before
acceptance. Use a fresh read-only reviewer with the approved model and the
actual diff. A successful check still requires independent review.

On interruption, inspect pending.json, the evidence directory, current
files and provider activity. Confirm that the worker and external inference
have stopped. Reconcile only after review. When the process cannot be verified,
leave dispatch blocked. Never replay the same failed preflight. Escalation
and model changes require owner approval.

```sh
python3 slice.py --state "$private_state" --reconcile
```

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
