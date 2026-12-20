"""Fail-closed JSON CLI for local demo rendering.

stdout carries exactly one JSON object; diagnostics never reach stdout and
tracebacks are never printed. Exit codes: 0 success, 1 runtime/tool failure,
2 blocked input or evidence.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .demo_audio import AudioError
from .demo_cache import CacheError
from .demo_config import ConfigError, resolve
from .demo_render import RenderError, render
from .demo_theme import DemoThemeError

MAX_MANIFEST_BYTES = 1024 * 1024


class _Blocked(Exception):
    """Input or evidence blocked the render; carries a stable snake_case code."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class _Parser(argparse.ArgumentParser):
    """Emit blocked JSON on bad arguments instead of argparse's stderr exit."""

    def error(self, message):
        raise _Blocked("invalid_arguments", message)


def _build_parser():
    parser = _Parser(prog="demo.py", description="Render reviewed demo scenes locally.")
    subcommands = parser.add_subparsers(dest="command", required=True)
    render_parser = subcommands.add_parser("render", help="Render a reviewed manifest to a new MP4.")
    render_parser.add_argument("--manifest", required=True, help="Path to the scene manifest JSON file")
    render_parser.add_argument("--output", required=True, help="New MP4 artifact path")
    render_parser.add_argument("--project-config", help="Optional project demo configuration TOML")
    render_parser.add_argument("--task-config", help="Optional task demo configuration TOML")
    return parser


def _emit(payload):
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def _blocked(exc):
    _emit({"status": "blocked", "error": {"code": exc.code, "message": exc.message}})
    return 2


def _error(message):
    _emit({"status": "error", "error": {"code": "render_failed", "message": message}})
    return 1


def _safe_message(message):
    message = " ".join(str(message).split())
    return message[:200] if message else "Demo render failed"


def _load_manifest(raw):
    """Return (manifest dict, artifact_root) after strict local checks."""
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    current = path
    while True:
        if current.is_symlink():
            raise _Blocked("invalid_manifest", "Manifest path must not contain symlinks")
        parent = current.parent
        if parent == current:
            break
        current = parent
    path = path.resolve()
    try:
        if not path.is_file():
            raise _Blocked("invalid_manifest", "Manifest must be a readable regular file")
        if path.stat().st_size > MAX_MANIFEST_BYTES:
            raise _Blocked("invalid_manifest", "Manifest exceeds the 1 MiB size limit")
        text = path.read_text(encoding="utf-8")
    except _Blocked:
        raise
    except (OSError, UnicodeDecodeError):
        raise _Blocked("invalid_manifest", "Manifest must be a readable UTF-8 file") from None
    try:
        manifest = json.loads(text)
    except json.JSONDecodeError:
        raise _Blocked("invalid_manifest", "Manifest must be valid JSON") from None
    if not isinstance(manifest, dict):
        raise _Blocked("invalid_manifest", "Manifest must be a JSON object")
    return manifest, path.parent


def _render_command(args):
    manifest, artifact_root = _load_manifest(args.manifest)
    workspace = Path.cwd().resolve()
    try:
        config = resolve(args.project_config, args.task_config, artifact_root=artifact_root)
    except ConfigError:
        raise _Blocked("invalid_config", "Demo configuration is invalid or unreadable") from None
    try:
        result = render(manifest, workspace=workspace, artifact_root=artifact_root,
                        output=args.output, config=config)
    except CacheError as exc:
        code = "stale_evidence" if "stale" in str(exc).lower() else "blocked_evidence"
        raise _Blocked(code, "Cached evidence is missing, stale, or unsafe") from None
    except AudioError:
        raise _Blocked("invalid_audio", "Demo audio input is invalid or unsupported") from None
    except DemoThemeError:
        raise _Blocked("blocked_evidence", "Demo theme validation failed") from None
    return result


def main(argv=None):
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
        result = _render_command(args)
    except _Blocked as exc:
        return _blocked(exc)
    except RenderError as exc:
        return _error(_safe_message(exc))
    except Exception:
        return _error("Unexpected demo render failure")
    _emit(result)
    return 0
