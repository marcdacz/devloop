import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_SCRIPT = REPO_ROOT / "scripts" / "demo.py"


class DemoCliEntryScriptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name).resolve()

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(DEMO_SCRIPT), *args],
            cwd=self.workspace, capture_output=True, text=True,
        )

    def test_help_exits_zero_and_mentions_render(self):
        result = self.run_script("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("render", result.stdout)

    def test_render_missing_manifest_is_blocked_json_without_traceback(self):
        result = self.run_script("render", "--manifest", "missing.json", "--output", "out.mp4")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1, result.stdout)
        data = json.loads(lines[0])
        self.assertIsInstance(data, dict)
        self.assertEqual(data["status"], "blocked")
        self.assertEqual(data["error"]["code"], "invalid_manifest")
        self.assertIsInstance(data["error"]["message"], str)
        self.assertTrue(data["error"]["message"])
        self.assertNotIn("Traceback", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
