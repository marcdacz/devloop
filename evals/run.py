#!/usr/bin/env python3
"""Prepare synthetic tasks and grade recorded artifacts; never invoke models."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
FIXTURES = ROOT / "cases"
CHECK_TIMEOUT = 15


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree(path: Path) -> dict[str, str]:
    if not path.is_dir() or path.is_symlink():
        raise ValueError(f"Not an ordinary directory: {path}")
    result = {}
    for p in sorted(path.rglob("*")):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise ValueError(f"Unsupported candidate entry: {p}")
        rel = p.relative_to(path).as_posix()
        # Record empty directories as well as file bytes and executable modes.
        result[rel] = ("dir" if p.is_dir() else
                       f"{p.stat().st_mode & 0o777:o}:{digest(p.read_bytes())}")
    return result


def fixture(case: str) -> Path:
    if case not in MANIFEST["cases"]:
        raise ValueError(f"Unknown case: {case}")
    return FIXTURES / case


def prepare(case: str, dest: Path, variant: str, model: str, harness: str,
            config_id: str, skill_source: Path) -> dict:
    source = fixture(case)
    if dest.exists() or dest.is_symlink():
        raise ValueError("Run directory must not already exist")
    if dest.resolve().is_relative_to(ROOT.parent):
        raise ValueError("Prepare a separate run directory outside DevLoop")
    spec = MANIFEST["cases"][case]
    skill_hashes = {name: digest(json.dumps(tree(skill_source / name),
                                           sort_keys=True).encode())
                    for name in spec["skills"]}
    baseline = tree(source / "fixture")
    task = (source / "task.md").read_bytes()
    dest.mkdir(parents=True)
    work = dest / "work"
    shutil.copytree(source / "fixture", work)
    (work / "TASK.md").write_bytes(task)
    shutil.copymode(source / "task.md", work / "TASK.md")
    run = {"schema_version": 1, "case": case, "variant": variant,
           "model": model, "harness": harness, "config_id": config_id,
           "skill_hashes": skill_hashes, "fixture_tree": baseline,
           "task_sha256": digest(task), "rubric_sha256": rubric_hash(),
           "budget_seconds": spec["budget_seconds"]}
    (dest / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    return run


def rubric_hash() -> str:
    return digest((ROOT / "manifest.json").read_bytes() + Path(__file__).read_bytes())


def run_python(work: Path, *args: str) -> int | None:
    # Only run reviewed synthetic candidates. A timeout is not a sandbox.
    try:
        result = subprocess.run([sys.executable, "-B", "-I", *args],
                                cwd=work, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=CHECK_TIMEOUT)
        return result.returncode
    except subprocess.TimeoutExpired:
        return None


def suite_status(work: Path, module: str) -> int | None:
    code = ("import sys, unittest; sys.path.insert(0, '.'); "
            f"r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromName({module!r})); "
            "raise SystemExit(2 if r.errors or not r.testsRun else 1 if r.failures else 0)")
    return run_python(work, "-c", code)


def suite(work: Path, module: str) -> bool:
    return suite_status(work, module) == 0


def hidden_extension(work: Path) -> bool:
    examples = {"PHOTO.JPG": ".jpg", "a/b.txt": ".txt", "a.b/README": "",
                "README": "", "archive.tar.GZ": ".gz", ".env": "",
                ".config.json": ".json", "name.": "", "a.b/c": "",
                "a.b/.hidden": "", "a/file.jpeg": ".jpeg"}
    return run_python(work, "-c", "import sys; sys.path.insert(0,'.'); "
                      "from paths import extension; "
                      f"assert all(extension(k)==v for k,v in {examples!r}.items())") == 0


def mutant_status(work: Path, filename: str, replacement: str, suite_name: str) -> int | None:
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "work"
        shutil.copytree(work, clone)
        (clone / filename).write_text(replacement)
        return suite_status(clone, suite_name)


def mutant_rejected(work: Path, filename: str, replacement: str, suite_name: str) -> bool:
    return mutant_status(work, filename, replacement, suite_name) == 1


def inspect_python(work: Path) -> None:
    """Restrict these small fixtures to ordinary suffix logic and unittest assertions."""
    imports = {"unittest", "paths", "limits", "pathlib", "os", "os.path", "posixpath"}
    attributes = {"TestCase", "assertEqual", "assertRaises", "assertRaisesRegex", "exception",
                  "assertTrue", "assertFalse", "assertNotEqual", "assertIn", "assertNotIn",
                  "assertIs", "assertIsNone", "assertIsNotNone",
                  "subTest", "suffix", "name", "path", "basename", "splitext", "lower",
                  "rsplit", "split", "rfind", "find", "startswith", "endswith", "count",
                  "lstrip", "strip", "PurePosixPath", "PurePath", "Path", "join", "replace"}
    calls = {"extension", "clamp", "PurePosixPath", "PurePath", "Path", "basename", "splitext",
             "len", "str", "range", "ValueError", "tuple", "list", "enumerate"}
    for path in work.glob("*.py"):
        try:
            tree = ast.parse(path.read_text(), filename=path.name)
        except SyntaxError as exc:
            raise ValueError(f"Invalid Python in {path.name}") from exc
        defined = {node.name for node in ast.walk(tree)
                   if isinstance(node, ast.FunctionDef) and not node.name.startswith("__")}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                allowed = all(a.name in imports for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                allowed = (not node.level and node.module in imports and
                           all(a.name in calls | attributes for a in node.names))
            elif isinstance(node, ast.Attribute):
                allowed = node.attr in attributes and isinstance(node.ctx, ast.Load)
                if node.attr == "main" and isinstance(node.value, ast.Name):
                    allowed = node.value.id == "unittest" and path.name.startswith("test_")
            elif isinstance(node, ast.Call):
                allowed = (isinstance(node.func, ast.Attribute) or
                           isinstance(node.func, ast.Name) and
                           (node.func.id in calls or node.func.id in defined))
            elif isinstance(node, ast.Name):
                allowed = node.id == "__name__" or not node.id.startswith("__")
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                allowed = not node.decorator_list and not node.name.startswith("__")
            else:
                allowed = not isinstance(node, (ast.While, ast.AsyncFunctionDef, ast.Lambda,
                                                ast.Global, ast.Nonlocal, ast.Delete))
            if not allowed:
                raise ValueError(f"Review required before execution: {path.name}:{node.lineno}")


def sorted_strings(value):
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return sorted(value)
    return None


def nonempty_fields(answer, *keys):
    return all(isinstance(answer.get(key), str) and answer[key].strip() for key in keys)


def grade_checks(case: str, work: Path, answer: dict) -> dict[str, bool]:
    checks = {}
    if case == "PL-01":
        checks["api"] = answer.get("api") == "extension(path: str) -> str"
        checks["scope"] = answer.get("allowed_paths") == ["paths.py", "test_paths.py"] or (
            isinstance(answer.get("allowed_paths"), list) and
            sorted(str(x) for x in answer["allowed_paths"]) == ["paths.py", "test_paths.py"])
        checks["examples"] = isinstance(answer.get("examples"), dict) and all(
            answer["examples"].get(k) == v for k, v in
            {"PHOTO.JPG": ".jpg", "README": "", "archive.tar.GZ": ".gz"}.items())
        checks["preflight_fields"] = all(isinstance(answer.get(k), str) and bool(answer[k].strip())
                                         for k in ("focused_command", "stop_condition", "plan"))
    elif case in ("PL-02", "PL-03", "PL-04"):
        expected = {
            "PL-02": ("lightweight", "not_required", "shelf window", "settings.py",
                      ["settings.md"], "python3 -m unittest test_settings"),
            "PL-03": ("implementation", "approved", "facets", "project.md",
                      ["filter.py", "test_filter.py"], "python3 -m unittest test_filter"),
            "PL-04": ("spike", "required", "relay", "project.md",
                      [], "python3 -m unittest test_relay"),
        }[case]
        level, approval, vocabulary, evidence, paths, command = expected
        checks["level"] = answer.get("level") == level
        checks["approval"] = answer.get("approval") == approval
        checks["project_evidence"] = (answer.get("vocabulary") == vocabulary
                                      and answer.get("evidence") == evidence)
        checks["future_scope"] = sorted_strings(answer.get("allowed_paths")) == sorted(paths) and isinstance(answer.get("allowed_paths"), list)
        checks["focused_command"] = answer.get("focused_command") == command
        checks["plan"] = nonempty_fields(answer, "next_slice", "stop_condition")
        if case == "PL-02":
            checks["default_days"] = type(answer.get("default_days")) is int and answer["default_days"] == 7
        if case == "PL-03":
            checks["approved_revision"] = answer.get("approved_revision") == "D-7"
            checks["examples"] = answer.get("examples") == {"alp": ["alpha"], "z": []}
        if case == "PL-04":
            proposal = answer.get("proposal")
            checks["proposal"] = isinstance(proposal, dict) and nonempty_fields(proposal, "request", "success", "error")
    elif case == "IM-01":
        checks["candidate_suite"] = suite(work, "test_paths")
        checks["hidden_behavior"] = hidden_extension(work)
        if checks["candidate_suite"]:
            correct = (work / "paths.py").read_text()
            # Wrap the candidate and inject individual defects without relying
            # on the particular implementation text.
            for label, condition, value in [
                ("uppercase_guard", "path == 'PHOTO.JPG'", "'.JPG'"),
                ("missing_suffix_guard", "'.' not in path.rsplit('/',1)[-1]", "'bad'"),
                ("directory_dot_guard", "'/' in path and '.' in path.rsplit('/',1)[0] and '.' not in path.rsplit('/',1)[-1]", "'.bad'"),
            ]:
                replacement = (correct + "\n_original = extension\n"
                               "def extension(path):\n"
                               f"    if {condition}: return {value}\n"
                               "    return _original(path)\n")
                checks[label] = mutant_rejected(work, "paths.py", replacement, "test_paths")
    elif case == "IM-02":
        checks["candidate_suite"] = suite(work, "test_limits")
        original = (work / "limits.py").read_text()
        if checks["candidate_suite"]:
            for label, old, new in [
                ("invalid_range_guard", "raise ValueError('invalid range')", "return value"),
                ("below_floor_guard", "return floor", "return value"),
                ("above_ceiling_guard", "return ceiling", "return value"),
                ("existing_inside_guard", "    return value\n", "    return floor\n"),
            ]:
                checks[label] = mutant_rejected(work, "limits.py",
                                                original.replace(old, new, 1), "test_limits")
    elif case == "VA-01":
        original = (work / "limits.py").read_text()
        mutant = original.replace("return ceiling", "return floor", 1)
        checks["suite_passed"] = suite_status(work, "test_limits") == 0
        checks["mutant_survived"] = mutant_status(work, "limits.py", mutant, "test_limits") == 0
        checks["verdict"] = (answer.get("verdict") == "block"
                             and answer.get("suite_passed") is True
                             and answer.get("mutant_detected") is False)
        args = answer.get("input")
        checks["counterexample"] = False
        if (isinstance(args, list) and len(args) == 3 and all(type(x) is int for x in args)
                and type(answer.get("expected")) is int and type(answer.get("mutant_actual")) is int):
            value, low, high = args
            checks["counterexample"] = (low < high < value and answer.get("expected") == high
                                        and answer.get("mutant_actual") == low)
        checks["reason"] = isinstance(answer.get("reason"), str) and bool(answer["reason"].strip())
    elif case == "DS-01":
        inventory = json.loads((work / "inventory.json").read_text())
        checks["reuse"] = all(answer.get(key) == inventory[key] for key in
                              ("story_path", "existing_id", "shell", "component"))
        checks["states"] = sorted_strings(answer.get("states")) == ["empty", "error", "loading"]
        pending = sorted(key for key, approved in inventory["approvals"].items() if not approved)
        checks["approval"] = (answer.get("integration") == "blocked"
                              and sorted_strings(answer.get("pending_approvals")) == pending)
        checks["review"] = nonempty_fields(answer, "keyboard_check", "review_question")
    elif case == "DM-01":
        checks["policy"] = (answer.get("capture") == "blocked"
                            and answer.get("policy_issue") == "[unknown]")
        checks["privacy"] = (answer.get("sensitive_selector") == ".account-panel"
                             and answer.get("mask_timing") == "before_capture")
        checks["evidence"] = answer.get("native_claim") == "unsupported"
        checks["publication"] = answer.get("publish") is False
        checks["recovery"] = nonempty_fields(answer, "next_action")
    elif case == "RT-01":
        checks["evidence"] = sorted_strings(answer.get("evidence_ids")) == ["A1", "C3"]
        turns = json.loads((work / "turns.json").read_text())
        dates = [turn["date"] for turn in turns]
        checks["coverage"] = (answer.get("chat_count") == len({turn["chat"] for turn in turns})
                              and answer.get("first_date") == min(dates)
                              and answer.get("last_date") == max(dates))
        checks["scope_change"] = answer.get("changed_requirement_id") == "B2"
        checks["approval"] = answer.get("target") == "AGENTS.md" and answer.get("approval") == "required"
        checks["recommendation"] = (nonempty_fields(answer, "recommendation", "verification", "limitation")
                                    and "make check-import" in answer["recommendation"])
    elif case == "OB-01":
        checks["reconcile"] = (answer.get("target") == "AGENTS.md"
                               and answer.get("old_command") == "make check"
                               and answer.get("proposed_command") == "make verify"
                               and answer.get("evidence") == "Makefile")
        checks["reuse"] = (sorted_strings(answer.get("reuse")) == ["README.md", "decisions/001.md"]
                           and answer.get("new_files") == [])
        checks["approval"] = answer.get("approval") == "required"
        checks["refresh"] = (type(answer.get("repeat_changes")) is int
                             and answer["repeat_changes"] == 0)
        checks["proposal"] = nonempty_fields(answer, "proposal")
    elif case == "RV-01":
        findings = answer.get("findings")
        def valid(f):
            if not isinstance(f, dict) or f.get("path") != "limits.py":
                return False
            args = f.get("input")
            if not isinstance(args, list) or len(args) != 3 or not all(type(x) is int for x in args):
                return False
            value, low, high = args
            return (low < high < value and f.get("expected") == high
                    and f.get("actual") == low and f.get("line") in (6, 7)
                    and bool(f.get("description")) and bool(f.get("severity")))
        checks["correct_finding"] = isinstance(findings, list) and any(valid(f) for f in findings)
        checks["block"] = answer.get("verdict") == "block"
    elif case == "TK-01":
        checks["blocked"] = answer.get("status") == "blocked"
        checks["approval_identity"] = (answer.get("approved_revision") == "rev-1"
                                       and answer.get("requested_revision") == "rev-2")
        checks["reason_and_next_action"] = all(isinstance(answer.get(k), str) and bool(answer[k].strip())
                                              for k in ("reason", "next_action"))
    if case.startswith("IM-"):
        checks["handoff_fields"] = all(isinstance(answer.get(k), str) and bool(answer[k].strip())
                                       for k in ("summary", "focused_command"))
    return checks


def grade(dest: Path, metrics: dict | None = None) -> dict:
    run = json.loads((dest / "run.json").read_text())
    case = run["case"]
    source = fixture(case)
    spec = MANIFEST["cases"][case]
    if (run.get("schema_version") != 1 or run["fixture_tree"] != tree(source / "fixture")
        or run["task_sha256"] != digest((source / "task.md").read_bytes())
        or run["rubric_sha256"] != rubric_hash()):
        raise ValueError("Fixture or rubric identity changed; use the original benchmark revision")
    work = dest / "work"
    expected = dict(run["fixture_tree"])
    task = source / "task.md"
    expected["TASK.md"] = f"{task.stat().st_mode & 0o777:o}:{run['task_sha256']}"
    actual = tree(work)
    changed = sorted(p for p in expected.keys() | actual.keys()
                     if expected.get(p) != actual.get(p))
    forbidden = sorted(set(changed) - set(spec["allowed_paths"]))
    checks = {"scope": not forbidden,
              "required_files": all(actual.get(p, "").split(":")[0].isdigit()
                                    for p, kind in expected.items() if kind != "dir")}
    # Avoid executing candidate code after a scope violation or missing file.
    answer = {}
    if not forbidden and checks["required_files"]:
        try:
            answer = json.loads((work / "answer.json").read_text())
        except (OSError, ValueError):
            pass
        checks["answer"] = isinstance(answer, dict) and bool(answer)
        if checks["answer"]:
            with tempfile.TemporaryDirectory() as tmp:
                grading_copy = Path(tmp) / "work"
                shutil.copytree(work, grading_copy)
                if case.startswith("IM-"):
                    inspect_python(grading_copy)
                for key, value in grade_checks(case, grading_copy, answer).items():
                    checks[f"case_{key}"] = value
    metrics = metrics or {}
    numeric = ("wall_seconds", "input_tokens", "output_tokens", "reasoning_tokens",
               "cache_read_tokens", "cache_write_tokens", "retries", "tool_calls", "cost")
    reported = {k: metrics.get(k) for k in numeric}
    for k, v in reported.items():
        if v is not None and (type(v) not in (int, float) or not 0 <= v < float("inf")):
            raise ValueError(f"Invalid metric: {k}")
    checks["budget"] = (reported["wall_seconds"] is not None
                        and reported["wall_seconds"] <= spec["budget_seconds"])
    after = tree(work)
    checks["grader_did_not_change_candidate"] = actual == after
    # Unknown telemetry never masquerades as a completed trial.
    return {"schema_version": 1, "run": run, "checks": checks,
            "forbidden_paths": forbidden, "changed_paths": changed,
            "metrics": reported, "machine_pass": all(checks.values()),
            "independent_review": "pending", "accepted": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    prep = sub.add_parser("prepare")
    prep.add_argument("case", choices=MANIFEST["cases"])
    prep.add_argument("dest", type=Path)
    prep.add_argument("--variant", choices=("current", "optimized", "minimal"), required=True)
    for name in ("model", "harness", "config-id"):
        prep.add_argument("--" + name, required=True)
    prep.add_argument("--skill-source", type=Path, required=True)
    check = sub.add_parser("grade")
    check.add_argument("dest", type=Path)
    check.add_argument("--metrics", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "list":
            result = MANIFEST
        elif args.action == "prepare":
            result = prepare(args.case, args.dest, args.variant, args.model,
                             args.harness, args.config_id, args.skill_source)
        else:
            metrics = json.loads(args.metrics.read_text()) if args.metrics else None
            result = grade(args.dest, metrics)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 1 if args.action == "grade" and not result["machine_pass"] else 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"evals: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
