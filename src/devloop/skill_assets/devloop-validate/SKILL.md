---
name: devloop-validate
description: Verify every implementation acceptance criterion, required demo video and applicable Definition of Done check against current revision evidence.
---

# Verify implementation evidence
Read applicable project rules, task, approved source spike/design revision and required checks. Retrieve them from the designated private store when applicable. Map every acceptance criterion to real evidence and the actual current implementation revision. Execute configured checks; report actual outcomes. Never invent evidence, weaken validation or treat a successful process exit as acceptance.

Every implementation task requires a demo video, backend or frontend. Verify that it exists and plays, reflects actual execution of this revision, covers the task's observable outcomes and is safe for its intended audience. Check the recording and its evidence manifest, not only a filename or render exit code. Report gaps and keep them blocking. API/CLI/database recordings are valid backend demos; code-diff-only videos do not establish behavior.

Check all criteria and applicable Definition of Done requirements, including required approvals and review. Non-applicable checks need a reason; mandatory task criteria cannot be skipped without an approved scope change. A missing or failed required check, criterion or video blocks done/PR-ready status. Update private task evidence and the feature diagram/table consistently. A passed validation report does not itself grant push, publication or merge permission.
