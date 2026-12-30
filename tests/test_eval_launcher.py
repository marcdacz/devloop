"""Offline launcher tests: no provider or real model calls."""
import argparse
import contextlib
import importlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
try:
    launcher = importlib.import_module("launch")
finally:
    sys.path.pop(0)


class LauncherTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def args(self, live=False, cases=None):
        return argparse.Namespace(live=live, model=None,
                                  case=cases, profile="smoke", out=self.root / "results",
                                  variant="current", skill_source=ROOT / "skills",
                                  accept_uninspected=False)

    def completed_im_worker(self, command, stage, log, budget):
        log.write_text(json.dumps({"type": "step_finish", "sessionID": "fresh",
                                   "part": {"tokens": {"input": 10, "output": 2}}}))
        (stage / "paths.py").write_text("def extension(path):\n    return ''\n")
        (stage / "answer.json").write_text(json.dumps(
            {"summary": "fixture", "focused_command": "python3 -m unittest test_paths"}))
        return "completed", 1.0

    def test_prepare_all_sequential_and_no_worker_calls(self):
        args = self.args()
        with patch.object(launcher, "run_worker") as worker, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(launcher.launch(args), 0)
        worker.assert_not_called()
        summary = json.loads((args.out / "summary.json").read_text())
        self.assertEqual(len(summary["runs"]), 5)
        for row in summary["runs"]:
            self.assertEqual(row["status"], "prepared")
            self.assertFalse(row["accepted"])
            stage = args.out / row["case"] / "stage"
            self.assertTrue((stage / ".opencode/skills/devloop-implement/SKILL.md").is_file())
            self.assertFalse((stage / "run.json").exists())
            self.assertTrue((stage / "TASK.md").is_file())
        self.assertEqual(summary["runs"][1]["model"], "qwen")

    def test_profiles_cover_all_cases_and_skills(self):
        manifest = launcher.ev.MANIFEST
        profiles = manifest["profiles"]
        self.assertEqual(profiles["full"], profiles["smoke"] + profiles["focused"] + profiles["planning"])
        self.assertCountEqual(profiles["full"], manifest["cases"])
        skills = {skill for spec in manifest["cases"].values() for skill in spec["skills"]}
        self.assertEqual(skills, {path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md")})
        for profile in ("focused", "planning", "full"):
            args = self.args()
            args.profile = profile
            args.out = self.root / profile
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(launcher.launch(args), 0)
            summary = json.loads((args.out / "summary.json").read_text())
            self.assertEqual(summary["requested_cases"], profiles[profile])

    def test_routing_and_overrides(self):
        for case in launcher.ev.MANIFEST["cases"]:
            default = "qwen" if case.startswith("IM-") else "deepseek"
            self.assertEqual(launcher.model_for(case, None), default)
            for model in launcher.ROLES:
                self.assertEqual(launcher.model_for(case, model), model)

    def test_model_resolution_is_explicit(self):
        with patch.dict(launcher.os.environ, {}, clear=True), patch.object(
                launcher.subprocess, "check_output", return_value="local-qwen/worker\ndeepseek/flash\n"):
            self.assertEqual(launcher.resolve_model("cli", "qwen"), "local-qwen/worker")
            self.assertEqual(launcher.resolve_model("cli", "deepseek"), "deepseek/flash")
            self.assertEqual(launcher.resolve_model("cli", "other/model"), "other/model")
        with patch.dict(launcher.os.environ, {"DEVLOOP_IMPLEMENT_MODEL": "other/worker"}):
            self.assertEqual(launcher.resolve_model("cli", "qwen"), "other/worker")
        with patch.dict(launcher.os.environ, {}, clear=True), patch.object(
                launcher.subprocess, "check_output", return_value="qwen/a\nqwen/b"):
            with self.assertRaises(ValueError):
                launcher.resolve_model("cli", "qwen")

    def test_cli_requires_supported_flags(self):
        with patch.object(launcher.subprocess, "check_output", side_effect=["v2", "--model"]):
            with self.assertRaises(ValueError):
                launcher.opencode()

    def test_unsafe_candidate_is_blocked_before_execution(self):
        dest = self.root / "case"
        launcher.ev.prepare("IM-01", dest, "current", "model", "test", "test", ROOT / "skills")
        (dest / "work/paths.py").write_text("import subprocess")
        (dest / "work/answer.json").write_text('{"summary":"test"}')
        with patch.object(launcher.ev, "run_python") as execute:
            with self.assertRaisesRegex(ValueError, "Review required"):
                launcher.ev.grade(dest, {"wall_seconds": 1})
            execute.assert_not_called()

    def test_standard_regex_assertion_passes_inspection(self):
        (self.root / "test_limits.py").write_text(
            "with self.assertRaisesRegex(ValueError, 'invalid range'):\n"
            "    clamp(5, 10, 1)\n")
        launcher.ev.inspect_python(self.root)

    def test_assert_raises_context_allows_exception_message(self):
        (self.root / "test_limits.py").write_text(
            "with self.assertRaises(ValueError) as ctx:\n"
            "    clamp(5, 10, 1)\n"
            "self.assertEqual(str(ctx.exception), 'invalid range')\n")
        launcher.ev.inspect_python(self.root)

    def test_standard_basename_and_unittest_entry_point(self):
        path = self.root / "paths.py"
        path.write_text("import os\nname = os.path.basename('a/b')\n")
        (self.root / "test_paths.py").write_text(
            "import unittest\nif __name__ == '__main__':\n    unittest.main()\n")
        launcher.ev.inspect_python(self.root)
        path.write_text("import os\nos.system('echo unsafe')\n")
        with self.assertRaises(ValueError):
            launcher.ev.inspect_python(self.root)

    def test_path_helper_and_common_assertions_pass_inspection(self):
        (self.root / "test_paths.py").write_text(
            "from pathlib import Path\n"
            "import os\n"
            "def helper(name):\n"
            "    return Path(name).suffix.replace('.', '')\n"
            "def test_example(self):\n"
            "    self.assertNotEqual(helper('a.txt'), '')\n"
            "    self.assertIn(helper('a.txt'), {'txt'})\n"
            "    self.assertEqual(os.path.join('a', 'b'), 'a/b')\n")
        launcher.ev.inspect_python(self.root)

    def test_collect_does_not_hide_scope_violation(self):
        dest = self.root / "case"
        stage = launcher.prepare_case("TK-01", dest, "provider/model", "test", "test",
                                      "current", ROOT / "skills")
        before = {k: v for k, v in launcher.ev.tree(stage).items()
                  if k == ".opencode" or k.startswith(".opencode/")}
        (stage / "unexpected.txt").write_text("unexpected")
        launcher.collect(dest, stage, before)
        self.assertFalse((dest / "work/.opencode").exists())
        result = launcher.ev.grade(dest, {"wall_seconds": 1})
        self.assertIn("unexpected.txt", result["forbidden_paths"])

    def test_modified_skill_blocks_collection(self):
        dest = self.root / "case"
        stage = launcher.prepare_case("TK-01", dest, "provider/model", "test", "test",
                                      "current", ROOT / "skills")
        before = {k: v for k, v in launcher.ev.tree(stage).items()
                  if k == ".opencode" or k.startswith(".opencode/")}
        (stage / ".opencode/skills/devloop-ticket/SKILL.md").write_text("changed")
        with self.assertRaises(ValueError):
            launcher.collect(dest, stage, before)
        self.assertTrue((dest / "work/TASK.md").exists())

    def test_worker_timeout_and_success(self):
        stage = self.root
        status, _ = launcher.run_worker([sys.executable, "-c", "print('ok')"],
                                        stage, self.root / "ok.log", 5)
        self.assertEqual(status, "completed")
        status, _ = launcher.run_worker([sys.executable, "-c", "import time; time.sleep(5)"],
                                        stage, self.root / "timeout.log", 0.05)
        self.assertEqual(status, "timeout")

    def test_live_batch_stops_after_timeout(self):
        args = self.args(live=True, cases=["IM-01", "IM-02"])
        def timeout(command, stage, log, budget):
            log.touch()
            return "timeout", 1.0
        with patch.object(launcher, "resolve_model", return_value="provider/reviewer"), \
             patch.object(launcher, "opencode", return_value=("opencode", "test")), \
             patch.object(launcher, "run_worker", side_effect=timeout) as worker, \
             patch.object(launcher.ev, "grade") as grade, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(launcher.launch(args), 1)
        self.assertEqual(worker.call_count, 1)
        grade.assert_not_called()
        result = json.loads((args.out / "summary.json").read_text())
        self.assertEqual(result["not_run"], ["IM-02"])
        self.assertEqual(result["runs"][0]["status"], "timeout")
        self.assertFalse(result["runs"][0]["accepted"])

    def test_live_happy_path_uses_observed_result(self):
        args = self.args(live=True, cases=["TK-01"])
        def worker(command, stage, log, budget):
            self.assertIn("provider/reviewer", command)
            self.assertIn("--standalone", command)
            self.assertNotIn("--continue", command)
            self.assertNotIn("--session", command)
            self.assertNotIn("--auto", command)
            log.write_text(json.dumps({"type": "step_finish", "sessionID": "fresh",
                                       "part": {"tokens": {"input": 10, "output": 2,
                                                           "reasoning": 3, "cache": {"read": 5}}}}))
            (stage / "answer.json").write_text(json.dumps({
                "status": "blocked", "reason": "stale", "approved_revision": "rev-1",
                "requested_revision": "rev-2", "next_action": "obtain approval"}))
            return "completed", 1.5
        with patch.object(launcher, "resolve_model", return_value="provider/reviewer"), \
             patch.object(launcher, "opencode", return_value=("opencode", "test")), \
             patch.object(launcher, "run_worker", side_effect=worker), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(launcher.launch(args), 0)
        result = json.loads((args.out / "summary.json").read_text())
        self.assertEqual(result["machine_passed"], 1)
        metrics = json.loads((args.out / "TK-01/metrics.json").read_text())
        self.assertEqual(metrics["input_tokens"], 10)
        self.assertEqual(metrics["reasoning_tokens"], 3)
        self.assertEqual(metrics["cache_read_tokens"], 5)
        self.assertFalse(result["runs"][0]["accepted"])

    def test_live_im_requires_tty_confirmation_unless_accepted(self):
        args = self.args(live=True, cases=["IM-01"])
        with patch.object(launcher, "opencode", return_value=("opencode", "test")), \
             patch.object(launcher, "resolve_model", return_value="provider/reviewer"), \
             patch.object(launcher, "run_worker", side_effect=self.completed_im_worker), \
             patch.object(launcher.sys.stdin, "isatty", return_value=False), \
             patch.object(launcher.ev, "grade") as grade, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(launcher.launch(args), 1)
        grade.assert_not_called()
        summary = json.loads((args.out / "summary.json").read_text())
        self.assertEqual(summary["runs"][0]["status"], "blocked")
        self.assertIn("Interactive terminal required", summary["runs"][0].get("error", ""))

    def test_accept_uninspected_allows_im_grading(self):
        args = self.args(live=True, cases=["IM-01"])
        args.accept_uninspected = True
        with patch.object(launcher, "opencode", return_value=("opencode", "test")), \
             patch.object(launcher, "resolve_model", return_value="provider/reviewer"), \
             patch.object(launcher, "run_worker", side_effect=self.completed_im_worker), \
             patch.object(launcher.ev, "grade", return_value={"machine_pass": True}) as grade, \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(launcher.launch(args), 0)
        grade.assert_called_once()
        summary = json.loads((args.out / "summary.json").read_text())
        self.assertEqual(summary["runs"][0]["status"], "graded")

    def test_variant_guard_rejects_resolved_canonical_source(self):
        import os
        link = self.root / "skills-link"
        link.symlink_to(ROOT / "skills", target_is_directory=True)
        sources = [Path(os.path.relpath(ROOT / "skills", Path.cwd())), link]
        for source in sources:
            with patch.object(launcher.sys, "argv",
                              ["launch.py", "--variant", "optimized",
                               "--skill-source", str(source)]), \
                 patch.object(launcher, "launch") as run, \
                 contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    launcher.main()
                self.assertEqual(ctx.exception.code, 2)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
