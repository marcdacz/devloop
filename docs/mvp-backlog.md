# MVP backlog
Historical scope, superseded by [ADR-0002](decisions/0002-skills-only-architecture.md); retained for history.

Each ticket requires tests, documentation and acceptance evidence. No merge or PR publication until applicable gates pass.

| ID | Scope | Acceptance |
|---|---|---|
| DL-01 | Python CLI, config, ADR | Installable; doctor validates config |
| DL-02 | Harness contract and registry | Fake adapter tests; unknown types rejected |
| DL-03 | Codex adapter | Local/cloud argv; timeout; normalized result |
| DL-04 | Skills | Canonical skills; install and version |
| DL-05 | Workflow | Plan, approval, implement, validate, review |
| DL-06 | SQLite state | Restart recovery; revision-bound approval |
| DL-07 | Routing | Bounded local retries; configured fallback; Inkling compatibility spike |
| DL-08 | Gates | Acceptance evidence; validation and review block PR |
| DL-09 | Privacy | .demoignore parser; fail-closed redaction tests |
| DL-10 | Capture | Actual browser/API/terminal/diff evidence |
| DL-11 | Render | HyperFrames title, agenda, captions, summary, verified MP4 |
| DL-12 | Notifications | Telegram outbox, retry and deduplication |
| DL-13 | Approvals | Authorized users; replay protection; pause/resume |
| DL-14 | GitHub | Worktree isolation, issue tracking and gated PR |
| DL-15 | Smoke test | Mac Mini, Qwen, fallback, mobile, demo and notifications |

Phase 2: Claude Code and OpenCode adapters, DeepSeek via supported harness, adaptive routing.
