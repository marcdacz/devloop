# Backend spike output

Use a planning document in the designated private task store. Include the task ID, bounded question, current implementation references, proposed behavior, decision status and reproducible findings.

## Database specification
For every new or changed table, provide its purpose and a column table:

| Column | Type | Nullable/default | Keys and constraints | Description |
| --- | --- | --- | --- | --- |

Describe relationships and delete/update behavior, indexes and their intended queries, transaction boundaries, migration/backfill or explicit rebuild strategy, compatibility and recovery. Distinguish proposed schema from existing schema. Include example rows where useful. State with a reason when persistence is unaffected.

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
