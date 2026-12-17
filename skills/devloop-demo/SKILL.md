---
name: devloop-demo
description: Produce an evidence-based captioned video walkthrough of an implemented feature using real browser, API, terminal and Git diff captures.
---

# Objective
Create a locally rendered MP4 that allows a reviewer to understand and verify an implemented feature without running the application. Run after technical validation and code review; inspect capture evidence before final completion and PR publication. Use this procedure when a backend or frontend recording is explicitly required and authorised for the task. It does not impose recording on every implementation task.

# Inputs
- Approved plan and acceptance criteria with stable IDs.
- Current worktree, explicit base ref and implementation commit or diff hash.
- Validation and review results.
- Project-specific startup, fixture, teardown and demo commands.

# Procedure
0. Resolve recording disposition before any preparation, recorder configuration, permission request or capture: required (agent-captured or owner-performed), waived or deferred. Ask the owner unless already explicitly authorised for this task. Record explicit waivers and agreed verification; leave deferred required video incomplete. If waived/deferred, stop this capture workflow without setting up tools. If owner-performed, stop recorder setup and follow the preparation steps under Owner-performed capture. Prefer an existing project capture command. After one unsuccessful capture-tool setup attempt, report the blocker and a concrete alternative; do not start an open-ended recorder setup loop.
1. Read applicable AGENTS.md and the approved plan. Select observable scenarios covering each relevant acceptance criterion and every explicitly requested capture mode. Write demo/manifest.json before capture; read [the demo contract](references/demo-contract.md) for window framing, action/result sequencing, highlights and pacing. Plan each scene as action → execution → observed result; identify the evidence areas to highlight and when to leave the scene.
2. Use isolated local services and synthetic fixtures. Never use production accounts, data, credentials or endpoints. Do not install dependencies or transmit artifacts externally without approval.
3. Capture each scenario using the appropriate adapter. Browser footage establishes browser behavior only; native picker, window lifecycle and packaged/offline claims require native evidence. Run capture through a separate opt-in command, never as a side effect of ordinary tests:
   - Browser: use Playwright with Chrome (channel chrome if installed), a clean context, real interactions and recorded video. Close the context to finalize footage. Assert the expected outcome.
   - API: execute real HTTP requests against the local service. Record sanitized method, URL, headers, body, response, status and measured duration. Render the evidence in a Postman-style HTML panel.
   - Terminal: execute actual commands using argument arrays, bounded timeouts and a controlled environment. Record output, exit status and timestamps. Use a PTY recorder when interactive behavior matters; otherwise render real output with timing.
   - Diff: obtain actual Git diff against the explicit base, including relevant uncommitted changes when applicable. Show only key hunks with file paths and explanations. Do not invent code.
4. Redact secrets and personal data before rendering or saving shareable captures. If browser footage cannot be safely redacted, discard it and recapture using safe fixtures.
5. Compose the video with HyperFrames using its installed official authoring skill and pinned CLI version. Frame browser, API and terminal evidence in recognizable application windows. Show and highlight the input before execution; reveal and highlight the actual result afterward. Use real capture assets, HTML panels and deterministic captions. Backend/API scenes require a Postman-style request/response panel; terminal output alone does not cover an explicitly requested API scene. Do not simulate successful results.
6. Lint, render and inspect the resulting video. Check duration, dimensions, scene coverage, caption readability, safe margins and asset integrity. Inspect frames before execution, at response reveal and at the result highlight; watch transitions and scene tails for early output, misplaced highlights and idle holds. Use ffprobe or equivalent to verify the MP4. Tighten pacing instead of padding to a target length.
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

## Task completion evidence
Record the video and manifest in the designated task evidence store or ignored local artifact directory. Link them from the private task note with the implementation revision and per-criterion evidence. Do not copy private plans, future feature names or task dependency diagrams into public demos. Backend demos show actual API requests, IPC/CLI commands or database effects using synthetic fixtures; frontend demos show real interactions. A diff-only video is insufficient. Inspect playback and observable results before marking demo coverage complete. Missing tools or unsafe recordings leave required demo coverage incomplete; never replace required video with an unlabelled mock. An explicit owner waiver with agreed alternative verification satisfies the recording requirement only; never waive it silently.

## Owner-performed capture
The owner may take the native demo themselves, typically where capture needs UI control the agent lacks. Record the disposition as required and owner-performed with the owner and date; it is neither a waiver nor deferred, and the requirement stays open until the footage is inspected. Prepare rather than record:
- a scene script in the evidence directory mapping every scene to its criterion, with the exact commands, expected result and capture instruction;
- a fixture generator script beside it, run once so the take uses known synthetic inputs;
- reversible commands with backup and restore around any destructive scene.

Tell the owner to show a refusal, such as a launch the OS blocks, instead of altering the artifact until it runs. After the take, inspect playback, map scenes to criteria, record the revision and every scene the footage does not prove, and keep those criteria partial. Storing the owner's file is not acceptance, and the agent must not drive or record the native app when the owner has taken that role.

## Assigned model and effort
Before substantive work, read the current task/project's approved model-routing policy and state the work category and assigned model/effort. Verify actual chat settings when observable. If mismatched, request the matching picker setting or an authorised handoff; do not claim these instructions switched the current chat. Honour explicit task-specific owner overrides. Use explicit model/effort on authorised launches and record escalation reasons. This skill does not impose a model on unrelated projects.
