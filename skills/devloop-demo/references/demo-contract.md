# Demo contract v0.1

## Layout and pacing
Default 1920x1080, 30 fps, MP4 H.264, 60–180 seconds where practical; extend for meaningful coverage rather than rushing. Use a consistent dark presentation shell, readable typography and a centered capture panel. Keep chapter label above the panel and a persistent explanatory caption below it, outside the footage. Fit content without cropping important UI. Captions describe the action and observed outcome, not speculative narration. No voiceover by default.

Required order: title (3–5s), agenda (5–8s), feature scenes (browser/API/terminal/diff as relevant), summary (5–10s). Include issue/title and revision. Show each relevant acceptance criterion; omit irrelevant capture modes. Summarize verified and unresolved criteria separately.

## Manifest
Store artifacts under .devloop/<task-id>/demo/ (ignored by Git in consuming projects).
Suggested files: manifest.json, result.json, captures/, composition/, demo.mp4.

Manifest example:
```json
{
  "version": 1,
  "task_id": "142",
  "title": "Search photos",
  "base_ref": "main",
  "revision": "resolved-commit-or-diff-hash",
  "criteria": ["AC-1"],
  "scenes": [
    {"id":"search","type":"browser","criteria":["AC-1"],"caption":"Search returns matching photos","asset":"captures/search.json","focus":[{"target":"frame:1","effect":"zoom"}]}
  ]
}
```
Use relative paths confined to the artifact directory. Supported scene types: browser, api, terminal, diff. Result records each scene's observed outcome, capture status, assertions, evidence path, covered criteria, redaction check, and renderer status. A required demo is blocked if relevant criteria lack evidence, captures fail, redaction is unresolved or MP4 validation fails.

## Tooling
- Playwright: https://playwright.dev/docs/videos
- HyperFrames: https://hyperframes.app/docs/1-startup/2-quickstart
- HyperFrames CLI: https://hyperframes.app/docs/5-packages/cli
- FFmpeg/ffprobe for media inspection.
- API and terminal panels are rendered from actual sanitized execution records, not screenshots of a mocked tool.
- Pin versions in implementation; this specification does not install tools or implement adapters.

## Privacy
Use localhost, synthetic data, disposable services, sanitized logs and isolated browser profiles. Exclude authorization headers, cookies, tokens and secrets. Do not publish raw captures by default. Do not expose public URLs or upload recordings without explicit approval.

Apply the root `.demoignore` policy before capturing or storing evidence. Record policy hash and redaction status in result.json without storing sensitive values. See demoignore.md. Missing project policy uses mandatory defaults; unsafe or unverified scenes are blocked.

## Approved cinematic focus design
Use the approved dark, 1080p/30fps preview as the visual baseline. Keep the chapter indicator and captions fixed outside the capture panel. Start with full context, smoothly zoom/pan to the action, hold on the result, then reset before the next scene. Default target zoom is 150% (clamped to fit the whole target); use subtle spotlighting and background dimming. No voiceover by default.
Every feature scene requires one or more focus steps: browser `frame:N` with recorded element geometry, API `request.body`, `request.url`, `response.status` or `response.body`, terminal `lines:2-4` or `result`, diff `hunk:1`. Terminal line and diff hunk numbering starts at one; browser frames start at zero. A focus step has `target`, `effect` (zoom or spotlight) and optional `hold_seconds` (1–10, default 3).
Manifest version 1 uses top-level `criteria` (all expected acceptance criterion IDs), and each scene references a sanitized JSON capture record under captures/ with its own criteria and focus steps. Browser evidence references masked PNG frames and their SHA-256 digests; no raw continuous recording. Compile before rendering, reject invalid references, and report unmapped criteria separately. Compilation never certifies privacy or authorizes publication. Renderer must independently verify asset integrity at use time and preserve the publication gate.
