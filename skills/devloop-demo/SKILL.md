---
name: devloop-demo
description: Produce an evidence-based captioned video walkthrough of an implemented feature using real browser, API, terminal and Git diff captures.
---

# Objective
Create a locally rendered MP4 that allows a reviewer to understand and verify an implemented feature without running the application. Run after validation and review, before PR publication when the workflow requires a demo.

# Inputs
- Approved plan and acceptance criteria with stable IDs.
- Current worktree, explicit base ref and implementation commit or diff hash.
- Validation and review results.
- Project-specific startup, fixture, teardown and demo commands.

# Procedure
1. Read applicable AGENTS.md and the approved plan. Select observable scenarios covering each relevant acceptance criterion. Write demo/manifest.json before capture; see references/demo-contract.md.
2. Use isolated local services and synthetic fixtures. Never use production accounts, data, credentials or endpoints. Do not install dependencies or transmit artifacts externally without approval.
3. Capture each scenario using the appropriate adapter:
   - Browser: use Playwright with Chrome (channel chrome if installed), a clean context, real interactions and recorded video. Close the context to finalize footage. Assert the expected outcome.
   - API: execute real HTTP requests against the local service. Record sanitized method, URL, headers, body, response, status and measured duration. Render the evidence in a Postman-style HTML panel.
   - Terminal: execute actual commands using argument arrays, bounded timeouts and a controlled environment. Record output, exit status and timestamps. Use a PTY recorder when interactive behavior matters; otherwise render real output with timing.
   - Diff: obtain actual Git diff against the explicit base, including relevant uncommitted changes when applicable. Show only key hunks with file paths and explanations. Do not invent code.
4. Redact secrets and personal data before rendering or saving shareable captures. If browser footage cannot be safely redacted, discard it and recapture using safe fixtures.
5. Compose the video with HyperFrames using its installed official authoring skill and pinned CLI version. Follow references/demo-contract.md. Use real capture assets, HTML panels and deterministic captions. Do not simulate successful results.
6. Lint, render and inspect the resulting video. Check duration, dimensions, scene coverage, caption readability, safe margins and asset integrity. Use ffprobe or equivalent to verify the MP4.
7. Write a result manifest with per-criterion evidence, artifact paths, capture failures and render status. Report blocked or incomplete coverage truthfully. Do not mark demo as passed merely because rendering succeeded.

# Constraints
- No automatic upload, push, PR, or publication.
- No modification of application source to fake demo behavior.
- No AI-generated footage presented as actual behavior.
- Keep capture scripts reproducible and use local rendering by default.
- Do not claim a demo substitutes for tests or independent review.
- Stop and report missing tools, unsafe data or unverified criteria.

## .demoignore policy
Read the project's root .demoignore before any capture. Apply built-in mandatory secret exclusions plus project rules; project rules cannot weaken defaults. The format is described in references/demoignore.md. Enforce rules in capture adapters before persistence, model handoff, rendering or sharing. Fail closed on invalid rules, unsupported capture types, or uncertain redaction. Use synthetic fixtures and isolated profiles even when an ignore file exists. Browser video must be masked before recording starts; discard any unsafe recording. Never rely on post-render overlays to remove secrets.
