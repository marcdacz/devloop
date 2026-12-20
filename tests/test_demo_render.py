import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from devloop.demo_audio import AudioError
from devloop.demo_cache import CacheError
from devloop.demo_cli import MAX_MANIFEST_BYTES, main
from devloop.demo_render import RenderError
from devloop.demo_theme import DemoThemeError

RESULT = {"status": "ok", "output": "video.mp4", "scenes": [], "media_verified": True,
          "result": "result.json"}


class DemoRenderCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name).resolve()
        previous = Path.cwd()
        os.chdir(self.workspace)
        self.addCleanup(os.chdir, previous)

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["render", *args])
        return code, stdout.getvalue(), stderr.getvalue()

    def write_manifest(self, text='{"scenes": []}', name="manifest.json"):
        path = self.workspace / name
        path.write_text(text, encoding="utf-8")
        return path

    def assert_single_json(self, stdout):
        data = json.loads(stdout)
        self.assertIsInstance(data, dict)
        return data

    def assert_blocked(self, code, stdout, stderr):
        self.assertEqual(len(stdout.strip().splitlines()), 1)
        data = self.assert_single_json(stdout)
        self.assertEqual(data["status"], "blocked")
        self.assertEqual(data["error"]["code"], code)
        self.assertIsInstance(data["error"]["message"], str)
        self.assertTrue(data["error"]["message"])
        self.assertNotIn("Traceback", stdout + stderr)

    def assert_error(self, stdout, stderr):
        self.assertEqual(len(stdout.strip().splitlines()), 1)
        data = self.assert_single_json(stdout)
        self.assertEqual(data["status"], "error")
        self.assertEqual(data["error"]["code"], "render_failed")
        self.assertIsInstance(data["error"]["message"], str)
        self.assertNotIn("Traceback", stdout + stderr)
        return data

    def test_success_outputs_render_result_and_forwards_context(self):
        self.write_manifest()
        sentinel_config = {"fps": 24}
        with mock.patch("devloop.demo_cli.render", return_value=dict(RESULT)) as render_mock, \
                mock.patch("devloop.demo_cli.resolve", return_value=sentinel_config) as resolve_mock:
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(self.assert_single_json(stdout), RESULT)
        self.assertNotIn("Traceback", stdout + stderr)
        args, kwargs = render_mock.call_args
        self.assertEqual(args, ({"scenes": []},))
        self.assertEqual(kwargs["workspace"], self.workspace)
        self.assertEqual(kwargs["artifact_root"], self.workspace)
        self.assertEqual(kwargs["output"], "video.mp4")
        self.assertIs(kwargs["config"], sentinel_config)
        resolve_mock.assert_called_once_with(None, None, artifact_root=self.workspace)

    def test_task_config_overrides_project_config(self):
        self.write_manifest()
        project = self.workspace / "project.toml"
        task = self.workspace / "task.toml"
        project.write_text("[demo]\nwidth = 1280\nheight = 720\n", encoding="utf-8")
        task.write_text("[demo]\nheight = 1080\n", encoding="utf-8")
        with mock.patch("devloop.demo_cli.render", return_value=dict(RESULT)) as render_mock:
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4",
                                                "--project-config", str(project), "--task-config", str(task))
        self.assertEqual(code, 0, stderr)
        self.assertEqual(self.assert_single_json(stdout), RESULT)
        config = render_mock.call_args.kwargs["config"]
        self.assertEqual(config["width"], 1280)
        self.assertEqual(config["height"], 1080)

    def test_config_flags_passed_only_when_provided(self):
        self.write_manifest()
        with mock.patch("devloop.demo_cli.render", return_value=dict(RESULT)), \
                mock.patch("devloop.demo_cli.resolve", return_value={}) as resolve_mock:
            code, _stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4",
                                                 "--project-config", "project.toml")
        self.assertEqual(code, 0, stderr)
        resolve_mock.assert_called_once_with("project.toml", None, artifact_root=self.workspace)

    def test_missing_manifest_is_blocked(self):
        code, stdout, stderr = self.run_cli("--manifest", "missing.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_manifest", stdout, stderr)

    def test_symlink_manifest_is_blocked(self):
        os.symlink(self.write_manifest(), self.workspace / "link.json")
        code, stdout, stderr = self.run_cli("--manifest", "link.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_manifest", stdout, stderr)

    def test_symlink_manifest_parent_is_blocked(self):
        real = self.workspace / "real"
        real.mkdir()
        (real / "manifest.json").write_text("{}", encoding="utf-8")
        os.symlink(real, self.workspace / "linked")
        code, stdout, stderr = self.run_cli("--manifest", "linked/manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_manifest", stdout, stderr)

    def test_malformed_manifest_json_is_blocked(self):
        self.write_manifest("{not valid json")
        code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_manifest", stdout, stderr)

    def test_non_object_manifest_is_blocked(self):
        self.write_manifest("[1, 2, 3]")
        code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_manifest", stdout, stderr)

    def test_oversized_manifest_is_blocked(self):
        path = self.workspace / "manifest.json"
        path.write_bytes(b" " * (MAX_MANIFEST_BYTES + 1))
        code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_manifest", stdout, stderr)

    def test_invalid_config_is_blocked(self):
        self.write_manifest()
        task = self.workspace / "task.toml"
        task.write_text("[demo]\nfps = 999\n", encoding="utf-8")
        with mock.patch("devloop.demo_cli.render") as render_mock:
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4",
                                                "--task-config", str(task))
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_config", stdout, stderr)
        render_mock.assert_not_called()

    def test_stale_cache_error_is_blocked_as_stale_evidence(self):
        self.write_manifest()
        with mock.patch("devloop.demo_cli.render", side_effect=CacheError("Manifest source revision is stale")):
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("stale_evidence", stdout, stderr)

    def test_other_cache_error_is_blocked_evidence(self):
        self.write_manifest()
        with mock.patch("devloop.demo_cli.render", side_effect=CacheError("Unsafe artifact root")):
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("blocked_evidence", stdout, stderr)

    def test_theme_error_is_blocked_evidence(self):
        self.write_manifest()
        with mock.patch("devloop.demo_cli.render", side_effect=DemoThemeError("Layout overflow")):
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("blocked_evidence", stdout, stderr)

    def test_audio_error_is_blocked_as_invalid_audio(self):
        self.write_manifest()
        with mock.patch("devloop.demo_cli.render",
                        side_effect=AudioError("Narration audio exceeds its scene duration")):
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 2)
        self.assert_blocked("invalid_audio", stdout, stderr)

    def test_argparse_failure_emits_blocked_json(self):
        for args in ([], ["--manifest", "manifest.json"],
                     ["--manifest", "manifest.json", "--output", "v.mp4", "--bogus"]):
            with self.subTest(args=args):
                stdout, stderr = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    code = main(args)
                self.assertEqual(code, 2)
                self.assert_blocked("invalid_arguments", stdout.getvalue(), stderr.getvalue())

    def test_render_error_returns_one_with_json_error(self):
        self.write_manifest()
        with mock.patch("devloop.demo_cli.render", side_effect=RenderError("Local media tool failed")):
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 1)
        data = self.assert_error(stdout, stderr)
        self.assertIn("Local media tool failed", data["error"]["message"])

    def test_unexpected_exception_returns_one_without_leaking(self):
        self.write_manifest()
        with mock.patch("devloop.demo_cli.render", side_effect=RuntimeError("secret internals token=abc")):
            code, stdout, stderr = self.run_cli("--manifest", "manifest.json", "--output", "video.mp4")
        self.assertEqual(code, 1)
        data = self.assert_error(stdout, stderr)
        self.assertNotIn("secret", stdout)
        self.assertNotIn("token", stdout)
        self.assertTrue(data["error"]["message"])


if __name__ == "__main__":
    unittest.main()
