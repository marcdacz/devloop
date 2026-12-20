# Capability probes

When a criterion or UI promise depends on whether the target platform actually renders, decodes or accepts something, settle it with one bounded probe instead of hedging in the plan or deferring it to a later task. Run a throwaway script against the real runtime — the actual webview, decoder, CLI or OS API — with synthetic inputs, print the measured result, and keep it out of production code. Record the probe's limits beside its result: which inputs were synthetic, which cases were not exercised. A hedge that a ten-minute probe can settle is a planning defect; it pushes a scope decision into a later feature on grounds nobody checked. A positive probe can delete planned work; a negative one can create it. Either way, replace "may not render" with the measurement.

## Webview image decoding
Load fixtures into a real `WKWebView` inside an `<img>` and read `naturalWidth`; zero means the decoder refused the format. Two maintained scripts exist:

- [../scripts/probe-webkit-image-decode.swift](../scripts/probe-webkit-image-decode.swift) builds with swiftc and reports `decoded <width>px` or `REFUSED` per file; exit 1 if any file was refused.
- [../../devloop-validate/scripts/wkwebview_format_probe.swift](../../devloop-validate/scripts/wkwebview_format_probe.swift) runs with `swift` and reports decoded width or `FAILED`; exit 1 on failure.

Generate fixtures with a platform tool (`sips -s format heic <png> --out <heic>`) so the container is genuine rather than hand-rolled. Record the limits with the result: a synthetic single-image container is not a camera file with auxiliary images, only the passed formats and OS build are covered, and unprobed formats stay unclaimed. Re-check one real device file in the UI task.

## Desktop byte transport
Probe from an isolated copy using the application's pinned workspace lockfile and real webview, not a freshly resolved scratch dependency graph. Send a known synthetic byte sequence through the actual host response type; assert the renderer's value type, exact length and byte contents. Verify listener permissions on the production capability separately. A transport pass does not establish real-file access, image decoding or packaged-app behaviour.
