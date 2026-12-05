---
name: devloop-plan
description: Spike backend or frontend changes, record concrete contracts or Storybook designs, and derive implementation tasks with feature-scoped dependency diagrams.
---

# Spike before implementation
Read the request, applicable project rules, existing code and design system. Use the project's designated planning and task store; when it uses a private Obsidian vault, write there. Do not put private plans into public repositories, issues, PRs or artifacts. No new skill creation is implied by this workflow.

Treat a spike as a task with a bounded question, deliverables, numbered acceptance criteria and an output planning document. Inspect current behavior before proposing changes. For a new system, explicitly state that no current implementation exists. Distinguish measured findings from proposals. Experiments and Storybook prototypes may be authored in a designated private workspace; do not implement production changes during a spike.

## Backend spike
Read [backend-spike.md](references/backend-spike.md). The output planning document must contain:
- Explicit database table and column descriptions, constraints, relationships, indexes, and migration/rebuild implications for affected persistence.
- API endpoints or actual command interfaces, with sample requests and responses, including errors.
- Worked current-versus-proposed examples of backend behavior using the same concrete inputs.
- Validation strategy, open decisions, risks and implementation task breakdown.
Mark unaffected sections not applicable with a reason. Do not invent HTTP endpoints for an IPC-only application.

## Frontend spike
Read [frontend-spike.md](references/frontend-spike.md). The main deliverable is a runnable Storybook experience made from reusable components, supported by the planning document. Search the existing component library before introducing components. Show the main journey, responsive behavior and applicable interaction states with realistic mocks. Record how approved components will become production components without a separate throwaway UI.

## Derive and maintain implementation tasks
Read [feature-tasks.md](references/feature-tasks.md). Each spike produces linked implementation tasks with stable IDs, complete acceptance criteria, dependencies, validation methods and demo scenarios. Keep a separate Mermaid task breakdown for each mini feature. Update node statuses and links when tasks change; a new feature gets a new breakdown. Never accumulate the entire roadmap into one diagram.

Implementation begins only after the required spike/design is explicitly approved. Record the owner and approved revision; changes to scope or contracts require renewed approval of the affected work. A request to investigate is not approval to implement. Unknowns remain visible rather than silently becoming commitments.
