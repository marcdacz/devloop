# Contract proposal

Use this shape when a task needs a new or changed interface — command, event, payload field, error code, table, column, index or migration — that the approved plan does not settle. It is a request for approval, not a design record: keep it under two pages and make every open decision pickable.

## Header

- Status line that cannot be misread: `PROVISIONAL — not approved, not settled`.
- Links: approved plan and its hash, the task, the worktree/branch, the amendment list that already applies.
- One sentence on why the proposal exists: which need the plan left open.

## Schema impact

Say it first and say "none" when it is none. If there is an impact, list table, column, type, nullability, constraint, index and migration step, plus how existing rows are backfilled. Map each new need to an existing column before proposing a new one; a new column for a counter that the payload can carry is a schema decision nobody asked for.

## Commands or endpoints

One subsection per interface, each with: purpose (one line), **request**, **success**, **representative error** — separate indented or fenced blocks, valid JSON, no payloads inside table cells. Follow with a short validation table (field, rule, failure code) and the concurrency/lifetime rules: what happens on a second call, a cancel, a superseded job, a late reply.

Do not invent an acknowledgement shape when a start frame can serve as the accepted result. Do not add an error code when an approved one already covers the case; say which approved code you are using for the first time and why the alternatives are worse.

## Events and streaming

When progress is involved, show one frame of each kind, state which fields are counters only, and state the payload rule that keeps names, paths and bytes off the wire. Say what the transport is over the real IPC versus the private harness.

## Accounting semantics

A table of every counter with its exact meaning, then the terminal states and what promotes `partial` versus `completed`. Policy skips and genuine failures must not collapse into one bucket, or the owner cannot tell a healthy scan from a damaged one.

## Worked scenarios

At least one full scenario and one failure or cancellation scenario. Each: named fixture (literal tree), the calls in order, the expected terminal counters, and a table of expected rows or payload values. Use the same numbers throughout; a worked example whose totals disagree with its own row table is worse than none.

## Decisions needing a yes/no

Numbered, one line each, each with the recommendation and its cost. Group the mechanical ones so the owner is not asked eleven questions — but keep any decision that changes what the product does visible on its own line.
