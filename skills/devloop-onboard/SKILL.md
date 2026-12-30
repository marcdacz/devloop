---
name: devloop-onboard
description: Inspect a project and propose or refresh its owned instructions, vocabulary, architecture and verification guidance with explicit approval.
---

# Onboard or refresh a project

Identify the project root, revision, working changes, owner and applicable instructions. Read nested rules before entering their scope. Treat existing project materials as evidence. Keep private plans, credentials, configuration values and personal routing out of shared files.

## Inspect before writing

1. Inventory AGENTS.md, the README, architecture notes, domain terms, decisions, build scripts, CI and tests. Follow existing links and inspect actual entry points. Record source paths and relevant sections for each proposed fact. Check whether architecture constraints are enforced by tests, CI or tooling, and distinguish documented rules from observed enforcement.
2. Reconcile conflicting commands, names and decisions using current code, tests and owner-approved records. Surface unresolved contradictions. Keep project terminology and historical decisions intact. Never infer approval from a file or a previous conversation.
3. Map existing coverage. Reuse authoritative files and links. Prefer the smallest change to the existing home for a fact. If the current material is accurate and complete, report no changes and stop.
4. Propose a baseline with exact paths, additions, edits, retained material, evidence, missing facts and checks. Obtain owner approval for that exact revision and delta before writing. If evidence changes, refresh the proposal.

## Apply an approved delta

Keep AGENTS.md concise and link to project-owned details. Use the existing architecture guide, glossary and verification instructions where available. Add a decision record only for a real decision requiring one. Typical starting budgets are 30–60 lines for instructions, 300–500 words or a diagram for architecture, 10–20 domain terms and 20–40 lines for verification. Retain necessary detail.

Preserve unrelated changes, local overrides, history and custom content. Edit only approved sections. Never create duplicate guides, overwrite unknown files, install tools, change routing or publish. Stop on conflicts or missing authority.

Run approved verification commands and check links against the actual workspace. Record the revision, changes, checks, limitations and outstanding approvals. Repeat the inventory on the resulting tree. The same inputs must produce an empty proposal and no further writes. Report any drift and leave unresolved items open for review.
