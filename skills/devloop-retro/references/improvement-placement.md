# Recommendations, placement and applying approved changes

## Recommendation format and placement
Return a concise inline report by default: scope/limitations, strongest findings and a prioritised table. Assign stable recommendation IDs such as R1 and keep them stable during the discussion. Each recommendation specifies:

| Field | Required content |
| --- | --- |
| Evidence | Concrete correction or result with its source; confidence and recurrence where known |
| Change | Exact file, skill, command or practice and the proposed behavior; explain why current behavior is insufficient |
| Placement | Project or shared scope and which existing source is authoritative |
| Verification | Observable success, relevant checks and material risks/limitations |
| Benefit | Expected improvement, without invented savings percentages |

When the owner opts in to measurement, use existing harness records to compare a defined baseline and period; report missing data and avoid new monitors or invented savings.

Use the smallest appropriate home:
- Project scripts/configuration for deterministic checks, capture, environment setup and enforcement.
- Project `AGENTS.md` for recurring repository-specific rules and routing.
- Existing skills/references/templates for reusable procedures; keep entrypoints concise and update canonical sources, not only generated/installed copies.
- Global `AGENTS.md` for explicitly approved personal defaults that apply across projects. Do not export project paths, model assignments, private plans or isolated preferences globally.
- Memory for useful contextual facts/preferences only when supported and explicitly approved. Keep mandatory rules, approvals and task status in inspectable canonical records. Never claim memory was saved without actually doing so.

Put the exact project-relative target path (and repository when more than one is involved) beside each recommendation in the first report. Name the initial pilot and its exclusions so a short approval has a clear scope. Distinguish a written workflow rule from runtime enforcement, and list any affected derived copies and validation. For a small wording fix, show the replacement wording. For code, explain the behavior and checks. Ask which recommendation IDs to apply and stop before changing target files or saving lessons. Do not persist the retrospective unless requested. If the user has already approved specific recommendations in this conversation, implement that scope without asking again. Approval of one project does not authorise global changes unless those were included.

## Apply approved improvements
1. Re-read applicable instructions and inspect current diffs. Confirm the approved proposal still matches current files; preserve unrelated work. If it is already implemented, verify it instead of duplicating it. Return material scope changes for approval, not routine implementation choices.
2. Apply only approved IDs. Read the skill-creator guidance before editing skills and the project's workflow before editing its private records. Reuse existing skills. Create new skills only when explicitly approved. Update canonical sources and, where installed copies or links exist, use the project's documented install/update process; never maintain independently edited copies. Update conflicting active templates through that same documented process. Preserve historical decisions/evidence rather than silently rewriting old acceptance criteria or approvals.
3. Run focused checks during edits and the required completion checks. Save full logs locally and return concise outcomes. Test changed scripts with meaningful success/failure cases; inspect evidence rather than treating process exit as acceptance. Do not initiate recording or unrelated installations as a validation side effect; follow the user's recording disposition.
4. If the same fix fails twice without new evidence, report the blocker and next diagnostic instead of repeating the same attempt. Keep scope, failures and missing checks visible. Do not create background monitors, schedules, commits, pushes or publications from retrospective approval alone.
5. Report each approved ID as implemented, already satisfied, partial or blocked, with actual validation and remaining risks. Leave unapproved recommendations unchanged. Explain any permission/automatic-review block precisely. State whether shared instructions or memory were actually changed. Suggest how a later retrospective can check recurrence, without claiming unmeasured savings.
