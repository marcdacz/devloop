---
name: devloop-demo
description: Produce an evidence-based captioned video walkthrough of an implemented feature using real browser, API, terminal and Git diff captures.
---

# Produce authorised demo evidence

Use only when a recording is explicitly required and authorised. Deliver a locally rendered MP4; inspect evidence before completion or publication. This skill does not impose recording.

Resolve disposition before preparation, recorder setup, permission request or capture: required (agent or owner-performed), waived or deferred. Ask unless explicitly authorised. Record waivers and agreed verification; deferred required video remains incomplete. If waived or deferred, stop without setting up tools. If owner-performed, stop recorder setup and follow [references/capture-procedure.md](references/capture-procedure.md). After one unsuccessful setup attempt, report blocker and alternative rather than looping.

## Procedure
1. Read `AGENTS.md` and approved plan; select scenarios covering relevant criteria and requested modes. Write `demo/manifest.json` before capture; see [references/demo-contract.md](references/demo-contract.md); each scene shows action → execution → observed result.
2. Use isolated services and synthetic fixtures; never production accounts, data, credentials or endpoints; install or transmit nothing externally without approval.
3. Capture actual behavior via an opt-in adapter, never an ordinary test side effect. Browser footage proves browser behavior only; native picker, window lifecycle and packaged/offline claims need native evidence. Redact before saving; discard unsafe footage and recapture with safe fixtures. See [references/capture-procedure.md](references/capture-procedure.md).
4. Select the dark (default) or light theme preset, with project token overrides where approved. Compose with HyperFrames using its installed official authoring skill and pinned CLI. Highlight input before execution, then reveal and highlight the actual result; use real assets, HTML panels and deterministic captions. Backend/API scenes need a Postman-style request/response panel from real sanitized requests; terminal alone is insufficient. Never simulate success.
5. Lint, render and inspect pacing, framing, captions, assets and key frames; verify MP4 with ffprobe; tighten pacing, never pad. Record per-criterion evidence, paths, failures and render status in the task/evidence note and the render result; report gaps truthfully. A render is not a passed demo. Detail: [references/capture-procedure.md](references/capture-procedure.md).

## Privacy and `.demoignore`
Read root `.demoignore` before capture. Obtain owner approval before changing the project policy. Apply built-in secret exclusions plus project rules; project rules cannot weaken defaults ([references/demoignore.md](references/demoignore.md)). Enforce in adapters before persistence, model handoff, rendering or sharing. Fail closed on invalid rules, unsupported types or uncertain redaction. Mask browser video before recording; discard unsafe recordings; never rely on post-render overlays.

## Completion evidence
Record video and manifest in task evidence or ignored artifacts; link from the private task note with revision and criterion evidence. Keep private plans, future feature names and diagrams out of public demos. Backend demos show actual API/IPC/CLI or database effects; frontend demos show real interactions; diff-only or synthetic animation is insufficient. Inspect playback before marking coverage complete. Missing tools or unsafe recordings leave coverage incomplete; never substitute an unlabelled mock. Waivers satisfy only recording and are never silent. Owner-performed capture stays open until playback is inspected; never drive or record the native app.

No automatic upload, push, PR or publication; no source edits to fake behavior; no AI-generated footage as actual behavior; no demo substitutes for tests or independent review. Render locally by default; stop on missing tools, unsafe data or unverified criteria.

Follow approved project routing; this skill specifies no model or harness. Owner-controlled escalation requires explicit approval; never silently upgrade or fallback.
