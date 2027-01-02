"""Offline checks for explicit OpenCode installation and single-slice safeguards."""
import importlib.util
import json
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "harnesses/opencode"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


worker = load("slice")


class OpenCodeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def test_install_snapshot_restore_and_conflict(self):
        installer = ROOT.parents[1] / "scripts/install_skills.py"
        snapshot = self.root / "snapshot"
        target = self.root / "skills"
        def install(*args):
            return subprocess.run([sys.executable, str(installer), *map(str, args)],
                                  capture_output=True, text=True)
        self.assertEqual(install("--target", snapshot).returncode, 0)
        target.mkdir()
        (target / "custom.txt").write_text("preserve")
        self.assertEqual(install("--source", snapshot, "--target", target).returncode, 0)
        self.assertEqual(install("--source", snapshot, "--target", target).returncode, 0)
        self.assertEqual(install("--source", snapshot, "--verify", target).returncode, 0)
        skill = next(snapshot.iterdir()).name
        (target / skill / "custom.txt").write_text("preserve")
        self.assertNotEqual(install("--source", snapshot, "--target", target).returncode, 0)
        self.assertEqual((target / skill / "custom.txt").read_text(), "preserve")
        self.assertEqual((target / "custom.txt").read_text(), "preserve")

    def test_preflight_rejects_stale_approval_and_path_escape(self):
        (self.root / "file.txt").write_text("approved")
        request = {"revision": "1", "approval": "1", "files": ["file.txt"],
                   "check": ["python3", "-B", "check.py"], "task": "edit", "size": "small"}
        self.assertIn("file.txt", worker.preflight(self.root, request))
        for changes in ({"approval": "0"}, {"files": ["../file.txt"]}, {"files": ["file.txt"] * 2}):
            with self.assertRaises(ValueError):
                worker.preflight(self.root, {**request, **changes})

    def test_small_slice_allows_one_file_or_tightly_coupled_pair(self):
        (self.root / "a.txt").write_text("a")
        (self.root / "b.txt").write_text("b")
        (self.root / "c.txt").write_text("c")
        request = {"revision": "1", "approval": "1", "files": ["a.txt", "b.txt"],
                   "check": ["python3", "-B", "check.py"], "task": "edit", "size": "small"}
        self.assertEqual(set(worker.preflight(self.root, request)), {"a.txt", "b.txt"})
        with self.assertRaises(ValueError):
            worker.preflight(self.root, {**request, "files": ["a.txt", "b.txt", "c.txt"]})
        self.assertEqual(len(worker.preflight(self.root, {**request, "size": "normal",
                                                          "files": ["a.txt", "b.txt", "c.txt"]})), 3)

    def test_interruption_requires_verified_shutdown_and_matching_files(self):
        target = self.root / "sample"
        target.write_text("original")
        evidence = self.root / "evidence"
        evidence.mkdir()
        pending = self.root / "pending.json"
        pending.write_text(json.dumps({"evidence": str(evidence)}))
        record = {"workspace": str(self.root), "after": {"sample": worker.fingerprint(target)},
                  "shutdown_confirmed": False}
        status = evidence / "status.json"
        status.write_text(json.dumps(record))
        with self.assertRaises(ValueError):
            worker.reconcile(self.root, pending)
        record["shutdown_confirmed"] = True
        status.write_text(json.dumps(record))
        target.write_text("changed")
        with self.assertRaises(ValueError):
            worker.reconcile(self.root, pending)
        target.write_text("original")
        self.assertEqual(worker.reconcile(self.root, pending), 0)
        self.assertFalse(pending.exists())
        self.assertTrue((evidence / "reconciled.json").is_file())

    def test_final_edit_event_without_newline_and_scope(self):
        log = self.root / "events"
        record = {"workspace": str(self.root), "before": {"sample": "old"}, "edits": 0}
        event = {"type": "tool_use", "part": {"tool": "edit",
                 "state": {"status": "completed", "input": {"path": str(self.root / "sample")}}}}
        log.write_text(json.dumps(event))
        with patch.object(worker.subprocess, "Popen") as proc:
            proc.poll.return_value = 0
            proc.returncode = 0
            self.assertEqual(worker.observe(proc, log, record, 30, 5, 2), "completed")
            self.assertEqual(record["edits"], 1)
            event["part"]["state"]["input"]["path"] = str(self.root / "outside")
            log.write_text(json.dumps(event))
            self.assertEqual(worker.observe(proc, log, record, 30, 5, 2), "scope_violation")

    def test_post_check_changes_require_recovery(self):
        workspace = self.root / "project"
        workspace.mkdir()
        (workspace / "sample").write_text("old")
        request = self.root / "request.json"
        request.write_text(json.dumps({"revision": "1", "approval": "1", "files": ["sample"],
            "check": [sys.executable, "-c", "from pathlib import Path; Path('extra').write_text('new')"],
            "task": "edit", "size": "small"}))
        args = worker.argparse.Namespace(workspace=workspace, request=request, state=self.root / "state",
                                         model="provider/model", reconcile=False, timeout=None, cli="cli")
        def edit(proc, log, record, *limits):
            (workspace / "sample").write_text("updated")
            record["edits"] = 1
            return "completed"
        with patch.object(worker.subprocess, "Popen") as proc, patch.object(
                worker, "observe", side_effect=edit), patch.object(worker, "stop", return_value=True), patch.object(
                worker.signal, "signal"):
            proc.return_value.pid = 999999
            def launch(*args, **kwargs):
                child = unittest.mock.MagicMock()
                child.pid = 999999
                child.wait.return_value = 0
                if kwargs.get("cwd") == workspace and args[0][0] == sys.executable:
                    (workspace / "extra").write_text("new")
                return child
            proc.side_effect = launch
            self.assertEqual(worker.run(args), 1)
        pending = args.state / "pending.json"
        self.assertTrue(pending.exists())
        status = json.loads(next(args.state.glob("*/status.json")).read_text())
        self.assertEqual(status["status"], "check_scope_violation")
        with patch.object(worker, "group_alive", return_value=False):
            self.assertEqual(worker.reconcile(args.state, pending), 0)

    def test_reconcile_prelaunch_and_reviewed_outside_change(self):
        workspace = self.root / "project"
        workspace.mkdir()
        (workspace / "sample").write_text("old")
        evidence = self.root / "evidence"
        evidence.mkdir()
        pending = self.root / "pending.json"
        before = {"sample": worker.fingerprint(workspace / "sample")}
        record = {"workspace": str(workspace), "before": before, "outside": {},
                  "launch_started": False}
        (workspace / "extra").write_text("reviewed")
        record["outside_after"] = worker.snapshot(workspace, before)
        (evidence / "status.json").write_text(json.dumps(record))
        pending.write_text(json.dumps({"evidence": str(evidence)}))
        self.assertEqual(worker.reconcile(self.root, pending), 0)

    def test_reconcile_refuses_unidentified_or_live_check(self):
        workspace = self.root / "project"
        workspace.mkdir()
        evidence = self.root / "evidence"
        evidence.mkdir()
        pending = self.root / "pending.json"
        pending.write_text(json.dumps({"evidence": str(evidence)}))
        record = {"workspace": str(workspace), "before": {}, "shutdown_confirmed": True,
                  "check_started": True}
        (evidence / "status.json").write_text(json.dumps(record))
        with self.assertRaises(ValueError):
            worker.reconcile(self.root, pending)
        record["check_pid"] = 123
        (evidence / "status.json").write_text(json.dumps(record))
        with patch.object(worker, "group_alive", return_value=True), self.assertRaises(ValueError):
            worker.reconcile(self.root, pending)

    def test_failed_check_launch_can_be_reconciled(self):
        workspace = self.root / "project"
        workspace.mkdir()
        (workspace / "sample").write_text("old")
        request = self.root / "request.json"
        request.write_text(json.dumps({"revision": "1", "approval": "1", "files": ["sample"],
            "check": ["missing-check"], "task": "edit", "size": "small"}))
        args = worker.argparse.Namespace(workspace=workspace, request=request, state=self.root / "state",
                                         model="provider/model", reconcile=False, timeout=None, cli="cli")
        def edit(proc, log, record, *limits):
            (workspace / "sample").write_text("updated")
            record["edits"] = 1
            return "completed"
        child = unittest.mock.MagicMock(pid=999999)
        with patch.object(worker.subprocess, "Popen", side_effect=[child, OSError("launch failed")]), \
             patch.object(worker, "observe", side_effect=edit), \
             patch.object(worker, "stop", return_value=True), patch.object(worker.signal, "signal"):
            with self.assertRaises(OSError):
                worker.run(args)
        record = json.loads(next(args.state.glob("*/status.json")).read_text())
        self.assertFalse(record["check_started"])
        self.assertTrue(record["check_shutdown_confirmed"])
        with patch.object(worker, "group_alive", return_value=False):
            self.assertEqual(worker.reconcile(args.state, args.state / "pending.json"), 0)

    def test_activity_without_edits_does_not_reset_stall(self):
        log = self.root / "events"
        log.write_text(json.dumps({"type": "tool_use", "part": {"tool": "read",
                       "state": {"status": "completed"}}}) + "\n")
        with patch.object(worker.time, "monotonic", side_effect=[0, 1, 10]):
            with patch.object(worker.subprocess, "Popen") as proc:
                proc.poll.return_value = None
                self.assertEqual(worker.observe(proc, log, {}, 30, 5, 2), "stalled")


if __name__ == "__main__":
    unittest.main()
