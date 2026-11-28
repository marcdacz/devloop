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
  "scenes": [
    {"id":"search","type":"browser","criteria":["AC-1"],"caption":"Search returns matching photos","asset":"captures/search.webm"}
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
