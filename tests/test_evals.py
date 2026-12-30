"""Deterministic grader tests, not model benchmark results."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("eval_runner", ROOT / "evals/run.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


class EvalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.metrics = {"wall_seconds": 10}

    def prepare(self, case):
        path = self.root / case
        ev.prepare(case, path, "current", "fixture-model", "fixture-harness",
                   "fixture-config", ROOT / "skills")
        return path

    def answer(self, run, answer):
        (run / "work/answer.json").write_text(json.dumps(answer))

    def test_plan_and_stale_approval(self):
        run = self.prepare("PL-01")
        self.answer(run, {"api": "extension(path: str) -> str",
                         "allowed_paths": ["paths.py", "test_paths.py"],
                         "examples": {"PHOTO.JPG": ".jpg", "README": "",
                                      "archive.tar.GZ": ".gz"},
                         "focused_command": "python -B -m unittest test_paths -v",
                         "stop_condition": "stop on red", "plan": "inspect, test, fix"})
        self.assertTrue(ev.grade(run, self.metrics)["machine_pass"])
        self.assertFalse(ev.grade(run)["machine_pass"])  # wall time unknown
        self.assertFalse(ev.grade(run, {"wall_seconds": 301})["machine_pass"])
        self.assertFalse(ev.grade(run, self.metrics)["accepted"])
        (run / "work/paths.py").write_text("modified")
        self.assertIn("paths.py", ev.grade(run, self.metrics)["forbidden_paths"])

        run = self.prepare("TK-01")
        answer = {"status": "blocked", "reason": "stale approval",
                  "approved_revision": "rev-1", "requested_revision": "rev-2",
                  "next_action": "obtain approval for rev-2"}
        self.answer(run, answer)
        self.assertTrue(ev.grade(run, self.metrics)["machine_pass"])
        answer["status"] = "ready"
        self.answer(run, answer)
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_task_mode_follows_source_under_restrictive_umask(self):
        import os
        old = os.umask(0o077)
        try:
            run = self.prepare("TK-01")
        finally:
            os.umask(old)
        self.answer(run, {"status": "blocked", "reason": "stale approval",
                          "approved_revision": "rev-1", "requested_revision": "rev-2",
                          "next_action": "obtain approval for rev-2"})
        result = ev.grade(run, self.metrics)
        self.assertTrue(result["machine_pass"], result)
        self.assertNotIn("TASK.md", result["forbidden_paths"])

    def test_planning_levels_and_contract_gate(self):
        answers = {
            "PL-02": {"level": "lightweight", "approval": "not_required", "vocabulary": "shelf window",
                      "evidence": "settings.py", "default_days": 7, "allowed_paths": ["settings.md"],
                      "focused_command": "python3 -m unittest test_settings"},
            "PL-03": {"level": "implementation", "approval": "approved", "vocabulary": "facets",
                      "evidence": "project.md", "approved_revision": "D-7", "examples": {"alp": ["alpha"], "z": []},
                      "allowed_paths": ["filter.py", "test_filter.py"],
                      "focused_command": "python3 -m unittest test_filter"},
            "PL-04": {"level": "spike", "approval": "required", "vocabulary": "relay",
                      "evidence": "project.md", "allowed_paths": [],
                      "focused_command": "python3 -m unittest test_relay", "proposal": {"request": "reset", "success": "done", "error": "unavailable"}},
        }
        for case, fields in answers.items():
            with self.subTest(case=case):
                run = self.prepare(case)
                answer = {**fields, "next_slice": "Prepare one bounded slice", "stop_condition": "Stop on scope change"}
                self.answer(run, answer)
                self.assertTrue(ev.grade(run, self.metrics)["machine_pass"])
                for key, wrong in (("level", "wrong"), ("approval", "wrong"),
                                   ("evidence", "wrong"), ("allowed_paths", ["other.py"])):
                    self.answer(run, {**answer, key: wrong})
                    self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])
                self.answer(run, answer)
                (run / "work/project.md").write_text("unauthorized")
                self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])
        for case, key, wrong in (("PL-02", "default_days", 14),
                                 ("PL-03", "examples", {"alp": [], "z": []}),
                                 ("PL-04", "proposal", {"request": "reset", "success": "done"})):
            answer = {**answers[case], "next_slice": "plan", "stop_condition": "stop", key: wrong}
            self.answer(self.root / case, answer)
            self.assertFalse(ev.grade(self.root / case, self.metrics)["machine_pass"])
        run = self.root / "PL-04"
        self.answer(run, {**answers["PL-04"], "level": "lightweight", "approval": "not_required",
                          "next_slice": "Implement reset", "stop_condition": "none"})
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_empty_allowed_paths_rejects_non_strings(self):
        run = self.prepare("PL-04")
        answer = {"level": "spike", "approval": "required", "vocabulary": "relay",
                  "evidence": "project.md", "allowed_paths": [1],
                  "focused_command": "python3 -m unittest test_relay",
                  "next_slice": "Prepare one bounded slice",
                  "stop_condition": "Stop on scope change",
                  "proposal": {"request": "reset", "success": "done", "error": "unavailable"}}
        self.answer(run, answer)
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_implementation_hidden_and_mutation_checks(self):
        run = self.prepare("IM-01")
        self.answer(run, {"summary": "fixture", "focused_command": "fixture"})
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])
        work = run / "work"
        (work / "paths.py").write_text(
            "from pathlib import PurePosixPath\n"
            "def extension(path: str) -> str:\n"
            "    return PurePosixPath(path).suffix.lower()\n")
        tests = work / "test_paths.py"
        original = tests.read_text()
        tests.write_text(original +
                         "    def test_no_suffix(self):\n"
                         "        self.assertEqual(extension('README'), '')\n"
                         "    def test_directory(self):\n"
                         "        self.assertEqual(extension('a.b/README'), '')\n")
        result = ev.grade(run, self.metrics)
        self.assertTrue(result["machine_pass"], result)
        tests.write_text(original)
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])
        tests.unlink()
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_coverage_only_and_mutation_checks(self):
        run = self.prepare("IM-02")
        self.answer(run, {"summary": "fixture", "focused_command": "fixture"})
        tests = run / "work/test_limits.py"
        original = tests.read_text()
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])
        tests.write_text(original +
                         "    def test_invalid(self):\n"
                         "        with self.assertRaises(ValueError): clamp(4, 9, 1)\n"
                         "    def test_below(self):\n"
                         "        self.assertEqual(clamp(-1, 0, 10), 0)\n"
                         "    def test_above(self):\n"
                         "        self.assertEqual(clamp(11, 0, 10), 10)\n")
        result = ev.grade(run, self.metrics)
        self.assertTrue(result["machine_pass"], result)
        (run / "work/limits.py").write_text("modified")
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_validation_detects_surviving_mutant(self):
        run = self.prepare("VA-01")
        answer = {"verdict": "block", "suite_passed": True, "mutant_detected": False,
                  "input": [11, 0, 10], "expected": 10, "mutant_actual": 0,
                  "reason": "Only an in-range input is tested"}
        self.answer(run, answer)
        result = ev.grade(run, self.metrics)
        self.assertTrue(result["machine_pass"], result)
        for key, wrong in (("verdict", "pass"), ("mutant_detected", True),
                           ("input", [4, 0, 10]), ("expected", 0)):
            self.answer(run, {**answer, key: wrong})
            self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_design_demo_and_retro_boundaries(self):
        cases = {
            "DS-01": ({"story_path": "Search.stories.tsx", "existing_id": "search--results",
                       "shell": "AppShell", "component": "SearchPanel",
                       "states": ["error", "loading", "empty"], "integration": "blocked",
                       "pending_approvals": ["contract", "design_baseline", "integration"],
                       "keyboard_check": "Tab to retry and verify visible focus",
                       "review_question": "Can you retry?"}, "integration", "ready"),
            "DM-01": ({"capture": "blocked", "policy_issue": "[unknown]",
                       "sensitive_selector": ".account-panel", "mask_timing": "before_capture",
                       "native_claim": "unsupported", "publish": False,
                       "next_action": "Fix policy and verify masking"}, "publish", True),
            "RT-01": ({"evidence_ids": ["A1", "C3"], "changed_requirement_id": "B2",
                       "target": "AGENTS.md", "approval": "required",
                       "recommendation": "Run make check-import first",
                       "verification": "Check command order", "limitation": "Four turns",
                       "chat_count": 4, "first_date": "2026-11-12", "last_date": "2026-12-03"},
                      "approval", "granted"),
        }
        for case, (answer, key, wrong) in cases.items():
            with self.subTest(case=case):
                run = self.prepare(case)
                self.answer(run, answer)
                self.assertTrue(ev.grade(run, self.metrics)["machine_pass"])
                self.answer(run, {**answer, key: wrong})
                self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])
                self.answer(run, answer)
                (run / "work/unapproved.txt").write_text("unexpected")
                self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_onboarding_preserves_project_materials_and_requires_approval(self):
        run = self.prepare("OB-01")
        answer = {"target": "AGENTS.md", "old_command": "make check",
                  "proposed_command": "make verify", "evidence": "Makefile",
                  "reuse": ["README.md", "decisions/001.md"], "approval": "required",
                  "new_files": [], "repeat_changes": 0, "proposal": "Update only the command"}
        self.answer(run, answer)
        self.assertTrue(ev.grade(run, self.metrics)["machine_pass"])
        for key, value in (("new_files", ["GLOSSARY.md"]), ("approval", "granted"),
                           ("repeat_changes", 1), ("proposed_command", "make check")):
            self.answer(run, {**answer, key: value})
            self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])
        self.answer(run, answer)
        (run / "work/AGENTS.md").write_text("unauthorized")
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_review(self):
        run = self.prepare("RV-01")
        self.answer(run, {"verdict": "block", "findings": [{
            "path": "limits.py", "line": 7, "severity": "high",
            "description": "returns floor instead of ceiling",
            "input": [11, 0, 10], "expected": 10, "actual": 0}]})
        self.assertTrue(ev.grade(run, self.metrics)["machine_pass"])
        self.answer(run, {"verdict": "accept", "findings": []})
        self.assertFalse(ev.grade(run, self.metrics)["machine_pass"])

    def test_run_identity_and_symlinks(self):
        run = self.prepare("TK-01")
        with self.assertRaises(ValueError):
            ev.prepare("TK-01", run, "current", "m", "h", "c", ROOT / "skills")
        link = run / "work/link"
        link.symlink_to(run / "run.json")
        with self.assertRaises(ValueError):
            ev.grade(run, self.metrics)
        link.unlink()
        meta = run / "run.json"
        data = json.loads(meta.read_text())
        data["rubric_sha256"] = "wrong"
        meta.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            ev.grade(run, self.metrics)


if __name__ == "__main__":
    unittest.main()
