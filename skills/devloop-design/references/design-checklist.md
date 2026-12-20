# Design checklist and examples

The personal interface defaults below apply to general interface work; the Storybook-specific checklist applies when that workflow is in scope. Load on demand. Detailed navigation, async interaction, dense-shell and review-serving heuristics remain in [frontend-spike.md](../../devloop-plan/references/frontend-spike.md); contract shapes use [contract-proposal.md](../../devloop-plan/templates/contract-proposal.md). Do not copy those rules here.

## Inspect before proposing new work
- Locate the existing Storybook config, story globs, foundations and component stories; confirm the current build and review command works before edits.
- Inventory design tokens, theme values and reusable components, noting what already covers the need.
- Find the existing full application shell and the feature screen being changed; reuse its layout, spacing and navigation rather than building a standalone mock frame.
- Read the approved vision, relevant contracts, fixture types and current production behavior. Record gaps as questions or proposals, not assumptions.
- Example: if a Search page already exists, add states to that feature's existing stories and components; do not create `SearchRedesign2026` or a second Storybook root.

## One living source
- Organise directories by recognizable product feature; keep foundations, shared components and shell stories in their appropriate existing places.
- Add stories only for new behavior or states. Update or retire obsolete overlapping stories, keeping stable story IDs where consumers or links depend on them; note deliberate ID changes.
- Keep rejected or competing ideas on short-lived Git branches or worktrees and link them from the private planning note. Do not keep dated folders, ticket folders, screenshot archives or permanent `old/` trees in canonical stories.
- Example: compare two toolbar layouts in a worktree. Keep the approved layout in the canonical feature stories and let Git preserve the alternative; no rejected-layout story stays in the sidebar.

## Approval boundaries
| Decision | Owner-visible approval | Does not approve |
| --- | --- | --- |
| Vision and exact design baseline | What the feature should look like and how it behaves | Backend prerequisites, API/contract changes, production integration |
| Contract or backend prerequisite | Concrete request, success, error and fixture fields | Design baseline or production implementation beyond that contract |
| Production integration | Approved implementation scope | Publication, recording or model/route changes |
| Publication, recording or model assignment | Explicit owner authorisation | Any other gate |

When a prototype needs data the contract cannot supply, split the fixture from the promise: show only fields the shipped read or event supplies, or mark the missing contract as a separate approval gate.

## States, interaction and accessibility
- Cover each applicable state with realistic contract-grounded fixtures: empty, loading, error, recovery, success and disabled. Explain genuine non-applicability in the planning note.
- Show the complete user journey in the full shell: entry, primary action, pending feedback, result and recovery. Exercise keyboard activation, sequential typing and focus retention, not only settled snapshots.
- Check empty versus populated, long and unbroken labels, deep navigation, narrow and wide viewports, touch target sizes, visible focus, accessible names and contrast. Verify supported themes if the project has them.
- Test the browser interaction states rather than asserting only that the story builds. Browser evidence never establishes native behavior; verify production states separately.
- Example: a save failure keeps editable content, places the error near the failed action, offers one retry, and returns focus predictably after dismissal; a fixture test also asserts the rendered recovery copy.

## After implementation
- Reuse the reviewed component source in production rather than rebuilding from screenshots; compare the implemented shell and behavior with the approved baseline.
- Update canonical stories to match implemented, approved behavior and states; send material departures back to design review before closing.
- Verify review links in a browser before handoff, keep planning and evidence private, and report actual revision, commands and remaining gaps.

## Personal interface defaults

Apply these defaults unless an existing project design system, research, accessibility requirement or platform convention takes priority. Start with the user task, primary action, constraints and success criteria. Preserve the existing design system and explain intentional departures; prefer purposeful choices over decoration.

For meaningful UI work describe the main flow, responsive behavior, and loading, empty, error, success and disabled states. Review hierarchy, contrast, keyboard and focus access, hit targets, responsiveness and state coverage before handoff.

Use a 4-point spacing scale of 4, 8, 12, 16, 24, 32, 40, 48 and so on; avoid unexplained one-off spacing. Group related elements with layout and spacing. Use 12px or 16px gaps inside compact components and 24px or 32px between sections unless the existing system requires otherwise. Use one primary sans-serif family unless the project defines another, and keep typography restrained. In dense interfaces keep primary titles at or below 24px. For headings above 24px use approximately 110–120% line height and slightly negative tracking when appropriate.

Use a primary brand color, neutral surfaces and semantic colors for meaning. In dark themes use surface shades and subtle low-opacity borders for elevation. Specify button default, hover, pressed, disabled and loading states; match icon size and weight to adjacent text. Prefer popovers for lightweight contextual controls, modals for blocking or multi-step actions, and toasts for asynchronous status. Give immediate feedback, use optimistic updates when safely reversible, and visibly recover from failures.

Use semantic HTML and native controls where possible, visible focus, labels, adequate contrast and recurring design tokens. Never rely on color alone to communicate status.
