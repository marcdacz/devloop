# Feature task breakdowns

Use the project's designated task system. For Obsidian, keep a feature hub with its planning documents, spike tasks, implementation tasks and evidence links. Allocate stable IDs after checking existing IDs; never renumber completed work. Use lowercase filenames and links that resolve from the vault root.

Each mini feature has its own Mermaid breakdown. Nodes represent real tasks and display ID, short outcome and status. Solid arrows mean prerequisites; dashed, labelled edges describe contracts or relationships, not blocking dependencies. Add a legend. Link nodes to task notes using relative Markdown paths in Mermaid click directives where supported; always include a normal Markdown task table as a usable fallback. Check dependency cycles and missing task links. A new feature always gets a new breakdown; a feature index may link these without duplicating their graphs.

The task notes are authoritative for status; the diagram and task table must be updated in the same change at meaningful status/dependency checkpoints. Where a roadmap or feature index carries its own status column, treat it as another derived copy: update it in the same change, and when it disagrees with a task note, correct the index rather than the note. Prefer deriving summaries from task metadata where existing tooling supports it; do not create parallel authoritative status stores or claim synchronisation is automated when it is manual. Use statuses such as proposed, ready, in-progress, blocked, in-review and done. A dependent task is ready only when prerequisites and required approvals are satisfied. If a feature grows difficult to read, split it into mini features and link cross-feature prerequisites by ID.

Implementation task fields:
- Stable ID, concrete outcome, owning feature and source spike/approved revision.
- Scope, exclusions, dependencies and relevant accepted decisions.
- Stable AC IDs and expected observable results, with a verification method for each.
- Relevant tests and performance/accessibility/security checks, including justified non-applicability.
- Demo scenarios, expected results and recording instructions, for backend as well as frontend.
- Status, blockers, implementation revision, per-criterion evidence and demo video location.

Every implementation task must resolve all acceptance criteria and its recording disposition before done/PR-ready. Record required, waived or deferred: required needs inspected video; waived needs explicit task-specific owner evidence and agreed alternative verification; deferred required recording remains incomplete. Ask before recording preparation unless already authorised for this task. No waiver of other criteria is implied. Changes to acceptance criteria require owner approval, not quiet checklist edits.

Keep private task titles, future scope, diagrams and evidence out of public repositories and trackers. Public handoff describes implemented behavior only and uses reviewed, sanitised evidence.

Compact implementation handoff: task ID/outcome, scope/exclusions, canonical task and approved plan/revision, branch/worktree, model assignments, current evidence/revision, recording disposition and remaining work.
