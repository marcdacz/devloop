# Demo contract v0.2

## Layout and pacing
Default 1920x1080, 30 fps, MP4 H.264. Choose duration from the behavior being demonstrated; a small smoke test may take 30–45 seconds. Do not pad a short scenario to reach a duration target. Use a consistent dark presentation shell, readable typography and a centered application window. Keep chapter label above the window and a persistent explanatory caption below it, outside the footage. Fit content without cropping important UI. Captions describe the current action and observed outcome, not speculative narration. Silent, without voiceover, by default.

Required order: brief title, agenda, feature scenes (browser/API/terminal/diff as relevant), concise summary. For a small smoke test, allow about 2–3 seconds for the title and agenda each, and 3–4 seconds for the summary. Include issue/title and revision. Show each relevant acceptance criterion and explicitly requested capture mode; omit irrelevant modes. Summarize verified and unresolved criteria separately. A connectivity command is terminal evidence; it does not substitute for requested backend/API evidence. If no application backend exists, use a clearly labelled synthetic local fixture when appropriate and report that scope.

## Bundled music
Music is disabled by default. An optional original CC0-1.0 background track is bundled at `skills/devloop-demo/assets/audio/jazz-piano-loop.ogg`: a 10.67 s seamless procedural jazz piano loop (see `PROVENANCE.md` and `LICENSE-CC0.txt` beside it; no attribution required). Demo configuration confines `music.path` to the artifact directory, so copy the asset into the artifact directory (e.g. `audio/jazz-piano-loop.ogg`) and enable it in the project or task config:

```toml
[demo.music]
enabled = true
path = "audio/jazz-piano-loop.ogg"
license = "CC0-1.0"
```

Defaults: music volume 0.2, ducking 0.5 (music gain 0.1 during narration, 0.2 otherwise). When narration is enabled, music ducks only during the actual narration intervals and returns to its base level afterwards; without narration it stays at a constant background level. The music track fades in over 0.8 s and fades out over 1.5 s, clamped to a quarter of the total duration each so fades never overlap badly on short videos; narration is never faded.

## Application windows
- Browser: label the surrounding shell — recognizable tab strip, navigation controls and URL bar — as presentation framing around the real viewport recording. The URL bar is presentation framing sourced from the manifest, not captured navigation proof; assert the real page URL and outcome separately.
- API: Postman-style window with method, actual sanitized URL, request headers/body, Send action, response status, measured duration and response body. Label a reconstructed evidence panel; it must be populated from a real request record, not imply that Postman itself was used. Keep request and response visible together when comparing them.
- Terminal: bounded terminal window with title bar, prompt, command and output area. Use a PTY recording when interactive behavior matters; otherwise label the panel as replayed actual command/output. Keep command and key output readable at the delivered size.

## Scene choreography and highlights
Each scene needs a visible action, execution boundary and observed result. Describe the actual behavior rather than simply displaying an application's final screen.
- Browser: establish the URL or relevant control, highlight it, perform the real navigation/click/fill, then move the highlight to the resulting UI. Use real interaction timing and observed locator bounds from the capture; align overlays with viewport scaling and letterboxing. Keep result highlights clear of the evidence they explain.
- API: show and highlight the payload first, activate Send, then reveal the captured response. The current theme transitions input directly to result; if an editorial pending state is added it must be labelled editorial. Highlight status and the response fields that prove the behavior, with a brief caption connecting input to output. Do not show the response before Send. Preserve measured request duration; if a fast response is held for explanation or a wait is shortened, label that editorial timing separately.
- Terminal: begin with an empty output area. Raw command arguments are never copied from the manifest; the prompt shows a sanitized command only when explicitly supplied, otherwise the placeholder `(command arguments not stored in capture)`. Highlight the shown command for roughly 1–1.5 seconds before execution. Then reveal real output in captured order and timing. Highlight a representative result and the final summary/exit status. Never show the command and completed response together at the beginning. If a recording has no per-line timing, label an ordered reveal as editorial playback rather than claiming it is live.
- Use a high-contrast outline plus a short text label, pointer or caption; color alone is insufficient. Focus on one target at a time. Highlights emphasize existing evidence and must never mask secrets or fabricate state. Privacy masking remains a separate pre-capture requirement.

## Pacing and review
- Budget by action and evidence, not output word count. With a long log, highlight the lines that establish the result and retain the full sanitized record separately instead of holding the entire log for reading.
- After the final result highlight, advance within about 1–2 seconds. Avoid unexplained static holds over 3 seconds; use longer holds only when the demonstrated behavior requires them, with a visible reason. Do not freeze footage to fill a scene.
- Keep execution timing separate from editorial lead-in and explanation holds. Record any speed change, omitted wait or final-frame hold in the result manifest.
- Inspect rendered frames at input-only, execution, first response and final highlight times for every scene. Verify window boundaries, visible captions, highlight position, readable payload/output, chronological response reveal and an uncluttered scene transition. Check playback around scene tails; reject a demo that spends most of its time on completed terminal output.
- Inspect transitions frame by frame as well as scene midpoints. Incoming content must start in its entrance state before its parent becomes visible; delayed GSAP `from()` tweens with `immediateRender: false` can expose the final state first, then hide it and cause a flash. Verify forward playback and seeking, with no unintended visible → hidden → visible cycle.
- Scope every branch of comma-separated animation selectors to its scene (`#scene .title, #scene .body`). Prefixing only the first branch also animates other scenes and can corrupt their entrance states. Transition checks must establish both a smooth entrance and full final visibility; a permanently hidden element is not a passing result.
- Keep footage, its application frame, captions and highlights coordinated at scene boundaries. A root-level timed video needs its own transition envelope to match the surrounding window, and must remain available through that envelope. End the scene transition within the real clip duration; avoid a blank viewport between media end and scene exit. Check rendered frames immediately before and after media start/end, not only the HTML preview.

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
Use relative paths confined to the artifact directory. Supported scene types: browser, api, terminal, diff. Each scene should include its input, execution and result beats, highlight targets and intended duration. The render result JSON records status, output, per-scene cache status, `media_verified` and the result path; per-criterion narrative evidence lives in the task/evidence note and capture manifests. Distinguish native application capture from presentation shells and replayed evidence panels. A required demo is blocked if relevant criteria or explicitly requested modes lack evidence, captures fail, redaction is unresolved or MP4 validation fails.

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
