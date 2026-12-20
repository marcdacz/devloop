import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from devloop.skills import NAMES

ROOT = Path(__file__).resolve().parents[1]


class CLIRetainedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)
        self.env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "devloop.cli", *args],
                              cwd=self.workspace, env=self.env, text=True,
                              capture_output=True, timeout=15)

    def test_help_lists_retained_skills_cli(self):
        result = self.cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skills", result.stdout)

    def test_skills_list(self):
        result = self.cli("skills", "list")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(set(data), set(NAMES))
        for digest in data.values():
            self.assertEqual(len(digest), 64)

    def test_skills_install_codex(self):
        result = self.cli("skills", "install")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.workspace / ".agents/skills/devloop-plan/SKILL.md").is_file())
        self.assertTrue((self.workspace / ".agents/skills/devloop-demo/references/demoignore.md").is_file())
        self.assertIn(".agents/skills/devloop-plan/SKILL.md", result.stdout)

    def test_skills_install_claude(self):
        result = self.cli("skills", "install", "--harness", "claude")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.workspace / ".claude/skills/devloop-ticket/SKILL.md").is_file())

    def test_skills_install_conflict_preserved(self):
        target = self.workspace / ".agents/skills/devloop-plan/SKILL.md"
        target.parent.mkdir(parents=True)
        target.write_text("custom")
        result = self.cli("skills", "install")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Existing skill differs", result.stderr)
        self.assertEqual(target.read_text(), "custom")

    def test_obsolete_orchestration_commands_refused_without_state_changes(self):
        state_dir = self.workspace / ".devloop"
        state_dir.mkdir()
        sentinel = state_dir / "state.sqlite"
        sentinel.write_bytes(b"legacy-state-preserved")
        (self.workspace / "devloop.toml").write_text("not valid toml [")
        commands = [
            ("doctor",),
            ("exec", "--prompt", "hello"),
            ("exec", "--prompt", "hello", "--write"),
            ("plan", "1", "--request", "x"),
            ("approve", "1", "--revision", "x"),
            ("review-approve", "1", "--revision", "x"),
            ("events",),
            ("run", "1"),
            ("status", "1"),
            ("--config", "devloop.toml", "skills", "list"),
        ]
        for command in commands:
            with self.subTest(command=command):
                result = self.cli(*command)
                self.assertEqual(result.returncode, 2)
                self.assertIn("invalid choice", result.stderr)
                self.assertEqual(sentinel.read_bytes(), b"legacy-state-preserved")
                self.assertEqual(sorted(p.name for p in state_dir.iterdir()), ["state.sqlite"])

    def test_missing_command_refused(self):
        result = self.cli()
        self.assertEqual(result.returncode, 2)
