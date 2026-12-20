# Capture procedure and owner-performed capture

## Capture adapters and composition
Capture each scenario using the appropriate adapter, through a separate opt-in command, never as a side effect of ordinary tests:

- **Browser**: DevLoop `BrowserCapture` uses Playwright with a clean context, real interactions and masked still frames (input, action and result); recorded video is used only when separately authorised. Close the context to finalize. Assert the expected outcome.
- **API**: execute real HTTP requests against the local service. Record sanitized method, URL, headers, body, response, status and measured duration. Render the evidence in a Postman-style HTML panel.
- **Terminal**: execute actual commands using argument arrays, bounded timeouts and a controlled environment. Record output, exit status and timestamps. Use a PTY recorder when interactive behavior matters; otherwise render real output with timing.
- **Diff**: obtain actual Git diff against the explicit base, including relevant uncommitted changes when applicable. Show only key hunks with file paths and explanations. Do not invent code.

Redact secrets and personal data before rendering or saving shareable captures. If browser footage cannot be safely redacted, discard it and recapture using safe fixtures.

Compose the video with HyperFrames using its installed official authoring skill and pinned CLI version. Frame browser, API and terminal evidence in recognizable application windows. Show and highlight the input before execution; reveal and highlight the actual result afterward. Use real capture assets, HTML panels and deterministic captions. Backend/API scenes require a Postman-style request/response panel; terminal output alone does not cover an explicitly requested API scene. Do not simulate successful results.

Lint, render and inspect the resulting video. Check duration, dimensions, scene coverage, caption readability, safe margins and asset integrity. Inspect frames before execution, at response reveal and at the result highlight; watch transitions and scene tails for early output, misplaced highlights and idle holds. Verify the MP4 with ffprobe or equivalent. Tighten pacing instead of padding to a target length. Record per-criterion evidence, artifact paths, capture failures and render status in the task/evidence note and render result. Report blocked or incomplete coverage truthfully; do not mark the demo passed merely because rendering succeeded. See [demo-contract.md](demo-contract.md) for layout, choreography, highlights, pacing and manifest schema.

## Owner-performed capture
The owner may take the native demo themselves, typically where capture needs UI control the agent lacks. Record the disposition as required and owner-performed with the owner and date; it is neither a waiver nor deferred, and the requirement stays open until the footage is inspected. Prepare rather than record:

- a scene script in the evidence directory mapping every scene to its criterion, with the exact commands, expected result and capture instruction;
- a fixture generator script beside it, run once so the take uses known synthetic inputs;
- reversible commands with backup and restore around any destructive scene.

Tell the owner to show a refusal, such as a launch the OS blocks, instead of altering the artifact until it runs. After the take, inspect playback, map scenes to criteria, record the revision and every scene the footage does not prove, and keep those criteria partial. Storing the owner's file is not acceptance, and the agent must not drive or record the native app when the owner has taken that role.
