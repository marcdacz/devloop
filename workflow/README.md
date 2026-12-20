# Global workflow distribution

`AGENTS.md` is the authored workflow. Each harness registry identifies an explicit target; `~/.config/devloop/workflow.json` is a separate, harness-neutral locator containing only the absolute `source` path. The fixed location does not depend on `XDG_CONFIG_HOME`. Instructions and on-demand resources resolve from the checkout containing that source. The locator is provisioned explicitly for each local installation, never guessed or silently replaced; an absent, invalid or conflicting locator blocks the affected lookup.

For local deployment, adapter registry locations can include `~/.codex/devloop-workflow.json`, `~/.config/opencode/devloop-workflow.json`, and `~/.hermes/devloop-workflow.json` (Hermes root home). Each registered source and the neutral locator must identify the same reviewed workflow. These are deployment examples, not a claim that a harness is installed or discovers instructions. Byte synchronization and runtime discovery are separate checks; a registry description is not proof of discovery.

The installer accepts one explicitly registered target per registry. Create a private JSON file with absolute paths and a discovery description:

```json
{
  "source": "/absolute/designated-checkout/workflow/AGENTS.md",
  "state": "/absolute/private-directory/workflow-state.json",
  "targets": [{"path": "/absolute/target/AGENTS.md", "discovery": "locally verified mechanism"}]
}
```

The state includes previous target bytes and must be kept private. Registry and source paths must not be symlinks. Inspect `python3 scripts/sync_workflow.py --registry REGISTRY --dry-run`; `--check` reports drift without changes. After reviewing the source and exact target changes, use `--apply --install` once. Later `--apply` updates the managed block. `--verify` checks bytes; it does not prove harness discovery. `--rollback` restores the immediately previous bytes only if the installed file remains unchanged. If interrupted between writes, run `--recover`; it restores the prior target only when the target matches the recorded pre- or post-transaction bytes and refuses any other changes. Preserve and investigate a conflict instead of deleting state.

`watch_workflow.py --registry REGISTRY` is an explicit foreground watcher: it debounces source changes, runs `make validate` with its own interpreter in the designated checkout, and applies only if the validated source and registry hashes still match. It retries validation failures, serializes validation per checkout, and logs to standard output/error. `--once` is suitable for a startup check. Persistent services and targets must be explicitly installed and reviewed locally; the script does not install or start them. Inspect the relevant local evidence to determine what is installed and what discovery was actually verified. Validation and synchronization do not verify that non-workflow checkout files stay unchanged after validation.

When moving the canonical checkout, stop the relevant watchers, review and validate the new source and resources, then explicitly update the neutral locator **and every affected adapter registry** to the same source. Verify agreement and exact target changes before restarting watchers and performing byte and harness-discovery checks. There is no automatic fallback or independent retargeting. Preserve previous metadata and user edits for recovery.
