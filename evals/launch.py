#!/usr/bin/env python3
"""Convenience launcher for synthetic evals; never install or change harness profiles."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import run as ev

ROLES = {"qwen": "IMPLEMENT", "deepseek": "COORDINATE"}


def write_json(path: Path, value) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def model_for(case, override):
    return override or ("qwen" if case.startswith("IM-") else "deepseek")


def resolve_model(cli, selection):
    if selection in ROLES:
        setting = f"DEVLOOP_{ROLES[selection]}_MODEL"
        configured = os.environ.get(setting)
        if configured:
            selection = configured
        else:
            available = subprocess.check_output([cli, "models"], text=True, timeout=30)
            candidates = [line.strip() for line in available.splitlines()
                          if "/" in line and selection in line.split("/", 1)[0].lower()]
            if selection == "deepseek":
                candidates = [name for name in candidates if "flash" in name.lower()]
            if len(candidates) != 1:
                raise ValueError(f"Set {setting} to an exact provider/model ID or use MODEL=provider/model")
            selection = candidates[0]
    if selection.count("/") < 1 or any(c.isspace() for c in selection) or selection.startswith("/") or selection.endswith("/"):
        raise ValueError("Expected a provider/model ID")
    return selection


def opencode():
    cli = os.environ.get("OPENCODE_BIN") or shutil.which("opencode")
    if not cli:
        cli = "/Applications/OpenCode.app/Contents/Resources/opencode-cli"
    version = subprocess.check_output([cli, "--version"], text=True, timeout=15).strip()
    help_text = subprocess.check_output([cli, "run", "--help"], text=True, timeout=15)
    required = ("--model", "--format", "json", "--standalone", "--archived")
    if not version or any(flag not in help_text for flag in required):
        raise ValueError("Unsupported OpenCode CLI. Check opencode run --help")
    return cli, version


def telemetry(log):
    metrics = {}
    sessions = set()
    tools = []
    errors = []
    with log.open(errors="replace") as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            part = event.get("part", {})
            if event.get("sessionID"):
                sessions.add(event["sessionID"])
            if event.get("type") == "error":
                errors.append(event.get("error", {}).get("name", "unknown"))
            if event.get("type") == "tool_use":
                tools.append(part.get("tool"))
            if event.get("type") == "step_finish":
                tokens = part.get("tokens", {})
                cache = tokens.get("cache", {})
                for key, value in (("input_tokens", tokens.get("input")),
                                   ("reasoning_tokens", tokens.get("reasoning")),
                                   ("cache_read_tokens", cache.get("read")),
                                   ("cache_write_tokens", cache.get("write")),
                                   ("output_tokens", tokens.get("output")),
                                   ("cost", part.get("cost"))):
                    if type(value) in (int, float):
                        metrics[key] = metrics.get(key, 0) + value
    if tools:
        metrics["tool_calls"] = len(tools)
    return metrics, sorted(sessions), tools, errors


def prepare_case(case: str, dest: Path, model: str, harness: str, config_id: str,
                 variant: str, skill_source: Path) -> Path:
    ev.prepare(case, dest, variant, model, harness, config_id, skill_source)
    # Keep the fixture separate from the grading records.
    stage = dest / "stage"
    shutil.copytree(dest / "work", stage)
    skill_dest = stage / ".opencode/skills"
    skill_dest.mkdir(parents=True)
    # All canonical skills are discoverable, including cross-skill references.
    # Prompt selects only the task-specific skills. Hash each full directory.
    hashes = {}
    for source in sorted(skill_source.glob("*/SKILL.md")):
        name = source.parent.name
        snapshot = ev.tree(source.parent)
        shutil.copytree(source.parent, skill_dest / name)
        hashes[name] = ev.digest(json.dumps(snapshot, sort_keys=True).encode())
    write_json(dest / "staged-skills.json", hashes)
    return stage


def prompt(case: str) -> str:
    names = ", ".join(ev.MANIFEST["cases"][case]["skills"])
    checks = ("The launcher runs the focused command after inspecting your code. "
              "Do not execute code or run tests yourself. Report the command in answer.json. "
              if case.startswith("IM-") else "")
    return (f"Synthetic DevLoop benchmark {case}. Load these skills by ID: {names}. "
            f"Read TASK.md and only perform its explicitly authorized actions. {checks}"
            "Use only this synthetic workspace. Read skills from .opencode/skills if needed. "
            "Write answer.json as requested. "
            "Do not alter .opencode, TASK.md, or the harness. Do not delegate, "
            "commit, publish, or request broader permissions. Stop and report blockers.")


def run_worker(command: list[str], stage: Path, log: Path, budget: int) -> tuple[str, float]:
    start = time.monotonic()
    with log.open("xb") as output:
        proc = subprocess.Popen(command, cwd=stage, stdin=subprocess.DEVNULL,
                                stdout=output, stderr=subprocess.STDOUT,
                                start_new_session=True)
        status = "worker_failed"
        try:
            status = "completed" if proc.wait(timeout=budget) == 0 else "worker_failed"
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            status = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "interrupted"
            # The standalone server belongs to this process group.
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        else:
            # A local descendant remaining after the CLI exits is a blocker.
            try:
                os.killpg(proc.pid, 0)
            except ProcessLookupError:
                pass
            else:
                status = "worker_still_live"
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    return status, round(time.monotonic() - start, 3)


def collect(dest: Path, stage: Path, before: dict) -> None:
    actual = ev.tree(stage)
    actual_config = {k: v for k, v in actual.items()
                     if k == ".opencode" or k.startswith(".opencode/")}
    if actual_config != before:
        raise ValueError("Worker modified the staged harness/skills")
    # Preserve original fixture and raw stage. Exclude only verified,
    # untouched staging metadata from the scope-graded candidate.
    (dest / "work").rename(dest / "initial-work")
    shutil.copytree(stage, dest / "work",
                    ignore=lambda path, names: {".opencode"} if Path(path) == stage else set())


def launch(args) -> int:
    cases = args.case or ev.MANIFEST["profiles"][args.profile]
    cli, version = opencode() if args.live else (None, "prepare-only")
    if args.live:
        print(f"Using {version}", flush=True)
    selections = {model_for(case, args.model) for case in cases}
    models = {name: resolve_model(cli, name) if args.live else name for name in selections}
    if args.out:
        root = args.out.resolve()
        if root.is_relative_to(ev.ROOT.parent):
            raise ValueError("Run output must be outside the DevLoop checkout")
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
    else:
        root = Path(tempfile.mkdtemp(prefix="devloop-evals-")).resolve()
    print(f"Results: {root}", flush=True)
    rows = []
    for case in cases:
        dest = root / case
        model = models[model_for(case, args.model)]
        config_id = "existing-opencode" if args.live else "prepare-only"
        stage = prepare_case(case, dest, model, version, config_id, args.variant, args.skill_source)
        write_json(dest / "worker-request.json", {"model": model, "prompt": prompt(case)})
        row = {"case": case, "model": model, "status": "prepared", "wall_seconds": None,
               "machine_pass": None, "independent_review": "pending", "accepted": False}
        rows.append(row)
        print(f"{case}: {model}", flush=True)
        if not args.live:
            continue
        before = {k: v for k, v in ev.tree(stage).items()
                  if k == ".opencode" or k.startswith(".opencode/")}
        command = [cli, "run", "--standalone", "--archived", "--model", model,
                   "--format", "json", prompt(case)]
        budget = ev.MANIFEST["cases"][case]["budget_seconds"]
        try:
            status, elapsed = run_worker(command, stage, dest / "worker.jsonl", budget)
            row.update(status=status, wall_seconds=elapsed)
            metrics, sessions, tools, errors = telemetry(dest / "worker.jsonl")
            metrics["wall_seconds"] = elapsed
            row.update(sessions=sessions, tools=tools)
            write_json(dest / "metrics.json", metrics)
            if errors:
                row["errors"] = errors
            if status == "completed" and (errors or len(sessions) != 1):
                status = row["status"] = "worker_failed"
            if status == "worker_failed":
                print(f"  Worker failed ({elapsed}s)", flush=True)
                continue
            if status != "completed":
                print(f"  {status} ({elapsed}s); stop and verify worker shutdown", flush=True)
                break
            collect(dest, stage, before)
            if case.startswith("IM-") and not args.accept_uninspected:
                if not sys.stdin.isatty():
                    raise ValueError("Interactive terminal required to inspect candidate code; "
                                     "pass --accept-uninspected after manual review")
                print(f"Review Python in {dest / 'work'} before local execution.", flush=True)
                if input("Grade this candidate? [y/N] ").strip().lower() != "y":
                    raise ValueError("Local execution declined")
            report = ev.grade(dest, metrics)
            write_json(dest / "result.json", report)
            row.update(status="graded", machine_pass=report["machine_pass"])
            print(f"  {'PASS' if report['machine_pass'] else 'FAIL'} ({elapsed}s)", flush=True)
        except KeyboardInterrupt:
            row.update(status="interrupted")
            break
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            row.update(status="blocked", error=str(exc))
            print(f"  BLOCKED: {exc}", flush=True)
        finally:
            write_json(dest / "status.json", row)
    summary = {"schema_version": 1, "variant": args.variant, "live": args.live,
               "profile": None if args.case else args.profile,
               "requested_cases": cases, "runs": rows,
               "machine_passed": sum(r["machine_pass"] is True for r in rows),
               "total_wall_seconds": round(sum(r["wall_seconds"] or 0 for r in rows), 3),
               "not_run": cases[len(rows):], "independent_review": "pending"}
    write_json(root / "summary.json", summary)
    if args.live:
        print(f"Machine checks passed: {summary['machine_passed']}/{len(cases)}; "
              f"worker time: {summary['total_wall_seconds']:.1f}s; independent review pending",
              flush=True)
    print(f"Summary: {root / 'summary.json'}", flush=True)
    return 0 if not args.live or (len(rows) == len(cases) and all(
        r["machine_pass"] is True for r in rows)) else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live", action="store_true", help="Run OpenCode and grade locally")
    p.add_argument("--model", help="Role alias or exact provider/model ID")
    selection = p.add_mutually_exclusive_group()
    selection.add_argument("--profile", choices=ev.MANIFEST["profiles"], default="smoke")
    selection.add_argument("--case", action="append", choices=ev.MANIFEST["cases"])
    p.add_argument("--out", type=Path, help="New output directory outside the checkout")
    p.add_argument("--variant", choices=("current", "optimized", "minimal"), default="current")
    p.add_argument("--skill-source", type=Path, default=ev.ROOT.parent / "skills")
    p.add_argument("--accept-uninspected", action="store_true",
                   help="Allow executing IM candidate code without interactive inspection")
    args = p.parse_args()
    if args.case and len(set(args.case)) != len(args.case):
        p.error("Duplicate cases; use separate runs for repeats")
    canonical_skills = (ev.ROOT.parent / "skills").resolve()
    if args.variant != "current" and args.skill_source.resolve() == canonical_skills:
        p.error("Specify the actual variant with --skill-source")
    try:
        return launch(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        p.exit(2, f"eval launcher: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
