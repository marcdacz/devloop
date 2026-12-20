---
name: devloop-review
description: Independently review actual changes against approved scope, acceptance criteria and evidence, checking test sensitivity and unresolved risk.
---

# Review the implemented outcome

Read project instructions and the task's approved spike/design, amendments and acceptance criteria. Independently inspect actual diff and behavior. Report findings with severity, file references, criterion evidence and unresolved risks; recommend fix now with the smallest meaningful check, defer to a named follow-up, or accept residual risk explicitly. Distinguish design-review readiness from engineering sign-off. State whether the owner has anything left to verify; request a story link or short interaction only for judgeable behavior; keep timing-sensitive regressions automated; do not request visual review when layout is unchanged. Never edit source or infer acceptance from process exit.

Review after implementation and checks. Read bounded diff, approved criteria and evidence, not unrelated history. Check diff against amendments as well as plan text: later owner decisions win; matching plan while contradicting an amendment is a finding. After fixes review affected hunks and invalidated evidence only; broaden when justified. Check related constraints together: window minimums vs breakpoints, browser vs native, development vs packaged assets.

Verify approved components/contracts and applicable Definition of Done evidence. Verify recording disposition: required needs inspected video; waived needs explicit task-specific owner evidence and agreed alternative verification; deferred required recording remains incomplete. Never initiate recording preparation during review without explicit authorization. Missing evidence or an unverified criterion blocks completion. Confirm task status, diagram and evidence match observed revision. Keep confidential plans and future scope out of public findings/PRs. Review approval grants no push, merge or publication permission; separately authorized merges with named gaps open keep acceptance distinct and verify staged/merged trees match the reviewed snapshot (and remote ref after authorized push) without marking done.

## Independent, read-only review
Use a fresh read-only context, never the implementing worker or coordinating chat, with approved invocation and routing. Never weaken the sandbox, disable safeguards or bypass permissions; if blocked, report and use an owner-approved read-only route. Pass repository, bounded diff identity, task/plan paths, permission boundaries and report shape: findings, per-criterion verdicts, remaining gates; no edits, launches, capture, commit or publication. Read only the saved report; zero exit can still report missing inputs. Record configured model/effort separately from banners. Follow up with a bounded delta pass. Mechanics: [references/independent-review.md](references/independent-review.md).

Reproduce exact scenarios before accepting or dismissing findings; retain evidence; keep benign findings visible with rationale; ask the same reviewer for bounded closure; never negotiate severity downward. Fix real findings and rerun focused checks.

## Check that the evidence could fail
A passing suite is not a verdict. For each criterion ask what changes if protection is removed: valid prerequisites, one isolated constraint per case, failures injected through the real production entry point, writer/read-path rules mutually serviceable, encoder-producible boundary cases, fixes confirmed at the defect's interleaving. Verdicts are per criterion at the observed revision as pass/open/fail with establishing file; never convert "tests pass" into "criteria pass". Review waiver substitutes: documented, asserting exit codes, covering hard paths. See [references/concurrent-scan-review.md](references/concurrent-scan-review.md) and [references/evidence-sensitivity.md](references/evidence-sensitivity.md).

Follow approved project routing; this skill specifies no model or harness. Change effort or route only on explicit owner instruction; report uncertainty or recommend elevation without automatically escalating, substituting or spawning an agent.
