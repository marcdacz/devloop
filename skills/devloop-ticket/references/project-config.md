# Local project configuration

Keep this file outside shared skills and public feature repositories when it contains private project context. The `scripts/ticket.py` resolver accepts Python 3.11+ TOML:

```toml
[project]
repository = "/absolute/code/path"
tasks_root = "/absolute/journal/project"
workflow = "/absolute/journal/project/workflow.md"
artifact_subdir = "evidence"

[routing.coordinator]
provider = "configured-provider"
model = "configured-model"
reasoning_effort = "low"

[routing.worker]
provider = "configured-worker-provider"
model = "configured-worker-model"
reasoning_effort = "medium"

[routing.reviewer]
provider = "configured-review-provider"
model = "configured-review-model"
reasoning_effort = "low"
```

Each task is a Markdown note with YAML frontmatter containing scalar `id`, `status`, optional `approved_revision`, optional `source_spike` and optional inline-list `depends_on`. This helper supports that deliberately small subset; unsupported dependency shapes fail closed. IDs are matched exactly without case sensitivity. Duplicate IDs, missing dependencies and links escaping the configured task root are errors. Completed prerequisites require status `done`; approvals still require coordinator inspection.

Artifacts are proposed beside the task under `<artifact_subdir>/<lowercase-id>/`. Resolution does not create directories, modify notes, inspect credentials or run commands. Task status is reported, never promoted automatically. Project-specific consent, model overrides and command paths belong in local runtime memory. `[routing]` entries are local project role assignments read by the consuming harness; the resolver returns them read-only and never launches models or treats them as credentials. Rehearsal policy and tooling are owned by the project and its harness outside shared skills, so any readiness checks or evidence requirements are defined locally rather than by a bundled adapter.
