import subprocess
import tempfile
import unittest
from pathlib import Path

from devloop.workflow import Workflow, digest
from devloop.harnesses.base import AgentResult


class FakeAgent:
    def execute(self, request):
        return AgentResult("completed", 0, 0.1, "Review evidence", "")


class GitSnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "DevLoop Test")
        (self.root / ".gitignore").write_text(".devloop/\nignored.txt\n")
        (self.root / "tracked.txt").write_text("original")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        config = {
            "harnesses": {"fake": {"type": "fake"}},
            "agents": {role: {"harness": "fake", "provider": "fake", "model": role}
                       for role in ("implementer", "reviewer")},
            "workflow": {"local_attempts": 1},
        }
        self.w = Workflow(self.root, config, lambda *a: FakeAgent(), lambda: True)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def test_stable_and_ignored(self):
        first = self.w.snapshot()
        (self.root / "ignored.txt").write_text("ignored")
        self.assertEqual(first, self.w.snapshot())

    def test_tracked_change(self):
        first = self.w.snapshot()
        (self.root / "tracked.txt").write_text("changed")
        self.assertNotEqual(first, self.w.snapshot())

    def test_untracked_change(self):
        first = self.w.snapshot()
        (self.root / "new.txt").write_text("new")
        self.assertNotEqual(first, self.w.snapshot())

    def test_deleted_file(self):
        first = self.w.snapshot()
        (self.root / "tracked.txt").unlink()
        self.assertNotEqual(first, self.w.snapshot())

    def test_symlink_rejected(self):
        (self.root / "link").symlink_to(self.root / "tracked.txt")
        with self.assertRaises(ValueError):
            self.w.snapshot()

    def test_actual_review_approval(self):
        self.w.save_plan("1", "plan")
        self.w.approve("1", digest("plan"))
        self.assertEqual(self.w.run("1"), "awaiting_review")
        rev = self.w.status("1")["review_revision"]
        self.w.review_approve("1", rev)
        self.assertEqual(self.w.status("1")["state"], "review_approved")

    def test_actual_change_blocks_review(self):
        self.w.save_plan("1", "plan")
        self.w.approve("1", digest("plan"))
        self.w.run("1")
        rev = self.w.status("1")["review_revision"]
        (self.root / "tracked.txt").write_text("changed after review")
        with self.assertRaises(ValueError):
            self.w.review_approve("1", rev)
