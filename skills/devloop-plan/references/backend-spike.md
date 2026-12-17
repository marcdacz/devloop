# Backend spike output

Use a planning document in the designated private task store. Include the task ID, bounded question, current implementation references, proposed behavior, decision status and reproducible findings.

## Database specification
For every new or changed table, provide its purpose and a column table:

| Column | Type | Nullable/default | Keys and constraints | Description |
| --- | --- | --- | --- | --- |

Describe relationships and delete/update behavior, indexes and their intended queries, transaction boundaries, migration/backfill or explicit rebuild strategy, compatibility and recovery. Distinguish proposed schema from existing schema. Include example rows where useful. State with a reason when persistence is unaffected.

## Identity and registration
- A catalog keyed by relative path assumes one registered root. Allow nested or overlapping roots and a single file acquires two identities and double counts in every query. Decide reject-versus-union explicitly, name the error the UI receives, and say what the user does next when the folder he wanted is the one rejected.
- Never persist a platform handle as identity — browser `File`, `blob:` URL, security-scoped bookmark, open descriptor. Persist path-derived keys plus the facts needed to diagnose a missing source, and re-derive access on each launch.
- Keep the accepted file-type set in one explicit constraint or allowlist, matched one way only (extension or content, not both). Keep "indexed" separate from "renderable": different claims, verified by different tasks.
- Make interruption a recorded fact, not an inference. A scan or import run row still open at startup is a crashed run, and recovery reads that row rather than guessing from counts.

## API or command specification
For every new or changed interface, specify method/path for HTTP or command/tool name for IPC/CLI/MCP, purpose, inputs, validation, access rules, output and failure behavior. Include concrete sample request payloads and successful and representative error responses. Include status codes for HTTP; for other transports use their actual result/error contract. Cover pagination, cancellation, retries and idempotency when relevant. Identify consumers and compatibility implications. Do not present illustrative endpoints as implemented APIs.

## Worked examples
Use the same input or fixture to show:
1. Current sequence and actual output or side effects, supported by code or observations.
2. Proposed sequence, output and side effects, explicitly labelled proposed.
3. Why the difference satisfies the requirement, with edge/failure behavior.

For a greenfield change, label the baseline absent rather than inventing an existing result. Use synthetic data. Include examples for meaningful backend logic changes even when no database or API changes occur.

## Handoff
List the implementation tasks derived from the spike, acceptance criteria, dependencies, validation commands or methods, demo scenarios, unresolved decisions and risks. Link the mini-feature breakdown. Obtain explicit approval of the plan revision before dependent production implementation.

## Presentation and verification boundaries
Keep one current document under a stable filename and use Git for revisions. Start with a concise outcome/scope/decision. Explain each interface before separate fenced request, successful response and error examples; keep payloads out of tables. Give worked scenarios named inputs, current behavior, proposed steps and expected results. Check related platform/layout constraints together and distinguish browser evidence from native behavior. Record recording disposition separately from the scenarios to verify; scenario planning does not authorise capture preparation.
