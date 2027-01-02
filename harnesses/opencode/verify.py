"""Run an approved check and record a verification stamp for a git tree."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def git(workspace, *args):
    return subprocess.run(["git", *args], cwd=workspace, check=True,
                          capture_output=True, text=True).stdout.strip()


def git_dir(workspace):
    value = git(workspace, "rev-parse", "--git-dir")
    path = Path(value)
    return path if path.is_absolute() else (workspace / path).resolve()


def status(workspace):
    return subprocess.run(["git", "status", "--porcelain"], cwd=workspace,
                          check=True, capture_output=True, text=True).stdout


def target_tree(workspace, kind):
    """Return the tree hash a stamp must match, refusing misleading states."""
    dirty = status(workspace)
    if kind == "focused":
        lines = [line for line in dirty.splitlines() if line]
        unstaged = [line for line in lines if line.startswith("??") or
                    (len(line) > 1 and line[1] != " ")]
        if unstaged:
            raise ValueError("Stage all changes first; unstaged or untracked files "
                             "would not match the verified commit")
        if not lines:
            raise ValueError("Nothing staged to verify")
        return git(workspace, "write-tree")
    if dirty:
        raise ValueError("Working tree must be clean for the full gate; commit first")
    return git(workspace, "rev-parse", "HEAD^{tree}")


def run(args):
    workspace = args.workspace.resolve(strict=True)
    tree = target_tree(workspace, args.kind)
    command = args.check.strip()
    if not command:
        raise ValueError("Check command is empty")
    stamp_dir = git_dir(workspace) / "devloop-verify" / args.kind
    stamp_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    started = time.time()
    result = subprocess.run(["/bin/sh", "-c", command], cwd=workspace,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    duration = round(time.time() - started, 3)
    sys.stdout.write(result.stdout)
    log = stamp_dir / f"{tree}.log"
    log.write_text(result.stdout)
    try:
        changed = target_tree(workspace, args.kind) != tree
    except ValueError:
        changed = True
    record = {
        "kind": args.kind,
        "tree": tree,
        "command": command,
        "exit_code": result.returncode,
        "duration_seconds": duration,
        "workspace": str(workspace),
    }
    if changed:
        record["exit_code"] = 1
        record["reason"] = "check changed the verified tree"
    stamp = stamp_dir / f"{tree}.json"
    stamp.write_text(json.dumps(record, indent=2) + "\n")
    stamp.chmod(0o600)
    if record["exit_code"] != 0:
        print(f"VERIFICATION FAILED ({args.kind}, tree {tree}); see {log}")
        return 1
    print(f"VERIFICATION PASSED ({args.kind}, tree {tree}); stamp {stamp}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--kind", choices=("focused", "full"), default="focused")
    parser.add_argument("--check", required=True, help="Approved command string")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Verification blocked: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
