"""Offline checks for verification stamps and commit/push hooks."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "harnesses/opencode"


class VerifyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name).resolve() / "repo"
        self.repo.mkdir()
        self.git("init")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        (self.repo / "a.txt").write_text("one\n")
        self.git("add", "a.txt")
        self.git("commit", "-m", "init")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True,
                              capture_output=True, text=True).stdout.strip()

    def verify(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "verify.py"),
                               "--workspace", str(self.repo), *args],
                              cwd=self.repo, capture_output=True, text=True)

    def stamp_dir(self):
        value = self.git("rev-parse", "--git-dir")
        path = Path(value)
        return (path if path.is_absolute() else self.repo / path) / "devloop-verify"

    def test_focused_stamp_and_pre_commit_hook(self):
        (self.repo / "a.txt").write_text("two\n")
        failed = self.verify("--kind", "focused", "--check", "python3 -c \"print('ok')\"")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Stage all changes first", failed.stderr)
        self.git("add", "a.txt")
        passed = self.verify("--kind", "focused", "--check", "python3 -c \"print('ok')\"")
        self.assertEqual(passed.returncode, 0, passed.stderr)
        shell_check = self.verify("--kind", "focused", "--check",
                                  "python3 -c 'print(\"ok\")'")
        self.assertEqual(shell_check.returncode, 0, shell_check.stderr)
        tree = self.git("write-tree")
        stamp = self.stamp_dir() / "focused" / f"{tree}.json"
        self.assertEqual(json.loads(stamp.read_text())["exit_code"], 0)
        hook = subprocess.run([sys.executable, str(ROOT / "hooks/pre-commit")],
                              cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(hook.returncode, 0, hook.stderr)
        (self.repo / "a.txt").write_text("three\n")
        self.git("add", "a.txt")
        blocked = subprocess.run([sys.executable, str(ROOT / "hooks/pre-commit")],
                                 cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("BLOCKED", blocked.stderr)

    def test_failed_check_records_nonpassing_stamp(self):
        (self.repo / "a.txt").write_text("two\n")
        self.git("add", "a.txt")
        result = self.verify("--kind", "focused", "--check", "python3 -c \"raise SystemExit(1)\"")
        self.assertEqual(result.returncode, 1)
        tree = self.git("write-tree")
        stamp = self.stamp_dir() / "focused" / f"{tree}.json"
        self.assertEqual(json.loads(stamp.read_text())["exit_code"], 1)
        hook = subprocess.run([sys.executable, str(ROOT / "hooks/pre-commit")],
                              cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(hook.returncode, 0)

    def test_full_stamp_and_pre_push_hook(self):
        dirty = self.verify("--kind", "full", "--check", "python3 -c \"print('ok')\"")
        self.assertEqual(dirty.returncode, 0, dirty.stderr)
        tree = self.git("rev-parse", "HEAD^{tree}")
        stamp = self.stamp_dir() / "full" / f"{tree}.json"
        self.assertEqual(json.loads(stamp.read_text())["kind"], "full")
        hook = subprocess.run([sys.executable, str(ROOT / "hooks/pre-push")],
                              cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(hook.returncode, 0, hook.stderr)
        (self.repo / "a.txt").write_text("changed\n")
        self.git("add", "a.txt")
        self.git("commit", "-m", "next")
        blocked = subprocess.run([sys.executable, str(ROOT / "hooks/pre-push")],
                                 cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("BLOCKED", blocked.stderr)


if __name__ == "__main__":
    unittest.main()
