import copy
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from devloop.demo_capture import Capture
from devloop.demo_theme import (
    DEFAULT_THEME,
    DemoThemeError,
    build_composition,
    escape_text,
    scene_beats,
    theme_css,
    validate_theme,
)


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        payload = json.dumps({
            "result": "ok",
            "html": "<script>alert('x')</script>",
            "password": "SENTINEL",
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Set-Cookie", "SENTINEL")
        self.end_headers()
        self.wfile.write(payload)


class ThemeTests(unittest.TestCase):
    def test_browser_focus_uses_validated_frame_and_separate_zoom_layer(self):
        from devloop.demo_theme import _browser_html
        import struct
        with tempfile.TemporaryDirectory() as folder:
            frame = Path(folder) / "frame.png"
            frame.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + struct.pack(">II", 100, 50))
            scene = {"comp_id": "scene-browser", "duration": 4,
                     "beats": scene_beats(4)}
            rect = {"x": 10, "y": 10, "width": 20, "height": 10}
            record = {"passed": True, "focus": {"viewport": {"width": 100, "height": 50},
                                                "action": rect, "result": rect}}
            body, script = _browser_html(scene, record, True, [{"source": frame}], ["frame.png"])
            self.assertIn('class="target-outline target-action"', body)
            self.assertIn('shot-action .browser-frame', script)
            self.assertIn('shot-action .target-outline', script)
            self.assertNotIn('shot-action", {scale:', script)
            record["focus"]["viewport"]["width"] = 101
            with self.assertRaises(DemoThemeError):
                _browser_html(scene, record, True, [{"source": frame}], ["frame.png"])
            body, _ = _browser_html(scene, {"passed": True}, True, [{"source": frame}], ["frame.png"])
            self.assertNotIn('target-outline', body)

    def test_light_preset_and_override(self):
        theme = validate_theme({"violet": "#123456"}, preset="light")
        self.assertEqual(theme["violet"], "#123456")
        self.assertEqual(theme["surface"], "#FFFFFF")
        with self.assertRaises(DemoThemeError):
            validate_theme(preset="unknown")

    def test_preset_text_contrast(self):
        def luminance(color):
            rgb = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
            linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
            return sum(a*b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))
        def contrast(a, b):
            low, high = sorted((luminance(a), luminance(b)))
            return (high + 0.05) / (low + 0.05)
        for preset in ("dark", "light"):
            theme = validate_theme(preset=preset)
            for foreground, background in ((theme["foreground"], theme["canvas"]),
                                           (theme["muted"], theme["surface"]),
                                           ("#FFFFFF", theme["violet"]),
                                           (theme["canvas"], theme["cyan"]),
                                           (theme["canvas"], theme["rose"])):
                self.assertGreaterEqual(contrast(foreground, background), 4.5, (preset, foreground, background))

    def test_default_theme_matches_audited_tokens(self):
        self.assertEqual(DEFAULT_THEME, {
            "canvas": "#03050C", "surface": "#161528", "raised": "#1F1D33",
            "violet": "#8F3FF2", "cyan": "#19C8DE", "rose": "#F65693",
            "foreground": "#F6F4FB", "muted": "#B8B3C7", "font": "Inter",
        })
        result = validate_theme(None)
        self.assertEqual(result, DEFAULT_THEME)
        self.assertIsNot(result, DEFAULT_THEME)

    def test_override_works_and_invalid_values_fail(self):
        theme = validate_theme({"canvas": "#101010", "violet": "#112233", "font": "Outfit"})
        self.assertEqual(theme["canvas"], "#101010")
        self.assertEqual(theme["violet"], "#112233")
        self.assertEqual(theme["font"], "Outfit")
        self.assertEqual(theme["cyan"], DEFAULT_THEME["cyan"])
        css = theme_css({"canvas": "#101010", "font": "Outfit"})
        self.assertIn("--demo-canvas: #101010;", css)
        self.assertIn('--demo-font: "Outfit", sans-serif;', css)
        self.assertIn('local("Outfit")', css)
        for bad in (
            {"canvas": "#fff"}, {"canvas": "red"}, {"canvas": "url(x)"},
            {"canvas": "#03050C; background:url(x)"}, {"font": 'Inter"; color:red'},
            {"font": "Inter<script>"}, {"shadow": "#000000"}, {"canvas": 123},
        ):
            with self.assertRaises(DemoThemeError):
                validate_theme(bad)
        with self.assertRaises(DemoThemeError):
            validate_theme(["not", "mapping"])

    def test_default_theme_css_uses_bundled_inter_assets(self):
        css = theme_css(None)
        for token in ("--demo-canvas: #03050C;", "--demo-surface: #161528;",
                      "--demo-raised: #1F1D33;", "--demo-violet: #8F3FF2;",
                      "--demo-cyan: #19C8DE;", "--demo-rose: #F65693;",
                      "--demo-foreground: #F6F4FB;", "--demo-muted: #B8B3C7;"):
            self.assertIn(token, css)
        self.assertIn('url("assets/fonts/Inter-400.woff2")', css)
        self.assertIn('url("assets/fonts/Inter-700.woff2")', css)
        root = Path(__file__).resolve().parents[1]
        fonts = root / "skills" / "devloop-demo" / "assets" / "fonts"
        for name in ("Inter-400.woff2", "Inter-700.woff2", "OFL-inter.txt", "PROVENANCE.md"):
            self.assertTrue((fonts / name).is_file(), name)
        self.assertIn("SIL OPEN FONT LICENSE", (fonts / "OFL-inter.txt").read_text(encoding="utf-8"))
        self.assertIn("hyperframes@0.10.46", (fonts / "PROVENANCE.md").read_text(encoding="utf-8"))

    def test_escape_text(self):
        value = escape_text('</div><script>alert("x")</script> & more')
        self.assertIn("&lt;/div&gt;&lt;script&gt;", value)
        self.assertIn("&quot;x&quot;", value)
        self.assertIn("&amp;", value)
        self.assertNotIn("<script>", value)
        self.assertEqual(escape_text(None), "None")

    def test_scene_beats_are_ordered_and_bounded(self):
        for duration in (2.8, 4, 6, 7, 12.5):
            beats = scene_beats(duration)
            input_, action, result = beats["input"], beats["action"], beats["result"]
            self.assertEqual(beats["duration"], float(duration))
            self.assertGreaterEqual(input_["start"], 0)
            self.assertLess(input_["start"], input_["end"])
            self.assertEqual(input_["end"], action["start"])
            self.assertLess(action["start"], action["end"])
            self.assertEqual(action["end"], result["start"])
            self.assertLess(result["start"], result["end"])
            self.assertLessEqual(result["end"], duration)
            self.assertGreaterEqual(beats["caption"]["start"], 0)
            self.assertLess(beats["caption"]["start"], beats["caption"]["end"])
            self.assertLessEqual(beats["caption"]["end"], duration)
        for bad in (2.7, 0, -1, float("nan"), float("inf"), True, "6", None):
            with self.assertRaises(DemoThemeError):
                scene_beats(bad)


class CompositionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.server = HTTPServer(("127.0.0.1", 0), Fixture)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)
        self.capture = Capture(self.root, synthetic=True)
        self.artifact_root = self.root / ".devloop" / "42" / "demo"

    def _records(self):
        self.server_fixture = Fixture
        cmd = [sys.executable, "-c", "print('synthetic check: ok'); print('tag <b>&'); print('API_KEY=SENTINEL')"]
        term = self.capture.command(cmd)
        term_path = self.capture.save(term, "42", "terminal-check")
        url = f"http://127.0.0.1:{self.server.server_port}/check"
        api = self.capture.api("GET", url + "?token=SENTINEL",
                               headers={"Authorization": "SENTINEL"})
        api_path = self.capture.save(api, "42", "api-check")
        return term_path, api_path

    def _manifest(self, *, title="Synthetic command and API check", caption="Actual synthetic result"):
        return {
            "version": 1,
            "task_id": "42",
            "title": title,
            "revision": "synthetic-fixture-f00d",
            "synthetic": True,
            "closing": "Synthetic theme smoke check",
            "scenes": [
                {"id": "terminal-check", "type": "terminal", "title": "Recorded command check",
                 "criteria": ["AC-01"], "caption": caption,
                 "asset": "captures/terminal-check.json", "duration": 6,
                 "command": "python3 fixture_check.py"},
                {"id": "api-check", "type": "api", "title": "Recorded API check",
                 "criteria": ["AC-02"], "caption": "Actual local fixture request and response",
                 "asset": "captures/api-check.json", "duration": 7,
                 "duration_ms": 12.5, "url": None},
            ],
        }

    def _build(self, manifest=None, theme=None):
        manifest = manifest if manifest is not None else self._manifest()
        # Remove optional None field for the normal case.
        for scene in manifest.get("scenes", []):
            if scene.get("url", "") is None:
                scene.pop("url", None)
        return build_composition(manifest, artifact_root=self.artifact_root,
                                 output_dir=self.artifact_root / "composition",
                                 theme=theme)

    def test_build_real_terminal_and_api_capture_composition(self):
        term_path, api_path = self._records()
        term_bytes = term_path.read_bytes()
        api_bytes = api_path.read_bytes()
        manifest = self._manifest(title='Demo </title><script>alert(1)</script>',
                                  caption='A & B <caption>')
        manifest["scenes"][1]["caption"] = 'API <img src=x onerror="bad"> & response'
        result = self._build(manifest)
        out = self.artifact_root / "composition"
        self.assertEqual(result["total_duration"], 21.8)
        self.assertEqual([scene["start"] for scene in result["scenes"]], [5.4, 11.4])
        self.assertEqual(result["closing"]["start"], 18.4)
        for name in ("index.html", "hyperframes.json", "compositions/scene-title.html",
                     "compositions/scene-agenda.html", "compositions/captions.html",
                     "compositions/scene-closing.html",
                     "compositions/scene-terminal-check.html",
                     "compositions/scene-api-check.html",
                     "assets/fonts/Inter-400.woff2", "assets/fonts/Inter-700.woff2",
                     "assets/fonts/OFL-inter.txt", "assets/fonts/PROVENANCE.md"):
            self.assertTrue((out / name).is_file(), name)
        # Raw evidence bytes are untouched.
        self.assertEqual(term_path.read_bytes(), term_bytes)
        self.assertEqual(api_path.read_bytes(), api_bytes)
        html_all = "\n".join(path.read_text(encoding="utf-8")
                             for path in sorted(out.rglob("*.html")))
        # Escaped user/evidence text, no raw injected markup.
        self.assertNotIn("<script>alert(1)</script>", html_all)
        self.assertNotIn("<img src=x", html_all)
        self.assertNotIn("<caption>", html_all)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_all)
        self.assertIn("&lt;/title&gt;", html_all)
        self.assertIn("A &amp; B &lt;caption&gt;", html_all)
        self.assertIn("&lt;img src=x onerror=&quot;bad&quot;&gt; &amp; response", html_all)
        self.assertIn("tag &lt;b&gt;&amp;", html_all)
        self.assertNotIn("SENTINEL", html_all)
        # Default theme tokens, framing labels and caption/highlight content exist.
        self.assertIn("--demo-canvas: #03050C;", html_all)
        self.assertIn("REPLAYED CAPTURE · ORDERED EDITORIAL PLAYBACK", html_all)
        self.assertIn("RECONSTRUCTED EVIDENCE PANEL · FROM CAPTURED RECORD", html_all)
        self.assertIn(">SYNTHETIC FIXTURE<", html_all)
        # Reconstructed scene headers and agenda cards show manifest acceptance criteria.
        terminal_scene_html = (out / "compositions" / "scene-terminal-check.html").read_text(encoding="utf-8")
        agenda_html = (out / "compositions" / "scene-agenda.html").read_text(encoding="utf-8")
        self.assertIn('<div class="head-tags"><span class="criteria"><span class="criterion">AC-01</span></span>'
                      '<span class="synthetic-badge">SYNTHETIC FIXTURE</span></div>', terminal_scene_html)
        self.assertIn('<div class="agenda-criteria"><span class="criteria"><span class="criterion">AC-01</span></span></div>', agenda_html)
        self.assertIn('<div class="agenda-criteria"><span class="criteria"><span class="criterion">AC-02</span></span></div>', agenda_html)
        self.assertIn(">SYNTHETIC FIXTURE<", agenda_html)
        self.assertIn("API workspace", html_all)
        # Duration labeling has changed: editorial pacing label is shown, not "Captured in"
        self.assertIn("Editorial pacing: 12.5 ms (unverified, not captured)", html_all)
        self.assertNotIn("Captured in", html_all)

    def test_captions_and_highlight_windows_follow_beats(self):
        self._records()
        result = self._build()
        out = self.artifact_root / "composition"
        captions_html = (out / "compositions" / "captions.html").read_text(encoding="utf-8")
        groups = re.findall(
            r'id="cap-([^"]+)" class="caption-group clip" data-start="([0-9.]+)" '
            r'data-duration="([0-9.]+)"', captions_html)
        self.assertEqual(len(groups), 2)
        previous_end = -1.0
        for scene, (cid, start_text, duration_text) in zip(result["scenes"], groups):
            self.assertEqual(cid, scene["id"])
            start, duration = float(start_text), float(duration_text)
            beats = scene["beats"]
            self.assertAlmostEqual(start, scene["start"] + beats["caption"]["start"], places=2)
            self.assertAlmostEqual(start + duration, scene["start"] + beats["caption"]["end"], places=2)
            self.assertGreaterEqual(start, previous_end)
            self.assertLessEqual(start + duration, result["total_duration"])
            previous_end = start + duration
        # Highlight chronology and bounds in terminal and API scene files.
        for scene in result["scenes"]:
            html = (out / "compositions" / f"scene-{scene['id']}.html").read_text(encoding="utf-8")
            marks = {}
            for kind, start_text, duration_text in re.findall(
                    r'class="hl hl-(input|action|result) clip" data-start="([0-9.]+)" '
                    r'data-duration="([0-9.]+)"', html):
                start, duration = float(start_text), float(duration_text)
                marks[kind] = (start, start + duration)
            expected = {"input", "result"} if scene["type"] in {"terminal", "api"} else {"input", "action", "result"}
            self.assertEqual(set(marks), expected)
            beats = scene["beats"]
            if scene["type"] in {"terminal", "api"}:
                self.assertNotIn("action", beats)
                self.assertAlmostEqual(beats["input"]["end"], beats["result"]["start"])
            self.assertAlmostEqual(marks["input"][0], beats["input"]["start"], places=2)
            self.assertAlmostEqual(marks["input"][1], beats["input"]["end"], places=2)
            if "action" in expected:
                self.assertAlmostEqual(marks["action"][0], beats["action"]["start"], places=2)
                self.assertAlmostEqual(marks["action"][1], beats["action"]["end"], places=2)
            self.assertAlmostEqual(marks["result"][0], beats["result"]["start"], places=2)
            self.assertAlmostEqual(marks["result"][1], beats["result"]["end"], places=2)
            self.assertLessEqual(marks["result"][1], scene["duration"])
        api_html = (out / "compositions" / "scene-api-check.html").read_text(encoding="utf-8")
        idle = re.search(r'id="api-idle"[^>]*data-start="([0-9.]+)" data-duration="([0-9.]+)"', api_html)
        response = re.search(r'id="api-response"[^>]*data-start="([0-9.]+)" data-duration="([0-9.]+)"', api_html)
        self.assertIsNotNone(idle)
        self.assertIsNotNone(response)
        idle_end = float(idle.group(1)) + float(idle.group(2))
        response_start = float(response.group(1))
        self.assertAlmostEqual(idle_end, response_start, places=2)
        self.assertNotIn('id="api-pending"', api_html)
        self.assertNotIn('ACTION · Send', api_html)
        self.assertIn("Response appears in the result.", api_html)
        # Terminal reveal starts at the result beat, after command highlight.
        term_html = (out / "compositions" / "scene-terminal-check.html").read_text(encoding="utf-8")
        self.assertIn("tl.fromTo(\"#root .term-line-inner\"", term_html)
        self.assertIn(f"{result['scenes'][0]['beats']['result']['start']:.3f});", term_html)

    def test_theme_override_is_reflected_in_generated_composition(self):
        self._records()
        result = self._build(theme={"canvas": "#101010", "violet": "#112233", "font": "Outfit"})
        self.assertEqual(result["theme"]["canvas"], "#101010")
        self.assertEqual(result["theme"]["rose"], "#F65693")
        html = (self.artifact_root / "composition" / "compositions" / "scene-title.html").read_text(
            encoding="utf-8")
        self.assertIn("--demo-canvas: #101010;", html)
        self.assertIn("--demo-violet: #112233;", html)
        self.assertIn('--demo-font: "Outfit", sans-serif;', html)
        self.assertIn('font-family: "Outfit";', html)

    def test_privacy_type_and_path_rejections(self):
        term_path, api_path = self._records()
        base = self._manifest()
        with self.assertRaises(DemoThemeError):
            self._build({**base, "unexpected": "x"})
        with self.assertRaises(DemoThemeError):
            self._build({**base, "version": 2})
        mismatch = self._manifest()
        mismatch["scenes"][0]["type"] = "api"
        with self.assertRaises(DemoThemeError):
            self._build(mismatch)
        bad_value = json.loads(api_path.read_text(encoding="utf-8"))
        bad_value["redaction"] = "unresolved"
        bad_path = api_path.parent / "bad.json"
        bad_path.write_text(json.dumps(bad_value), encoding="utf-8")
        bad = self._manifest()
        bad["scenes"][1]["asset"] = "captures/bad.json"
        with self.assertRaises(DemoThemeError):
            self._build(bad)
        traversal = self._manifest()
        traversal["scenes"][0]["asset"] = "../escape.json"
        with self.assertRaises(DemoThemeError):
            self._build(traversal)
        outside = self.root / "outside"
        with self.assertRaises(DemoThemeError):
            build_composition(base, artifact_root=self.artifact_root, output_dir=outside)
        symlink = self.artifact_root / "captures" / "linked.json"
        symlink.symlink_to(term_path)
        linked = self._manifest()
        linked["scenes"][0]["asset"] = "captures/linked.json"
        with self.assertRaises(DemoThemeError):
            self._build(linked)
        # Symlink inside an existing output directory is refused before writes.
        output = self.artifact_root / "composition"
        output.mkdir(parents=True)
        (output / "assets").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(DemoThemeError):
            self._build(base)

    def test_terminal_focus_uses_captured_lines_and_rejects_invalid_range(self):
        self._records()
        manifest = self._manifest()
        manifest["scenes"][0]["terminal_focus"] = {"start": 2, "end": 2}
        self._build(manifest)
        html = (self.artifact_root / "composition/compositions/scene-terminal-check.html").read_text()
        self.assertIn('class="terminal-view clip terminal-overview"', html)
        self.assertIn('class="terminal-view clip terminal-detail"', html)
        self.assertIn('class="term-line-inner term-focus">tag &lt;b&gt;&amp;</span>', html)
        self.assertNotIn('ACTION ·', html)
        for invalid in ({"start": 1, "end": 99}, {"start": True, "end": 2}, {"start": 2, "end": 1}):
            bad = self._manifest()
            bad["scenes"][0]["terminal_focus"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(DemoThemeError):
                build_composition(bad, artifact_root=self.artifact_root,
                                  output_dir=self.artifact_root / "bad-focus")
        self.assertFalse((self.artifact_root / "bad-focus").exists())

    def test_manifest_display_text_uses_privacy_policy_and_custom_rules(self):
        (self.root / ".demoignore").write_text(
            "[terminal]\n*CUSTOM_SECRET*\n", encoding="utf-8")
        self.capture = Capture(self.root, synthetic=True)
        term_path, api_path = self._records()
        term_bytes = term_path.read_bytes()
        api_bytes = api_path.read_bytes()
        manifest = self._manifest(
            title="Custom rule CUSTOM_SECRET=ALPHA123",
            caption="Caption CUSTOM_SECRET=BETA456",
        )
        manifest["closing"] = "Closing API_KEY=GAMMA789"
        manifest["scenes"][0]["title"] = "Scene CUSTOM_SECRET=DELTA000"
        manifest["scenes"][0]["command"] = "fixture check.py"
        manifest["scenes"][1]["caption"] = "API CUSTOM_SECRET=ZETA222"
        self._build(manifest)
        out = self.artifact_root / "composition"
        html_all = "\n".join(
            path.read_text(encoding="utf-8") for path in sorted(out.rglob("*.html")))
        for secret in ("CUSTOM_SECRET", "API_KEY", "ALPHA123", "BETA456",
                       "GAMMA789", "DELTA000", "ZETA222"):
            self.assertNotIn(secret, html_all)
        self.assertIn("[REDACTED]", html_all)
        self.assertEqual(term_path.read_bytes(), term_bytes)
        self.assertEqual(api_path.read_bytes(), api_bytes)

    def test_manifest_commands_are_never_displayed(self):
        self._records()
        manifest = self._manifest()
        manifest["scenes"][0]["command"] = "client -p ARG_SENTINEL"
        manifest["scenes"][1]["command"] = "client login POSITIONAL_SENTINEL"
        self._build(manifest)
        out = self.artifact_root / "composition"
        html = "".join(p.read_text() for p in out.rglob("*.html"))
        self.assertNotIn("ARG_SENTINEL", html)
        self.assertNotIn("POSITIONAL_SENTINEL", html)

    def test_custom_rules_fail_closed_for_identifiers_and_derived_titles(self):
        (self.root / ".demoignore").write_text(
            "[terminal]\n*CUSTOM_SECRET*\n*Hidden Title*\n", encoding="utf-8")
        self.capture = Capture(self.root, synthetic=True)
        self._records()
        base = self._manifest()
        out = self.artifact_root / "composition"

        cases = []
        task_case = copy.deepcopy(base)
        task_case["task_id"] = "dl2-CUSTOM_SECRET"
        cases.append(task_case)

        scene_id_case = copy.deepcopy(base)
        scene_id_case["scenes"][0]["id"] = "CUSTOM_SECRET-scene"
        cases.append(scene_id_case)

        derived_title_case = copy.deepcopy(base)
        derived_title_case["scenes"][0]["id"] = "hidden-title"
        derived_title_case["scenes"][0].pop("title")
        cases.append(derived_title_case)

        asset_case = copy.deepcopy(base)
        asset_case["scenes"][0]["asset"] = "captures/CUSTOM_SECRET.json"
        cases.append(asset_case)

        for index, manifest in enumerate(cases):
            with self.subTest(index=index):
                with self.assertRaises(DemoThemeError):
                    self._build(manifest)
                self.assertFalse(out.exists())

    def test_invalid_policy_and_policy_revision_mismatch_fail_closed(self):
        term_path, api_path = self._records()
        term_bytes = term_path.read_bytes()
        api_bytes = api_path.read_bytes()
        marker = self.root / ".demoignore"
        marker.write_text("[terminal]\n*MISMATCH_RULE*\n", encoding="utf-8")
        with self.assertRaises(DemoThemeError):
            self._build()
        self.assertFalse((self.artifact_root / "composition").exists())
        marker.write_text("[api]\nbad header!\n", encoding="utf-8")
        with self.assertRaises(DemoThemeError):
            self._build()
        self.assertFalse((self.artifact_root / "composition").exists())
        self.assertEqual(term_path.read_bytes(), term_bytes)
        self.assertEqual(api_path.read_bytes(), api_bytes)

    def test_timing_labels_with_and_without_duration_ms(self):
        self._records()
        self._build()
        out = self.artifact_root / "composition"
        api_html = (out / "compositions" / "scene-api-check.html").read_text(
            encoding="utf-8")
        self.assertIn("Editorial pacing: 12.5 ms (unverified, not captured)", api_html)
        self.assertNotIn("Captured in", api_html)
        manifest = self._manifest()
        manifest["scenes"][1].pop("duration_ms", None)
        no_timing_out = self.artifact_root / "composition-no-timing"
        build_composition(manifest, artifact_root=self.artifact_root,
                          output_dir=no_timing_out)
        api_html = (no_timing_out / "compositions" / "scene-api-check.html").read_text(
            encoding="utf-8")
        self.assertIn("Captured duration not recorded · editorial reading hold", api_html)
        self.assertNotIn("Editorial pacing", api_html)
        self.assertNotIn("Captured in", api_html)
        self.assertNotIn("12.5 ms", api_html)

    def test_terminal_status_reveal_is_timed_to_result_beat(self):
        self._records()
        result = self._build()
        out = self.artifact_root / "composition"
        term_html = (out / "compositions" / "scene-terminal-check.html").read_text(
            encoding="utf-8")
        scene = result["scenes"][0]
        beats = scene["beats"]
        status = re.search(
            r'<div class="status-row clip" id="scene-terminal-check-status" '
            r'data-start="([0-9.]+)" data-duration="([0-9.]+)" data-track-index="2">',
            term_html)
        self.assertIsNotNone(status)
        start = float(status.group(1))
        duration = float(status.group(2))
        self.assertAlmostEqual(start, beats["result"]["start"], places=3)
        self.assertAlmostEqual(
            duration, scene["duration"] - beats["result"]["start"], places=3)
        self.assertAlmostEqual(start + duration, scene["duration"], places=3)
        self.assertEqual(term_html.count("status-row clip"), 1)
        self.assertIn("EXIT 0 · PASS", term_html)
        self.assertIn(f'{beats["result"]["start"]:.3f});', term_html)

    def test_output_overlap_with_evidence_rejected_before_writes(self):
        def snapshot(root):
            return {
                str(path.relative_to(root)):
                    ("dir", b"") if path.is_dir() else ("file", path.read_bytes())
                for path in root.rglob("*")
            }

        self._records()
        manifest = self._manifest()
        manifest["scenes"] = [manifest["scenes"][0]]
        before = snapshot(self.artifact_root)
        with self.assertRaises(DemoThemeError):
            build_composition(manifest, artifact_root=self.artifact_root,
                              output_dir=self.artifact_root / "captures")
        self.assertEqual(snapshot(self.artifact_root), before)

        browser_root = self.artifact_root / "browser-output"
        capture_dir = browser_root / "captures"
        frame_dir = capture_dir / "browser-check"
        frame_dir.mkdir(parents=True)
        frame_bytes = b"\x89PNG\r\n\x1a\nfixture-frame"
        frame = frame_dir / "frame-000.png"
        frame.write_bytes(frame_bytes)
        record = {
            "type": "browser",
            "policy_revision": self.capture.policy.revision,
            "redaction": "applied_not_verified",
            "passed": True,
            "frames": [{
                "asset": "browser-check/frame-000.png",
                "sha256": hashlib.sha256(frame_bytes).hexdigest(),
            }],
        }
        capture_file = capture_dir / "browser-check.json"
        capture_file.write_text(json.dumps(record), encoding="utf-8")
        browser_manifest = {
            "version": 1, "task_id": "42", "title": "Browser overlap",
            "revision": "synthetic-fixture-f00d", "synthetic": True,
            "scenes": [{
                "id": "browser-check", "type": "browser", "title": "Overlap scene",
                "criteria": ["AC-01"], "caption": "Overlap caption",
                "asset": "browser-output/captures/browser-check.json", "duration": 6,
            }],
        }
        before = snapshot(self.artifact_root)
        with self.assertRaises(DemoThemeError):
            build_composition(browser_manifest, artifact_root=self.artifact_root,
                              output_dir=browser_root)
        self.assertEqual(snapshot(self.artifact_root), before)

    def test_hardlink_output_target_preserves_capture_evidence(self):
        term_path, _ = self._records()
        manifest = self._manifest()
        manifest["scenes"] = [manifest["scenes"][0]]
        out = self.artifact_root / "composition"
        target = out / "compositions" / "scene-terminal-check.html"
        target.parent.mkdir(parents=True)
        os.link(term_path, target)
        capture_bytes = term_path.read_bytes()
        capture_identity = (term_path.stat().st_dev, term_path.stat().st_ino)
        with self.assertRaises(DemoThemeError):
            build_composition(manifest, artifact_root=self.artifact_root, output_dir=out)
        self.assertEqual(term_path.read_bytes(), capture_bytes)
        self.assertEqual(target.read_bytes(), capture_bytes)
        self.assertEqual((target.stat().st_dev, target.stat().st_ino), capture_identity)
        self.assertFalse((out / "index.html").exists())

    def test_hardlink_output_target_preserves_browser_frame(self):
        browser_root = self.artifact_root / "browser-evidence"
        capture_dir = browser_root / "captures"
        frame_dir = capture_dir / "browser-check"
        frame_dir.mkdir(parents=True)
        frame_bytes = b"\x89PNG\r\n\x1a\nfixture-frame"
        frame = frame_dir / "frame-000.png"
        frame.write_bytes(frame_bytes)
        record = {
            "type": "browser",
            "policy_revision": self.capture.policy.revision,
            "redaction": "applied_not_verified",
            "passed": True,
            "frames": [{
                "asset": "browser-check/frame-000.png",
                "sha256": hashlib.sha256(frame_bytes).hexdigest(),
            }],
        }
        capture_file = capture_dir / "browser-check.json"
        capture_file.write_text(json.dumps(record), encoding="utf-8")
        manifest = {
            "version": 1, "task_id": "42", "title": "Browser hardlink",
            "revision": "synthetic-fixture-f00d", "synthetic": True,
            "scenes": [{
                "id": "browser-check", "type": "browser", "title": "Browser scene",
                "criteria": ["AC-01"], "caption": "Browser caption",
                "asset": "browser-evidence/captures/browser-check.json", "duration": 6,
            }],
        }
        out = self.artifact_root / "browser-output"
        target = out / "assets" / "media" / "browser-check" / "frame-000.png"
        target.parent.mkdir(parents=True)
        os.link(frame, target)
        frame_identity = (frame.stat().st_dev, frame.stat().st_ino)
        with self.assertRaises(DemoThemeError):
            build_composition(manifest, artifact_root=self.artifact_root, output_dir=out)
        self.assertEqual(frame.read_bytes(), frame_bytes)
        self.assertEqual(target.read_bytes(), frame_bytes)
        self.assertEqual((target.stat().st_dev, target.stat().st_ino), frame_identity)
        self.assertFalse((out / "index.html").exists())

    def test_generated_css_uses_4_point_spacing_and_type_scale(self):
        self._records()
        self._build()
        out = self.artifact_root / "composition"
        checked_props = re.compile(
            r"(?<![-\w])(?:font-size|gap|row-gap|column-gap|"
            r"padding(?:-(?:top|right|bottom|left))?|"
            r"margin(?:-(?:top|right|bottom|left))?|inset|border-radius|"
            r"top|left|right|bottom|width|height|flex)[^:;{}]*:\s*([^;{}]+)")
        html_files = sorted(out.rglob("*.html"))
        self.assertTrue(html_files)
        seen_font_sizes = set()
        for path in html_files:
            text = path.read_text(encoding="utf-8")
            for style in re.findall(r"<style>(.*?)</style>", text, flags=re.S):
                style = re.sub(r"@font-face\s*\{[^}]*\}", "", style, flags=re.S)
                for decl in checked_props.finditer(style):
                    value = decl.group(1)
                    prop = decl.group(0).split(":", 1)[0].strip().split()[0]
                    for number in re.findall(r"(?<![\d.])(-?\d+)px", value):
                        px = int(number)
                        if prop == "font-size":
                            seen_font_sizes.add(px)
                            self.assertGreaterEqual(px, 24, (path.name, prop, value))
                        if px == 999 and prop == "border-radius":
                            continue  # pill radius is intentionally unbounded
                        self.assertIn(px % 4, (0,), (path.name, prop, value))
        self.assertTrue(seen_font_sizes)
        self.assertTrue(all(size % 4 == 0 and size >= 24 for size in seen_font_sizes))

    def test_generated_css_maximizes_app_window_with_safe_margins(self):
        self._records()
        self._build()
        out = self.artifact_root / "composition"
        term_html = (out / "compositions" / "scene-terminal-check.html").read_text(
            encoding="utf-8")
        window = re.search(
            r"#root \.app-window \{\s*position: absolute; left: (\d+)px; top: (\d+)px; "
            r"width: (\d+)px; height: (\d+)px;", term_html)
        self.assertIsNotNone(window)
        assert window is not None
        left, top, width, height = map(int, window.groups())
        self.assertEqual(left, 96)
        self.assertEqual(top, 168)
        self.assertEqual(width, 1728)
        self.assertEqual(height, 760)
        self.assertGreaterEqual(left, 64)
        self.assertGreaterEqual(top, 64)
        self.assertLessEqual(left + width, 1920 - 64)
        self.assertLessEqual(top + height, 948 - 8)  # caption band starts at 948
        for selector in (r"\.term-line", r"\.diff-line", r"\.kv-box, #root \.body-box"):
            match = re.search(selector + r"[^{]*\{[^}]*font-size: (\d+)px", term_html, re.S)
            self.assertIsNotNone(match, selector)
            assert match is not None
            self.assertGreaterEqual(int(match.group(1)), 24, selector)

    def test_diff_scene_composition_and_escapes(self):
        repo = self.root / "diff-repo"
        repo.mkdir()
        env = dict(os.environ)
        env.update({
            "GIT_AUTHOR_NAME": "Synthetic Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Synthetic Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        })
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        target = repo / "sample.py"
        target.write_text('print("baseline")\n', encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "sample.py"], check=True, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "Synthetic baseline"],
                       check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        target.write_text('print("changed <b> & line")\n', encoding="utf-8")
        capture = Capture(repo, synthetic=True)
        record = capture.diff()
        capture_path = capture.save(record, "42", "diff-check")
        raw_before = capture_path.read_bytes()
        artifact_root = repo / ".devloop" / "42" / "demo"
        manifest = {
            "version": 1, "task_id": "42", "title": "Synthetic diff fixture",
            "revision": "synthetic-fixture-f00d", "synthetic": True,
            "scenes": [{
                "id": "diff-check", "type": "diff", "title": "Captured diff",
                "criteria": ["AC-01"], "caption": "<diff &>",
                "asset": "captures/diff-check.json", "duration": 4,
            }],
        }
        result = build_composition(manifest, artifact_root=artifact_root,
                                   output_dir=artifact_root / "composition")
        out = artifact_root / "composition"
        self.assertEqual(capture_path.read_bytes(), raw_before)
        captions_html = (out / "compositions" / "captions.html").read_text(encoding="utf-8")
        self.assertIn("&lt;diff &amp;&gt;", captions_html)
        self.assertNotIn("<diff &>", captions_html)
        scene_html = (out / "compositions" / "scene-diff-check.html").read_text(encoding="utf-8")
        self.assertIn('>Before</div>', scene_html)
        self.assertIn('>Changes</div>', scene_html)
        self.assertIn('diff-cell del', scene_html)
        self.assertIn('diff-cell add', scene_html)
        self.assertIn('diff-word-del', scene_html)
        self.assertIn('diff-word-add', scene_html)
        self.assertIn("print(&quot;baseline&quot;)", scene_html)
        plain = re.sub(r'</?span[^>]*>', '', scene_html)
        self.assertIn("print(&quot;changed &lt;b&gt; &amp; line&quot;)", plain)
        self.assertNotIn('print("changed <b> & line")', scene_html)
        windows = re.findall(r'class="diff-area clip" data-start="([0-9.]+)" data-duration="([0-9.]+)"', scene_html)
        self.assertEqual(len(windows), 2)
        self.assertAlmostEqual(float(windows[0][0]) + float(windows[0][1]), float(windows[1][0]))
        self.assertAlmostEqual(float(windows[1][0]), result["scenes"][0]["beats"]["result"]["start"])
        self.assertAlmostEqual(float(windows[1][0]) + float(windows[1][1]), 4)

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Browser extra not installed")
    def test_real_browser_capture_panel(self):
        from devloop.demo_browser import BrowserCapture
        page = self.root / "page.html"
        page.write_text(
            "<html><body style='margin:0;background:#eee'>"
            "<div data-sensitive style='position:absolute;left:10px;top:10px;width:90px;height:40px;background:red'>SECRET</div>"
            "<button id='go' style='position:absolute;top:120px' onclick=\"document.getElementById('out').textContent='Done'\">Go</button>"
            "<div id='out' style='position:absolute;top:170px'>Wait</div></body></html>",
            encoding="utf-8")
        import http.server
        root = self.root

        class PageHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                data = page.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(data)

        server = HTTPServer(("127.0.0.1", 0), PageHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        browser = BrowserCapture(self.root, synthetic=True)
        url = f"http://127.0.0.1:{server.server_port}/"
        path = browser.capture(url, [{"type": "click", "selector": "#go"}], "42", "browser-check")
        raw_before = {p.name: p.read_bytes() for p in path.parent.joinpath("browser-check").iterdir()}
        manifest = {
            "version": 1, "task_id": "42", "title": "Browser fixture",
            "revision": "synthetic-fixture-f00d", "synthetic": True,
            "scenes": [{"id": "browser-check", "type": "browser", "title": "Captured page",
                        "criteria": ["AC-02"], "caption": "Captured click outcome",
                        "asset": "captures/browser-check.json", "duration": 6,
                        "url": url}],
        }
        result = self._build(manifest)
        out = self.artifact_root / "composition"
        browser_html = (out / "compositions" / "scene-browser-check.html").read_text(encoding="utf-8")
        self.assertIn(">PRESENTATION FRAMING<", browser_html)
        self.assertIn("NOT CAPTURED PROOF", browser_html)
        self.assertIn('alt="Captured input browser state"', browser_html)
        self.assertIn("browser-shot clip", browser_html)
        self.assertIn("assets/media/browser-check/frame-000.png", browser_html)
        self.assertIn("assets/media/browser-check/frame-001.png", browser_html)
        for frame in result["scenes"][0]["media"]:
            target = out / frame["path"]
            self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), frame["sha256"])
        self.assertEqual({p.name: p.read_bytes() for p in path.parent.joinpath("browser-check").iterdir()},
                         raw_before)
        self.assertNotIn("SECRET", browser_html)


if __name__ == "__main__":
    unittest.main()
