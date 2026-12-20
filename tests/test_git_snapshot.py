import subprocess
import tempfile
import unittest
from pathlib import Path

from devloop.git_snapshot import snapshot


class GitSnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "DevLoop Test")
        (self.root / ".gitignore").write_text(".devloop/\nignored.txt\n")
        (self.root / "tracked.txt").write_text("original")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def test_stable_and_ignored(self):
        first = snapshot(self.root)
        (self.root / "ignored.txt").write_text("ignored")
        (self.root / ".devloop").mkdir()
        (self.root / ".devloop/state.sqlite").write_text("ignored state")
        self.assertEqual(first, snapshot(self.root))

    def test_dirty_tracked_change(self):
        first = snapshot(self.root)
        (self.root / "tracked.txt").write_text("changed")
        self.assertNotEqual(first, snapshot(self.root))

    def test_staged_change(self):
        first = snapshot(self.root)
        (self.root / "tracked.txt").write_text("staged")
        self.git("add", "tracked.txt")
        self.assertNotEqual(first, snapshot(self.root))

    def test_untracked_change(self):
        first = snapshot(self.root)
        (self.root / "new.txt").write_text("new")
        self.assertNotEqual(first, snapshot(self.root))

    def test_deleted_file(self):
        first = snapshot(self.root)
        (self.root / "tracked.txt").unlink()
        self.assertNotEqual(first, snapshot(self.root))

    def test_symlink_rejected(self):
        (self.root / "link").symlink_to(self.root / "tracked.txt")
        with self.assertRaises(ValueError):
            snapshot(self.root)

    def test_submodule_rejected(self):
        head = self.git("rev-parse", "HEAD").decode().strip()
        self.git("update-index", "--add", "--cacheinfo", f"160000,{head},submodule")
        with self.assertRaises(ValueError):
            snapshot(self.root)
        (self.root / "submodule").mkdir()
        with self.assertRaises(ValueError):
            snapshot(self.root)

    def test_snapshot_does_not_write_workspace_state(self):
        snapshot(self.root)
        self.assertFalse((self.root / ".devloop").exists())
