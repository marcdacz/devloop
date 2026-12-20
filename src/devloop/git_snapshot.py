"""Deterministic Git workspace snapshot fingerprinting."""
import hashlib
import os
import subprocess
from pathlib import Path


def _gitlinks(workspace):
    output = subprocess.check_output(
        ["git", "ls-files", "--stage", "-z"], cwd=workspace
    )
    links = set()
    for entry in output.split(b"\0"):
        if not entry:
            continue
        meta, sep, raw = entry.partition(b"\t")
        if sep and meta.split(b" ", 1)[0] == b"160000":
            links.add(raw)
    return links


def snapshot(workspace):
    """Hash HEAD plus tracked and untracked nonignored workspace content.

    Deleted tracked files and dirty changes alter the digest. Symlinks,
    escaping paths, submodules and unsupported entries fail closed.
    """
    workspace = Path(workspace).resolve()
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=workspace,
    ).split(b"\0")
    gitlinks = _gitlinks(workspace)
    h = hashlib.sha256()
    h.update(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=workspace))
    for raw in sorted(set(paths)):
        if not raw:
            continue
        p = workspace / os.fsdecode(raw)
        h.update(len(raw).to_bytes(8, "big") + raw)
        if raw in gitlinks:
            raise ValueError("Unsupported workspace entry")
        if p.is_symlink() or not p.resolve().is_relative_to(workspace):
            raise ValueError("Unsafe workspace path")
        if p.is_file():
            h.update(b"file" + p.stat().st_mode.to_bytes(8, "big"))
            h.update(hashlib.sha256(p.read_bytes()).digest())
        elif not p.exists():
            h.update(b"deleted")
        else:
            raise ValueError("Unsupported workspace entry")
    return h.hexdigest()
