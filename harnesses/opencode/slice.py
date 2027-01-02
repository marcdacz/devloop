"""Run a single preapproved native OpenCode worker session. No queue or delegation."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent


def fingerprint(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected an existing regular file: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preflight(workspace, request):
    required = ("revision", "approval", "files", "task", "check", "size")
    if any(not request.get(k) for k in required) or request["revision"] != request["approval"]:
        raise ValueError("Missing preflight or mismatched approval revision")
    if request["size"] not in ("small", "normal"):
        raise ValueError("Choose small or normal")
    if not isinstance(request["check"], list) or not all(isinstance(s, str) for s in request["check"]):
        raise ValueError("Expected an approved argv array")
    if not isinstance(request["files"], list) or not isinstance(request["task"], str):
        raise ValueError("Expected explicit file scope and task")
    files = {}
    for name in request["files"]:
        if not isinstance(name, str) or not name or name in files:
            raise ValueError("Invalid or duplicate file")
        path = workspace / name
        if Path(name).is_absolute() or ".." in Path(name).parts or path.resolve() != path:
            raise ValueError("Unsafe file scope")
        files[name] = fingerprint(path)
    if request["size"] == "small" and len(files) > 2:
        raise ValueError("A small slice lists at most one file or a tightly coupled pair")
    return files


def group_alive(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return False
    return True


def stop(proc):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        proc.poll()
        if not group_alive(proc.pid):
            return True
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            proc.poll()
            if not group_alive(proc.pid):
                return True
            time.sleep(0.1)
    return False


def snapshot(workspace, files):
    """Check file identity and timestamps outside approved paths without reading contents."""
    result = {}
    for path in workspace.rglob("*"):
        name = path.relative_to(workspace).as_posix()
        if name in files or name.startswith(".git/") or path.is_dir() and not path.is_symlink():
            continue
        info = path.lstat()
        result[name] = [info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]
    return result


def file_hashes(workspace, files):
    result = {}
    for name in files:
        path = workspace / name
        result[name] = fingerprint(path) if path.is_file() and not path.is_symlink() else None
    return result


def save_status(folder, record):
    temp = folder / "status.tmp"
    temp.write_text(json.dumps(record, indent=2))
    temp.replace(folder / "status.json")


def observe(proc, log, record, budget, stall, max_failures):
    start = progress = time.monotonic()
    failures = 0
    with log.open() as events:
        while True:
            now = time.monotonic()
            if now - start >= budget:
                return "timeout"
            if now - progress >= stall:
                return "stalled"
            position = events.tell()
            line = events.readline()
            if line and (line.endswith("\n") or proc.poll() is not None):
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                session = event.get("sessionID")
                if session:
                    record["session"] = session
                if event.get("type") == "tool_use":
                    part = event["part"]
                    state = part.get("state", {})
                    if state.get("status") == "completed" and part.get("tool") in ("edit", "write", "apply_patch"):
                        inputs = state.get("input", {})
                        path = inputs.get("path") or inputs.get("filePath")
                        if part["tool"] == "apply_patch" and not path:
                            # Multi-file patches need an explicit, reviewable target list.
                            return "unverified_patch"
                        if not path or (Path(record["workspace"]) / path).resolve() not in {
                                Path(record["workspace"]) / name for name in record["before"]}:
                            return "scope_violation"
                        progress = time.monotonic()
                        record["edits"] += 1
                    if state.get("status") == "error":
                        failures += 1
                if event.get("type") == "error" or failures >= max_failures:
                    return "failed"
                continue
            events.seek(position)
            if proc.poll() is not None:
                return "completed" if proc.returncode == 0 else "failed"
            time.sleep(0.2)


def reconcile(state, pending):
    marker = json.loads(pending.read_text())
    evidence = Path(marker["evidence"])
    if evidence.parent != state or evidence.is_symlink():
        raise ValueError("Invalid pending evidence")
    record = json.loads((evidence / "status.json").read_text())
    if not record.get("shutdown_confirmed") and not record.get("pid") and record.get("launch_started", True):
        raise ValueError("Worker shutdown unconfirmed")
    for key in ("pid", "check_pid"):
        if record.get(key) and group_alive(record[key]):
            raise ValueError("Worker or check group still exists")
    if record.get("check_started") and not record.get("check_pid"):
        raise ValueError("Check shutdown unconfirmed")
    workspace = Path(record["workspace"])
    after = record.get("after_check", record.get("after", record.get("before", {})))
    if set(after) != set(record.get("before", after)):
        raise ValueError("Incomplete evidence for approved files")
    for name, digest in after.items():
        path = workspace / name
        if path.is_symlink() or (digest is None and path.exists()) or (
                digest is not None and (not path.is_file() or fingerprint(path) != digest)):
            raise ValueError("Files changed after interruption. Review the current diff.")
    if "outside" in record and snapshot(workspace, after) != record.get("outside_check", record.get("outside_after", record["outside"])):
        raise ValueError("Unexpected workspace changes. Review the current diff.")
    record["shutdown_confirmed"] = True
    save_status(evidence, record)
    pending.rename(evidence / "reconciled.json")
    print("Reconciled stopped worker. Submit a revised preflight for further work.")
    return 0


def run(args):
    workspace = args.workspace.resolve(strict=True) if args.workspace else None
    state = args.state.resolve()
    if args.state.absolute() != state:
        raise ValueError("Refuse linked state paths")
    if workspace and state.is_relative_to(workspace):
        raise ValueError("Keep private evidence outside the project")
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    if state.stat().st_mode & 0o077:
        raise ValueError("Worker state directory must be private")
    with (state / "worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pending = state / "pending.json"
        if args.reconcile:
            return reconcile(state, pending)
        if pending.exists():
            raise ValueError("Unreconciled worker. Verify shutdown and inspect evidence first.")
        request = json.loads(args.request.read_text())
        before = preflight(workspace, request)
        outside = snapshot(workspace, before)
        request_hash = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        for previous in state.glob("*/status.json"):
            prior = json.loads(previous.read_text())
            if prior.get("request_hash") == request_hash:
                raise ValueError("Repeated preflight. Review the previous outcome and use a revised request.")
        settings = json.loads((ROOT / "orchestration.example.json").read_text())
        budget = settings[request["size"] + "_seconds"]
        if args.timeout:
            budget = min(args.timeout, budget)
        run_dir = state / str(time.time_ns())
        run_dir.mkdir(mode=0o700)
        log = run_dir / "worker.jsonl"
        record = {"request_hash": request_hash, "workspace": str(workspace), "revision": request["revision"], "before": before,
                  "model": args.model, "budget": budget, "edits": 0, "status": "starting", "launch_started": False}
        record["outside"] = outside
        save_status(run_dir, record)
        pending_temp = state / "pending.tmp"
        pending_temp.write_text(json.dumps({"evidence": str(run_dir), "revision": request["revision"]}))
        pending_temp.replace(pending)
        prompt = ("One approved slice. Read the stated files first. Stop on any scope or approval "
                  "mismatch. Do not delegate or request expanded permissions. Do not run tests or "
                  "builds; the caller runs the approved check after the slice. Keep the final "
                  "report terse: changed files, outcome and blockers only; no mapping tables or "
                  "long explanations. Preflight: " + json.dumps(request))
        command = [args.cli, "run", "--standalone", "--archived", "--agent", "devloop-worker",
                   "--model", args.model, "--format", "json", prompt]
        started = time.monotonic()
        proc = None
        try:
            with log.open("x") as out:
                record["launch_started"] = True
                save_status(run_dir, record)
                blocked = {signal.SIGTERM, signal.SIGHUP, signal.SIGINT}
                previous = signal.pthread_sigmask(signal.SIG_BLOCK, blocked)
                try:
                    proc = subprocess.Popen(command, cwd=workspace, stdout=out, stderr=subprocess.STDOUT,
                                            stdin=subprocess.DEVNULL, start_new_session=True,
                                            preexec_fn=lambda: signal.pthread_sigmask(signal.SIG_SETMASK, previous))
                    record["pid"] = proc.pid
                    save_status(run_dir, record)
                finally:
                    signal.pthread_sigmask(signal.SIG_SETMASK, previous)
                record["status"] = observe(proc, log, record, budget, settings["stall_seconds"],
                                           settings["max_failures"])
        except KeyboardInterrupt:
            record["status"] = "interrupted"
        finally:
            for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                signal.signal(sig, signal.SIG_IGN)
            record["shutdown_confirmed"] = proc is None or stop(proc)
            record["wall_seconds"] = round(time.monotonic() - started, 3)
            record["after"] = file_hashes(workspace, before)
            record["outside_after"] = snapshot(workspace, before)
            if record["outside_after"] != outside:
                record["status"] = "scope_violation"
            save_status(run_dir, record)
            print(f"Evidence: {run_dir}", flush=True)
        if not record["shutdown_confirmed"] or record["status"] != "completed" or not record["edits"]:
            return 1
        if before == record["after"] or None in record["after"].values():
            return 1
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(sig, interrupt)
        check_proc = None
        try:
            with (run_dir / "check.log").open("x") as out:
                blocked = {signal.SIGTERM, signal.SIGHUP, signal.SIGINT}
                previous = signal.pthread_sigmask(signal.SIG_BLOCK, blocked)
                try:
                    # A crash after this marker and before PID persistence must
                    # remain blocked until the process can be identified.
                    record["check_started"] = True
                    save_status(run_dir, record)
                    check_proc = subprocess.Popen(request["check"], cwd=workspace, stdout=out,
                                                  stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                                  start_new_session=True,
                                                  preexec_fn=lambda: signal.pthread_sigmask(signal.SIG_SETMASK, previous))
                    record["check_pid"] = check_proc.pid
                    save_status(run_dir, record)
                finally:
                    signal.pthread_sigmask(signal.SIG_SETMASK, previous)
                record["check_exit"] = check_proc.wait(timeout=120)
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            record["status"] = "check_interrupted"
        finally:
            for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                signal.signal(sig, signal.SIG_IGN)
            if check_proc is None:
                record["check_started"] = False
                record["check_shutdown_confirmed"] = True
                record["status"] = "check_interrupted"
            else:
                record["check_shutdown_confirmed"] = stop(check_proc)
            if not record["check_shutdown_confirmed"]:
                record["status"] = "check_shutdown_unconfirmed"
            after_check = file_hashes(workspace, before)
            outside_check = snapshot(workspace, before)
            if after_check != record["after"] or outside_check != outside:
                record["status"] = "check_scope_violation"
                record["after_check"] = after_check
                record["outside_check"] = outside_check
            save_status(run_dir, record)
        if record["status"] != "completed" or record.get("check_exit") != 0:
            return 1
        pending.unlink()
        return 0


def interrupt(signum, frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--reconcile", action="store_true", help="Acknowledge a reviewed, stopped worker")
    parser.add_argument("--cli", default="opencode")
    parser.add_argument("--timeout", type=int, help="Shorten the approved budget")
    args = parser.parse_args()
    if not args.reconcile and not all((args.workspace, args.request, args.model)):
        parser.error("A run needs --workspace, --request and --model")
    if args.timeout is not None and args.timeout <= 0:
        parser.error("Timeout must be positive")
    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, interrupt)
    try:
        return run(args)
    except KeyboardInterrupt:
        parser.exit(1, "Interrupted. Inspect worker evidence before continuing.\n")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Worker blocked: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
