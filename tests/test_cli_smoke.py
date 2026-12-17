import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CLISmokeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)
        self.fake = self.workspace / "codex"
        self.fake.write_text("#!/usr/bin/env python3\nimport sys\nargs=sys.argv[1:]\nprompt=sys.stdin.read()\nassert args[-1]=='-'\nassert '--oss' in args\nassert 'ollama' in args\nassert '--sandbox' in args\nif prompt=='fail': sys.exit(7)\nif prompt=='timeout':\n import time; time.sleep(5)\nprint('sandbox='+args[args.index('--sandbox')+1])\nprint('prompt='+prompt)\n")
        self.fake.chmod(0o700)
        self.config = self.workspace / "devloop.toml"
        self.config.write_text('[harnesses.codex]\ntype="codex"\ncommand="codex"\n[agents.implementer]\nharness="codex"\nprovider="ollama"\nmodel="fake-model"\ntimeout_seconds=1\n')
        self.env = dict(os.environ, PATH=str(self.workspace)+os.pathsep+os.environ["PATH"], PYTHONPATH=str(ROOT/"src"))

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "devloop.cli", *args],
                              cwd=self.workspace, env=self.env, text=True,
                              capture_output=True, timeout=15)

    def test_doctor(self):
        result = self.cli("doctor")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("available", result.stdout)

    def test_default_read_only(self):
        result = self.cli("exec", "--prompt", "hello")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sandbox=read-only", result.stdout)
        self.assertIn("prompt=hello", result.stdout)

    def test_explicit_write(self):
        result = self.cli("exec", "--prompt", "hello", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sandbox=workspace-write", result.stdout)

    def test_failure(self):
        result = self.cli("exec", "--prompt", "fail")
        self.assertEqual(result.returncode, 1)
        self.assertIn("exit=7", result.stdout)

    def test_timeout(self):
        result = self.cli("exec", "--prompt", "timeout")
        self.assertEqual(result.returncode, 1)
        self.assertIn("timeout", result.stdout)

    def test_missing_config(self):
        self.config.unlink()
        result = self.cli("doctor")
        self.assertEqual(result.returncode, 2)

    def test_unknown_agent(self):
        result = self.cli("exec", "--agent", "unknown", "--prompt", "hello")
        self.assertEqual(result.returncode, 2)

    def test_dry_run_pins_effort_without_starting_harness(self):
        with self.config.open("a") as f:
            f.write('reasoning_effort="low"\n')
        self.fake.unlink()
        result = self.cli("exec", "--prompt", "hello", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        import json
        data = json.loads(result.stdout)
        self.assertEqual(data["model"], "fake-model")
        self.assertEqual(data["reasoning_effort"], "low")
        self.assertIn('model_reasoning_effort="low"', data["argv"])
        self.assertFalse(data["write"])

    def test_invalid_effort_rejected_on_dry_run(self):
        with self.config.open("a") as f:
            f.write('reasoning_effort="typo"\n')
        result = self.cli("exec", "--prompt", "hello", "--dry-run")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Invalid reasoning_effort", result.stderr)
