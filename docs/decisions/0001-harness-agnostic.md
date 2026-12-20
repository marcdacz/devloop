# ADR-0001: Harness-agnostic orchestration

## Executive summary
DevLoop owns lifecycle orchestration, not agent reasoning. Choose a typed adapter contract with Codex as the first implementation to enable local-first execution and future Claude Code/OpenCode integration without rewriting workflows.

Status: superseded by [ADR-0002](0002-skills-only-architecture.md); retained for history. Originally accepted for MVP; runtime compatibility remained to be verified.

| Option | Pros | Cons | Decision |
|---|---|---|---|
| Codex-only core | Fast initial implementation | Couples workflow to one harness | |
| Common adapter interface | Portable skills and workflows; testable | Adapter maintenance | **Preferred** |
| Direct model APIs | Maximum control | Reimplements agent harness | |

## Consequences
Canonical SKILL.md files remain model agnostic. Harness, provider and model are separate configuration fields. Core never parses harness-specific events. Adapters fail closed for unsupported capabilities. No automatic provider fallback in this foundation; later workflow owns fallback decisions.
