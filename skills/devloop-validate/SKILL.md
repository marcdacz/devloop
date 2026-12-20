---
name: devloop-validate
description: Verify implementation acceptance criteria, recording disposition and Definition of Done checks against current-revision evidence.
---

# Verify implementation evidence

Read project rules, task, approved source spike/design revision and required checks from the private store. Map every acceptance criterion to real evidence at current revision. Run focused checks during edits and the full required gate before handoff; save full logs and report commands, exit codes, failures, artifact paths and tested revision concisely. Reuse prior results only while source, configuration, dependencies and environment are unchanged; never call focused checks a complete gate. Keep ordinary tests separate from recording commands. Execute configured checks and report actual outcomes; never invent evidence, weaken validation or treat process exit as acceptance.

Read recording disposition before touching capture tools; never prepare, configure, request permissions or capture without explicit authorization. Required recording must exist, play, reflect actual execution of this revision, cover observable outcomes and be safe for its audience; inspect its manifest, not just filename or render exit. Waived recording needs explicit task-specific owner evidence and agreed alternative verification; deferred required recording remains incomplete. A waiver satisfies only recording, not other criteria. API/CLI/database recordings are valid backend demos; diff-only recordings do not establish behavior. Report gaps as blocking.

Check every criterion and applicable Definition of Done item, including approvals and independent review. Non-applicable checks need a reason; skipping mandatory criteria needs approved scope change. Any missing/failed check, criterion or required video blocks done/PR-ready. Update private task evidence and feature diagram/table consistently. A passed report grants no push, merge or publication permission. Evidence identity (manifest-derived summaries, stale gates, contradictory claims, browser-vs-native limits, owner attestation): [references/evidence-identity.md](references/evidence-identity.md). Performance budgets, query plans, latency and transient-state audits: [references/performance-gates.md](references/performance-gates.md).

When a promise depends on renderer/platform support, probe the real runtime with synthetic inputs and record limits beside the result; replace hedges with measurements. See [../devloop-plan/references/capability-probes.md](../devloop-plan/references/capability-probes.md) and [scripts/wkwebview_format_probe.swift](scripts/wkwebview_format_probe.swift).

Follow approved project routing; this skill specifies no model or harness. Verify actual settings when observable without claiming instructions switched the chat. Owner-controlled escalation requires explicit approval; never silently upgrade or fallback.
