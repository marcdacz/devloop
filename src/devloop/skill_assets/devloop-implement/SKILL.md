---
name: devloop-implement
description: Implement tasks derived from approved spikes, satisfy every acceptance criterion, maintain feature task status and provide backend or frontend demo evidence.
---

# Implement an approved task
Read applicable project instructions, the implementation task, its source spike, approved plan/design revision, dependencies and relevant decisions. Use the designated private task store when configured. Inspect existing changes and preserve unrelated work.

Start only when the required spike and design approvals are recorded and dependencies are satisfied. Implement only the task's approved outcome. Reuse approved Storybook components and contracts. Do not silently redesign, expand scope, change acceptance criteria or weaken tests; return material discrepancies to the spike/owner.

Set the task in progress and update its mini-feature Mermaid diagram and task table. Keep status labels, links and prerequisites consistent; do not create a project-wide roadmap diagram. Record blockers and unresolved criteria explicitly.

Run appropriate tests and validation for the actual change. Map every acceptance criterion to observed evidence at the current commit or diff revision. Backend changes require the same criterion-by-criterion verification as frontend changes. Follow project rules for independent review and the Definition of Done.

Every implementation task requires a real demo video, including backend tasks. Use the existing devloop-demo skill when available, or the project's equivalent capture procedure. Show actual API/command/database behavior for backend work and actual user interactions for frontend work. A diff or synthetic animation alone is insufficient proof. Record the video path, scenarios, revision, validation results and any limitations in the private task note. A video complements tests; it does not replace them.

Do not mark done or PR-ready until all acceptance criteria, applicable Definition of Done checks and the required demo video are verified. Keep in-review/blocked when evidence, tools or approval are missing. Update the task, task table and diagram together. Do not commit, push, merge or publish unless separately authorised; private plans and unimplemented scope must not enter public handoffs.
