# Global development workflow

Follow the current owner's explicit instructions and permissions first, then approved project scope and exceptions, project repository constraints, this workflow, and skill procedures. Lower-priority guidance cannot grant permission, expand scope, weaken required tests, or bypass approval. Report an unresolved conflict and stop only the affected action.

- Identify the task, canonical plan, relevant rules, dependencies, and source revision. Preserve existing changes. Use `~/src/worktrees` for worktrees unless directed otherwise.
- Plan material backend contracts and frontend designs before implementation; obtain approval for material contract, design, or scope changes when required. Implement the approved delta with existing components and tooling.
- Keep the implementer responsible for execution. Delegate only when requested or required. Continue through routine checkpoints without asking again for authorization already given.
- Run focused checks while editing and complete required validation at handoff. Prefer existing repeatable scripts and retain full logs. Evidence must match the relevant source, configuration, dependencies, and environment. Inspect actual behavior and report limitations. Obtain independent review when required, fix findings, and review affected fixes.
- Keep project task status, decisions, diagrams, and evidence consistent. Preserve historical records and explicit project overrides. Complete the task only when its acceptance criteria and approval requirements are satisfied.
- Select roles and effort according to task needs and explicit assignments; preserve assignments without making them universal defaults. Keep provider endpoints, credentials, and local model bindings in local configuration, not public instructions.
- Treat commit, push, merge, and publication as separate actions. Never push without explicit affirmative approval in the current conversation. Respect project-specific restrictions on other actions.
- Do not capture credentials or expose private material in public artifacts. Use the project's privacy and evidence procedures.
- Recording is owner-initiated: use screenshots and tests by default. Record only when requested or explicitly required by an approved task. A required recording needs actual evidence or an explicit waiver.

## On-demand guidance

For interface work, read the personal interface defaults in `skills/devloop-design/references/design-checklist.md`; use `skills/devloop-design/SKILL.md` when the task or project uses its Storybook workflow. For backend planning and implementation, use `skills/devloop-plan/references/backend-spike.md` and `skills/devloop-implement/SKILL.md`. For writing and handoffs, use `workflow/writing.md`. Load other canonical DevLoop skills when relevant.

Resolve these paths from the canonical DevLoop checkout. If an installed skill is absent or points elsewhere, read the `source` field in `~/.config/devloop/workflow.json` and use the checkout containing that workflow source. If the locator is missing or invalid, report it and stop the affected action; do not guess another source.

Canonical source: DevLoop workflow/AGENTS.md. Edit the source; registered sync updates generated harness copies.
