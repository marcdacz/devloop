---
name: devloop-design
description: Turn agreed vision into a runnable, contract-grounded Storybook that remains the living feature-oriented design source.
---

# Design in living Storybook

Read project rules, approved scope, design tokens, existing Storybook, components, full shell and contracts. Keep plans and evidence private. Prefer the existing Storybook; create another project only when none exists or a separate architectural need is approved. This skill is a portable methodology, never authority to add a Storybook application to DevLoop itself.

Inspect before proposing. Record the current story inventory and full-shell route so new work extends existing feature stories. Reuse existing components and tokens; add stories only for genuinely new behaviour or states. Group stories by recognizable feature (for example Search, Automation, Albums), never by ticket or date. Keep one living source of truth; use Git branches or worktrees for temporary alternatives, with no permanent rejected archives. Consolidate duplicates and preserve stable story IDs where possible; ticket traceability stays in the private journal.

Offer alternatives only for meaningful choices. Obtain explicit owner approval of the vision and exact design baseline before production integration; design approval is separate from backend prerequisites, contract approval and integration. Derive concrete fixture types and copy from approved contracts, never mock-only promises. Prototype real interaction stories in the full application shell, covering applicable empty, loading, error, recovery, success and disabled states. Verify responsive layouts, touch targets, keyboard operation, visible focus, labels and contrast, and review visual evidence in the browser. Browser previews never prove production or native behaviour.

Reuse approved component source rather than recreating images. After implementation, update canonical stories to the implemented, approved design; material departures return to design review. Serve and verify review links before handoff. Preserve privacy; publish builds, record or capture only with explicit owner authorisation and applicable privacy rules. Verify with meaningful interaction and accessibility checks, not merely a successful build, and honest revision-bound evidence; explain non-applicable states. Give the owner stable direct links with one concrete interaction and review question per story; keep approval notes out of product UI. Follow owner-approved project routing; this skill imposes no model, effort or harness policy.

Personal interface defaults, design checklist and examples: [references/design-checklist.md](references/design-checklist.md). Deeper frontend review heuristics: [../devloop-plan/references/frontend-spike.md](../devloop-plan/references/frontend-spike.md). Contract proposals: [../devloop-plan/templates/contract-proposal.md](../devloop-plan/templates/contract-proposal.md).
