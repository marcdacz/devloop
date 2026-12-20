# ADR-0002: Skills-only DevLoop architecture

## Executive summary
DevLoop is a set of canonical, harness-independent skills plus small deterministic utilities, not an internal agent-orchestration engine. Model invocation, orchestration, monitoring and notifications belong to the consuming agent harness; project tasks, decisions, approvals, routing and evidence belong to project policy and its journal. This ADR supersedes the orchestration scope of ADR-0001 while retaining ADR-0001 as history.

Status: accepted; owner-approved on 2026-12-18 as part of the DevLoop 2.0 refactor plan. Supersedes ADR-0001.

## Context
ADR-0001 selected a typed adapter contract so DevLoop could own the plan/approve/implement/validate/review lifecycle through Codex and future adapters. That approach duplicated orchestration and provider policy already provided by agent harnesses, coupled shared workflows to a SQLite state store, outbox and harness-specific launch arguments, and required maintaining adapters and configuration files alongside the canonical skills.

The approved DevLoop 2.0 direction moves orchestration and routing to the consuming harness and project policy. DevLoop keeps reusable skills, deterministic helpers and the real-evidence demo pipeline.

## Options considered
| Option | Pros | Cons | Decision |
| --- | --- | --- | --- |
| Keep the built-in orchestration engine and adapters | Existing local workflow; existing tests; no immediate migration | Duplicates harness orchestration; maintains adapters, SQLite state, outbox and routing configuration; couples shared workflows to provider/harness choices; conflicts with skills-only ownership | Not selected |
| Skills-only distribution with deterministic utilities | One canonical source of truth; works with any consuming harness; less duplication and provider coupling; safety and approval rules stay in skills; smaller maintenance surface | Migration and verification work; relies on each harness for orchestration and monitoring; no enforced lifecycle engine | **Accepted** |
| Hybrid: skills plus the engine as a supported first-class component | Gradual migration; engine remains available to current users | Two sources of orchestration truth; ongoing duplicated maintenance; ambiguous ownership between DevLoop and consuming harnesses | Not selected |

## Decision
1. **Component ownership.** DevLoop owns canonical skills, deterministic utilities, and real capture/privacy/rendering for demos. The consuming harness owns model invocation, orchestration, monitoring and notifications. Project policy and its journal own tasks, decisions, approvals, routing and evidence. Credentials and machine settings stay in local harness configuration.
2. **Canonical skills.** `skills/` in Git is the source of truth. Installs may be conflict-preserving copies or explicit local links, not independently maintained editions. Shared skills contain safety and approval rules but no provider assignments, model/effort requirements, private project paths, standing approvals or harness launch syntax as shared policy.
3. **Retire the internal engine.** The harness adapter layer, workflow lifecycle, SQLite task/outbox state, bundled routing profiles and harness-specific rehearsal script are obsolete for DevLoop's scope. Project routing migrates to project-owned configuration outside shared skills. The tracked duplicate `src/devloop/skill_assets/` tree is removed after the installer/validation path is updated coherently.
4. **Retain and improve deterministic utilities.** Real demo capture and the fail-closed privacy policy are retained and improved. The ticket resolver remains an optional read-only helper that never authorises execution. Git workspace fingerprinting is extracted as a reusable helper.
5. **Preserve user state during migration.** Existing workspace state (including `.devloop/state.sqlite`, pending outbox events and demo captures), local project configuration, local skill links and existing harness profiles must be inventoried, backed up or archived and preserved. They are not deleted automatically. Removal happens only after consumer review and explicit migration steps documented in the private migration inventory.
6. **Retain history.** ADR-0001 and the original MVP backlog remain available as historical records and are marked superseded rather than rewritten or deleted.

## Consequences
- Agent harnesses and project policy must supply orchestration, model routing, monitoring and notifications; DevLoop no longer ships an enforced lifecycle engine.
- Validation, CI, packaging, README and repository instructions must be updated coherently before obsolete modules and the packaged skill duplicate are removed.
- Existing tests protecting capture, privacy, skill conflict preservation, the read-only resolver and Git fingerprinting remain valuable and must be retained or adapted rather than dropped.
- Compatibility with current user state is preserved by backup/archive and explicit migration, with no automatic deletion or publication.

## Supersession and follow-up
ADR-0001 remains unchanged in substance and is marked superseded by this ADR. The original MVP backlog is retained as historical scope. Implementation follows the owner-approved task sequence; concrete consumer mappings, evidence and preservation steps are maintained in the project journal's private migration inventory, not in this public repository.
