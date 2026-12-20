"""Pixierge-inspired theme and HyperFrames composition helper for demo evidence.

This module is a stdlib-only Python 3.11+ helper for the approved local demo
render contract.  It validates named theme tokens, escapes all display text,
confines every input/output path, reads already-sanitised Capture records and
writes a deterministic HyperFrames composition project.  It does not capture
screens, render video, cache scenes, configure audio or publish anything.
"""
from __future__ import annotations

from collections.abc import Mapping
from http import HTTPStatus
import hashlib
import html
import json
import math
from pathlib import Path, PurePosixPath
import re
import shutil
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .demo_privacy import MASK, DemoPolicy

DEFAULT_THEME = {
    "canvas": "#03050C",
    "surface": "#161528",
    "raised": "#1F1D33",
    "violet": "#8F3FF2",
    "cyan": "#19C8DE",
    "rose": "#F65693",
    "foreground": "#F6F4FB",
    "muted": "#B8B3C7",
    "font": "Inter",
}
LIGHT_THEME = {
    "canvas": "#F6F7FB", "surface": "#FFFFFF", "raised": "#E8E8F3",
    "violet": "#6020B5", "cyan": "#006479", "rose": "#A41254",
    "foreground": "#171427", "muted": "#4D4960", "font": "Inter",
}
THEME_PRESETS = {"dark": DEFAULT_THEME, "light": LIGHT_THEME}
COLOR_TOKENS = frozenset(DEFAULT_THEME) - {"font"}
THEME_KEYS = frozenset(DEFAULT_THEME)
SUPPORTED_SCENE_TYPES = frozenset({"terminal", "api", "browser", "diff"})
TERMINAL_DURATION = 2.6
AGENDA_DURATION = 2.8
CLOSING_DURATION = 3.4
MIN_SCENE_DURATION = 2.8
MAX_SCENE_DURATION = 120.0
MAX_MANIFEST_SCENES = 12
MAX_CAPTURE_BYTES = 4 * 1024 * 1024
MAX_ASSET_BYTES = 8 * 1024 * 1024
MAX_TERMINAL_LINES = 7
MAX_TERMINAL_CHARS = 88
MAX_DIFF_LINES = 11
MAX_DIFF_CHARS = 88

_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_FONT = re.compile(r"[A-Za-z][A-Za-z0-9 -]{0,63}")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class DemoThemeError(ValueError):
    """Invalid theme, manifest, path or capture input for the theme helper."""


def validate_theme(overrides: Mapping[str, str] | None = None, *, preset: str = "dark") -> dict[str, str]:
    """Return the default theme with validated named token overrides."""
    if not isinstance(preset, str) or preset not in THEME_PRESETS:
        raise DemoThemeError("Unknown theme preset")
    theme = dict(THEME_PRESETS[preset])
    if overrides is None:
        return theme
    if not isinstance(overrides, Mapping):
        raise DemoThemeError("Theme overrides must be a mapping")
    for key, value in overrides.items():
        if key not in THEME_KEYS:
            raise DemoThemeError(f"Unknown theme token: {key}")
        if not isinstance(value, str):
            raise DemoThemeError(f"Theme token must be a string: {key}")
        if key == "font":
            if not _FONT.fullmatch(value):
                raise DemoThemeError("Invalid font token")
        elif not _HEX.fullmatch(value):
            raise DemoThemeError(f"Invalid colour token: {key}")
        theme[key] = value
    return theme


def escape_text(value: object) -> str:
    """Escape display text for safe HTML text or quoted attribute use."""
    return html.escape(str(value), quote=True)


def _font_faces(theme: Mapping[str, str]) -> str:
    family = theme["font"]
    if family == "Inter":
        return (
            '@font-face { font-family: "Inter"; font-weight: 400; font-style: normal; '
            'font-display: swap; src: url("assets/fonts/Inter-400.woff2") format("woff2"); }\n'
            '@font-face { font-family: "Inter"; font-weight: 700; font-style: normal; '
            'font-display: swap; src: url("assets/fonts/Inter-700.woff2") format("woff2"); }'
        )
    # A validated family name without CSS metacharacters; local() keeps the
    # override available where that family is installed, matching HyperFrames
    # guidance for non-bundled fonts.
    return (
        f'@font-face {{ font-family: "{family}"; font-weight: 400; font-style: normal; '
        f'src: local("{family}"); }}\n'
        f'@font-face {{ font-family: "{family}"; font-weight: 700; font-style: normal; '
        f'src: local("{family}"); }}'
    )


def _theme_variables(theme: Mapping[str, str]) -> str:
    lines = [f"  --demo-{key}: {theme[key]};" for key in sorted(COLOR_TOKENS)]
    lines.append(f'  --demo-font: "{theme["font"]}", sans-serif;')
    return "\n".join(lines)


def theme_css(theme: Mapping[str, str] | None = None) -> str:
    """Return validated theme variables and local font-face CSS."""
    resolved = validate_theme(theme)
    return (
        f":root {{\n{_theme_variables(resolved)}\n}}\n"
        f"{_font_faces(resolved)}\n"
    )


def scene_beats(duration: float) -> dict[str, dict[str, float] | float]:
    """Return deterministic input/action/result/caption windows inside a scene."""
    if isinstance(duration, bool) or not isinstance(duration, (int, float)):
        raise DemoThemeError("Scene duration must be a number")
    if not math.isfinite(duration):
        raise DemoThemeError("Scene duration must be finite")
    value = float(duration)
    if not MIN_SCENE_DURATION <= value <= MAX_SCENE_DURATION:
        raise DemoThemeError(
            f"Scene duration must be between {MIN_SCENE_DURATION:g} and {MAX_SCENE_DURATION:g} seconds"
        )
    input_end = round(min(max(1.5, value * 0.30), value - 1.2), 3)
    action_end = round(min(max(input_end + 1.2, value * 0.50), value - 0.3), 3)
    result_end = round(value - 0.2, 3)
    return {
        "duration": value,
        "input": {"start": 0.3, "end": input_end},
        "action": {"start": input_end, "end": action_end},
        "result": {"start": action_end, "end": result_end},
        "caption": {"start": 0.2, "end": round(value - 0.1, 3)},
    }


def _require_text(value: object, name: str, *, max_length: int,
                  multiline: bool = False, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise DemoThemeError(f"{name} must be a string")
    if not allow_empty and not value.strip():
        raise DemoThemeError(f"{name} must not be empty")
    if len(value) > max_length:
        raise DemoThemeError(f"{name} is too long")
    if _CONTROL.search(value) or (not multiline and ("\n" in value or "\r" in value or "\t" in value)):
        raise DemoThemeError(f"{name} contains unsupported control characters")
    return value


def _confined(root: Path, relative: object, *, must_exist: bool = False) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise DemoThemeError("Unsafe relative asset path")
    if _CONTROL.search(relative):
        raise DemoThemeError("Unsafe relative asset path")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or any(part in ("", ".", "..") for part in pure.parts):
        raise DemoThemeError("Unsafe relative asset path")
    current = root
    for part in pure.parts:
        current = current / part
        if current.is_symlink():
            raise DemoThemeError("Symlink path rejected")
    resolved = current.resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        raise DemoThemeError("Path escapes artifact directory") from None
    if must_exist and not current.is_file():
        raise DemoThemeError("Required evidence file missing")
    return current


def _output_dir(artifact_root: Path, output_dir: Path | str) -> Path:
    root = Path(artifact_root)
    candidate = Path(output_dir)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve(strict=False)
    try:
        relative = resolved.relative_to(root)
    except ValueError:
        raise DemoThemeError("Output directory must stay inside the artifact directory") from None
    if not relative.parts:
        raise DemoThemeError("Output directory must be a child of the artifact directory")
    current = root
    for part in relative.parts:
        current = current / part
        if current.exists() and current.is_symlink():
            raise DemoThemeError("Symlink output path rejected")
    if resolved.exists() and not resolved.is_dir():
        raise DemoThemeError("Output path is not a directory")
    try:
        resolved.relative_to(root.resolve())
    except ValueError:
        raise DemoThemeError("Output directory escapes artifact directory") from None
    return resolved


def _canonical_assets() -> Path:
    here = Path(__file__).resolve()
    candidates = [here.parent / "skill_assets" / "devloop-demo" / "assets"]
    if len(here.parents) >= 3:
        candidates.append(here.parents[2] / "skills" / "devloop-demo" / "assets")
    for candidate in candidates:
        fonts = candidate / "fonts"
        if all((fonts / name).is_file() for name in ("Inter-400.woff2", "Inter-700.woff2", "OFL-inter.txt")):
            return candidate
    raise DemoThemeError("Canonical devloop-demo font assets not found")


def _write_bytes(path: Path, data: bytes, root: Path, *,
                 protected_inodes: frozenset[tuple[int, int]] = frozenset()) -> None:
    try:
        relative = path.relative_to(root)
    except ValueError:
        raise DemoThemeError("Output path escapes composition directory") from None
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        if current.is_symlink():
            raise DemoThemeError("Refusing symlink in output directory")
    if path.is_symlink():
        raise DemoThemeError("Refusing to write through a symlink")
    if protected_inodes and path.exists() and not path.is_dir():
        info = path.stat()
        if (info.st_dev, info.st_ino) in protected_inodes:
            raise DemoThemeError("Output target aliases loaded evidence")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(data)


def _write_text(path: Path, text: str, root: Path, *,
                protected_inodes: frozenset[tuple[int, int]] = frozenset()) -> None:
    _write_bytes(path, text.encode("utf-8"), root, protected_inodes=protected_inodes)


def _load_policy(artifact_root: Path) -> DemoPolicy:
    """Load the nearest project .demoignore, failing closed on invalid policy."""
    for base in (artifact_root, *artifact_root.parents):
        marker = base / ".demoignore"
        if marker.exists() or marker.is_symlink():
            try:
                return DemoPolicy.load(base)
            except (OSError, UnicodeError, ValueError):
                raise DemoThemeError("Invalid demo privacy policy") from None
    try:
        return DemoPolicy.load(artifact_root)
    except (OSError, UnicodeError, ValueError):
        raise DemoThemeError("Invalid demo privacy policy") from None


def _policy_text(policy: DemoPolicy, text: str, name: str) -> str:
    try:
        return policy.terminal(text)
    except ValueError:
        raise DemoThemeError(f"{name} is not safe for display") from None


def _policy_exact(policy: DemoPolicy, text: str, name: str) -> str:
    try:
        if policy.terminal(text) != text:
            raise DemoThemeError(f"{name} is not safe for display")
    except ValueError:
        raise DemoThemeError(f"{name} is not safe for display") from None
    return text


def _safe_url(policy: DemoPolicy, url: object) -> str:
    if not isinstance(url, str):
        raise DemoThemeError("Scene URL must be a string")
    # Reuse the existing privacy policy's local-only URL sanitizer/mask.
    try:
        safe = DemoPolicy(Path("."), {}).url(url)
    except ValueError:
        raise DemoThemeError("Unsafe scene URL") from None
    path = urlsplit(safe).path
    try:
        if policy.terminal(path) != path:
            raise DemoThemeError("Unsafe scene URL")
    except ValueError:
        raise DemoThemeError("Unsafe scene URL") from None
    return safe


def _humanize(identifier: str) -> str:
    return " ".join(word.capitalize() for word in identifier.replace("_", "-").split("-") if word)


def _validate_manifest(manifest: object, policy: DemoPolicy) -> dict:
    if not isinstance(manifest, Mapping):
        raise DemoThemeError("Manifest must be a mapping")
    allowed_top = {"version", "task_id", "title", "base_ref", "revision", "scenes", "synthetic", "closing", "repo_name"}
    unknown = set(manifest) - allowed_top
    if unknown:
        raise DemoThemeError("Unknown manifest field: " + ", ".join(sorted(map(str, unknown))))
    version = manifest.get("version")
    if isinstance(version, bool) or version != 1:
        raise DemoThemeError("Unsupported manifest version")
    task_id = manifest.get("task_id")
    if not isinstance(task_id, str) or not _IDENTIFIER.fullmatch(task_id):
        raise DemoThemeError("Invalid task_id")
    _policy_exact(policy, task_id, "task_id")
    title = _policy_text(policy, _require_text(manifest.get("title"), "title", max_length=160), "title")
    repo_name = manifest.get("repo_name")
    if repo_name is None:
        repo_name = next((parent.name for parent in (policy.root, *policy.root.parents)
                          if (parent / ".git").exists() and not (parent / ".git").is_symlink()), "Project")
    repo_name = _policy_exact(policy, _require_text(repo_name, "repo_name", max_length=100), "repo_name")
    revision = _policy_text(
        policy, _require_text(manifest.get("revision"), "revision", max_length=200), "revision")
    base_ref = manifest.get("base_ref")
    if base_ref is not None:
        base_ref = _policy_text(
            policy, _require_text(base_ref, "base_ref", max_length=120), "base_ref")
    synthetic = manifest.get("synthetic", False)
    if not isinstance(synthetic, bool):
        raise DemoThemeError("synthetic must be a boolean")
    closing = manifest.get("closing")
    if closing is None:
        closing = "Thanks for your attention and see you in the next one."
    else:
        closing = _policy_text(
            policy, _require_text(closing, "closing", max_length=120), "closing")
    raw_scenes = manifest.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise DemoThemeError("Manifest scenes must be a non-empty list")
    if len(raw_scenes) > MAX_MANIFEST_SCENES:
        raise DemoThemeError("Too many manifest scenes for the agenda layout")
    scenes = []
    seen = set()
    allowed_scene = {
        "id", "type", "criteria", "caption", "asset", "duration", "narration",
        "command", "url", "duration_ms", "title", "api_focus", "terminal_focus",
    }
    for raw in raw_scenes:
        if not isinstance(raw, Mapping):
            raise DemoThemeError("Scene must be a mapping")
        extra = set(raw) - allowed_scene
        if extra:
            raise DemoThemeError("Unknown scene field: " + ", ".join(sorted(map(str, extra))))
        scene_id = raw.get("id")
        if (not isinstance(scene_id, str) or not _IDENTIFIER.fullmatch(scene_id)
                or scene_id in seen or scene_id in {"title", "agenda", "closing"}):
            raise DemoThemeError("Invalid or duplicate scene id")
        _policy_exact(policy, scene_id, "scene id")
        seen.add(scene_id)
        kind = raw.get("type")
        if kind not in SUPPORTED_SCENE_TYPES:
            raise DemoThemeError("Unsupported scene type")
        caption = _policy_text(
            policy, _require_text(raw.get("caption"), "scene caption", max_length=160), "scene caption")
        asset = _policy_exact(
            policy, _require_text(raw.get("asset"), "scene asset", max_length=240), "scene asset")
        duration = raw.get("duration")
        beats = scene_beats(duration)  # validates number/range
        if kind in {"terminal", "api"}:
            # No separate captured action is available; transition directly to result.
            beats["result"]["start"] = beats["action"]["start"]
            del beats["action"]
        criteria = raw.get("criteria", [])
        if not isinstance(criteria, list) or len(criteria) > 8:
            raise DemoThemeError("Scene criteria must be a list")
        clean_criteria = []
        for item in criteria:
            clean_criteria.append(_policy_text(
                policy, _require_text(item, "criterion", max_length=40), "criterion"))
        title_value = raw.get("title")
        scene_title = (_policy_text(
            policy, _require_text(title_value, "scene title", max_length=80), "scene title")
            if title_value is not None
            else _policy_exact(policy, _humanize(scene_id), "scene title"))
        scene = {
            "id": scene_id, "type": kind, "caption": caption, "asset": asset,
            "duration": float(duration), "beats": beats, "criteria": clean_criteria,
            "title": scene_title, "narration": None,
        }
        if raw.get("narration") is not None:
            scene["narration"] = _policy_text(
                policy, _require_text(raw["narration"], "narration",
                                      max_length=2000, multiline=True), "narration")
        terminal_focus = raw.get("terminal_focus")
        if terminal_focus is not None:
            if kind != "terminal" or not isinstance(terminal_focus, Mapping) or set(terminal_focus) != {"start", "end"}:
                raise DemoThemeError("Invalid terminal focus")
            start, end = terminal_focus["start"], terminal_focus["end"]
            if (isinstance(start, bool) or isinstance(end, bool) or not isinstance(start, int)
                    or not isinstance(end, int) or start < 1 or end < start or end - start > 3):
                raise DemoThemeError("Invalid terminal focus range")
            scene["terminal_focus"] = {"start": start, "end": end}
        focus = raw.get("api_focus")
        if focus is not None:
            if kind != "api" or not isinstance(focus, Mapping) or not focus or set(focus) - {"request", "response"}:
                raise DemoThemeError("Invalid API focus")
            for field in focus.values():
                if not isinstance(field, str) or not _IDENTIFIER.fullmatch(field):
                    raise DemoThemeError("Invalid API focus field")
                _policy_exact(policy, field, "API focus field")
            scene["api_focus"] = dict(focus)
        # Command arguments may contain secrets; never copy manifest commands.
        if raw.get("url") is not None:
            scene["url"] = _safe_url(policy, raw["url"])
        if raw.get("duration_ms") is not None:
            value = raw["duration_ms"]
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or not 0 <= value <= 3_600_000):
                raise DemoThemeError("Invalid editorial duration_ms")
            scene["duration_ms"] = float(value)
        scenes.append(scene)
    return {
        "task_id": task_id, "title": title, "repo_name": repo_name, "revision": revision,
        "base_ref": base_ref, "synthetic": synthetic, "closing": closing,
        "scenes": scenes,
    }

def _load_capture(artifact_root: Path, relative: str) -> tuple[Path, dict]:
    path = _confined(artifact_root, relative, must_exist=True)
    if path.stat().st_size > MAX_CAPTURE_BYTES:
        raise DemoThemeError("Capture record exceeds display limit")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise DemoThemeError("Invalid capture record") from None
    if not isinstance(record, dict):
        raise DemoThemeError("Invalid capture record")
    if record.get("redaction") != "applied_not_verified":
        raise DemoThemeError("Capture redaction is not resolved")
    policy_revision = record.get("policy_revision")
    if not isinstance(policy_revision, str) or not policy_revision:
        raise DemoThemeError("Capture policy revision is missing")
    return path, record


def _json_display(value: object, max_chars: int, max_lines: int) -> str:
    try:
        text = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        raise DemoThemeError("Unsupported JSON display value") from None
    return _bounded_block(text, max_chars, max_lines)


def _bounded_block(text: str, max_chars: int, max_lines: int) -> str:
    lines = text.splitlines() or [""]
    shown = lines[:max_lines]
    clipped = "\n".join(shown)
    if len(clipped) > max_chars:
        clipped = clipped[:max_chars]
    if len(lines) > max_lines or len("\n".join(lines)) > max_chars:
        clipped += "\n… display truncated; full sanitized capture retained"
    return clipped


def _format_headers(headers: object, *, max_chars: int = 240, max_lines: int = 5) -> str:
    items: list[tuple[str, str]] = []
    if isinstance(headers, Mapping):
        for key, value in headers.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise DemoThemeError("Unsupported header record")
            items.append((key, value))
    elif isinstance(headers, list):
        for entry in headers:
            if not isinstance(entry, Mapping):
                raise DemoThemeError("Unsupported header record")
            for key, value in entry.items():
                if not isinstance(key, str) or not isinstance(value, str):
                    raise DemoThemeError("Unsupported header record")
                items.append((key, value))
    else:
        raise DemoThemeError("Unsupported header record")
    if not items:
        return "(none recorded)"
    text = "\n".join(f"{key}: {value}" for key, value in items[:max_lines])
    if len(items) > max_lines:
        text += f"\n… {len(items) - max_lines} headers not shown; raw capture retained"
    return _bounded_block(text, max_chars, max_lines + 2)


def _fit_terminal_lines(output: str) -> list[tuple[str, str]]:
    if not isinstance(output, str):
        raise DemoThemeError("Terminal output must be a string")
    raw = output.splitlines()
    if not raw:
        return [("No output recorded", "note")]
    displayed: list[tuple[str, str]] = []
    truncated_lines = 0
    for line in raw[:MAX_TERMINAL_LINES]:
        if len(line) > MAX_TERMINAL_CHARS:
            displayed.append((line[:MAX_TERMINAL_CHARS] + " …", "out"))
            truncated_lines += 1
        else:
            displayed.append((line, "out"))
    omitted = len(raw) - min(len(raw), MAX_TERMINAL_LINES)
    if omitted:
        displayed.append((f"… {omitted} further lines not shown; full sanitized capture retained", "note"))
    if truncated_lines:
        displayed.append((f"{truncated_lines} long line(s) shortened for display; raw capture retained", "note"))
    return displayed


def _duration_text(value: float) -> str:
    return f"{value:g}"


def _window(kind: str, title: str, badges: list[str], body: str, extra_class: str = "") -> str:
    badge_html = "".join(f'<span class="win-badge">{escape_text(item)}</span>' for item in badges)
    return (
        f'<div class="app-window {extra_class}">'
        f'<div class="win-bar">'
        f'<span class="traffic"><i class="dot rose"></i><i class="dot violet"></i><i class="dot cyan"></i></span>'
        f'<span class="win-title">{escape_text(title)}</span>'
        f'<span class="win-badges">{badge_html}</span>'
        f'</div>{body}</div>'
    )


def _highlight(kind: str, label: str, window: Mapping[str, float],
               highlight_id: str | None = None) -> str:
    start = window["start"]
    duration = round(window["end"] - start, 3)
    id_attr = f' id="{escape_text(highlight_id)}"' if highlight_id else ""
    return (
        f'<div{id_attr} class="hl hl-{kind} clip" data-start="{start:.3f}" data-duration="{duration:.3f}" '
        f'data-track-index="3"><span class="hl-label">{escape_text(label)}</span></div>'
    )


def _status_criteria(criteria: list[str]) -> str:
    if not criteria:
        return ""
    chips = "".join(f'<span class="criterion">{escape_text(item)}</span>' for item in criteria)
    return f'<span class="criteria">{chips}</span>'


def _scene_header(index: int, total: int, scene: Mapping, synthetic: bool) -> str:
    badges = f'<span class="scene-index">{index:02d} / {total:02d}</span>'
    tags = _status_criteria(scene["criteria"])
    if synthetic:
        tags += '<span class="synthetic-badge">SYNTHETIC FIXTURE</span>'
    head_tags = f'<div class="head-tags">{tags}</div>' if tags else ""
    return (
        f'<div class="scene-head"><div class="head-row"><div class="kicker">{badges}'
        f'<span class="kicker-type">{escape_text(scene["type"].upper())}</span></div>{head_tags}</div>'
        f'<h1 class="scene-title">{escape_text(scene["title"])}</h1></div>'
    )


def _scene_frame(index: int, total: int, scene: Mapping, synthetic: bool,
                 window_html: str, extra_html: str = "") -> str:
    return _scene_header(index, total, scene, synthetic) + window_html + extra_html


def _terminal_focus_lines(output: object, focus: Mapping) -> list[tuple[str, bool]]:
    if not isinstance(output, str):
        raise DemoThemeError("Invalid terminal capture record")
    lines = output.splitlines()
    start, end = focus["start"], focus["end"]
    if end > len(lines):
        raise DemoThemeError("Terminal focus range exceeds captured output")
    first, last = max(0, start - 3), min(len(lines), end + 2)
    selected = []
    if first:
        selected.append(("… earlier lines omitted", False))
    for index in range(first, last):
        line = lines[index]
        shown = line if len(line) <= MAX_TERMINAL_CHARS else line[:MAX_TERMINAL_CHARS] + " …"
        selected.append((shown, start <= index + 1 <= end))
    if last < len(lines):
        selected.append(("… further lines omitted", False))
    return selected


def _terminal_html(scene: Mapping, record: Mapping, synthetic: bool) -> tuple[str, str]:
    output = record.get("output")
    exit_code = record.get("exit_code")
    passed = record.get("passed")
    if not isinstance(output, str) or isinstance(exit_code, bool) or not isinstance(exit_code, int):
        raise DemoThemeError("Invalid terminal capture record")
    if not isinstance(passed, bool):
        raise DemoThemeError("Invalid terminal capture record")
    lines = _fit_terminal_lines(output)
    command = scene.get("command")
    command_text = escape_text(command) if command else "(command arguments not stored in capture)"
    command_class = "prompt-cmd" + ("" if command else " missing")
    line_html = "".join(
        f'<div class="term-line {kind}"><span class="term-line-inner">{escape_text(text)}</span></div>'
        for text, kind in lines
    )
    beats = scene["beats"]
    if "terminal_focus" in scene:
        selected = _terminal_focus_lines(output, scene["terminal_focus"])
        detail = "".join(
            f'<div class="term-line"><span class="term-line-inner{" term-focus" if active else ""}">{escape_text(text)}</span></div>'
            for text, active in selected
        )
        transition = min(scene["duration"] - 0.3, beats["result"]["start"] + 0.8)
        line_html = (f'<div class="terminal-view clip terminal-overview" data-start="0" data-duration="{transition:.3f}" data-track-index="1">{line_html}</div>'
                     f'<div class="terminal-view clip terminal-detail" data-start="{transition:.3f}" data-duration="{scene["duration"] - transition:.3f}" data-track-index="1">{detail}</div>')
    badges = ["REPLAYED CAPTURE · ORDERED EDITORIAL PLAYBACK"]
    body = (
        f'<div class="terminal-body">'
        f'<div class="prompt-area">'
        f'<div class="prompt-line"><span class="prompt-mark">$</span>'
        f'<span class="{command_class}">{command_text}</span></div>'
        f'{_highlight("input", "INPUT · command", beats["input"], scene["comp_id"] + "-hl-input")}'
        f'</div>'
        f'<div class="output-wrap">'
        f'<div class="output-area">{line_html}</div>'
        f'{_highlight("result", "RESULT · captured output", beats["result"], scene["comp_id"] + "-hl-result")}'
        f'</div>'
        f'<div class="status-row clip" id="{scene["comp_id"]}-status" '
        f'data-start="{beats["result"]["start"]:.3f}" '
        f'data-duration="{scene["duration"] - beats["result"]["start"]:.3f}" data-track-index="2">'
        f'<span class="exit-chip {"pass" if passed else "fail"}">EXIT {exit_code} · '
        f'{"PASS" if passed else "FAIL"}</span>'
        f''
        f'</div>'
        f'</div>'
    )
    window = _window("terminal", "Terminal", badges, body)
    stagger = max(0.0, min(0.06, (beats["result"]["end"] - beats["result"]["start"] - 0.25)
                              / max(len(lines), 1)))
    script = f"""
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#root .prompt-line", {{ opacity: 1 }}, {{ opacity: 1, duration: 0.01 }}, 0);
      tl.fromTo("#root .term-line-inner",
        {{ opacity: 0, y: 6 }},
        {{ opacity: 1, y: 0, duration: 0.2, stagger: {stagger:.3f}, ease: "power2.out" }},
        {beats["result"]["start"]:.3f});
      window.__timelines["{scene["comp_id"]}"] = tl;
    """
    return window, script


def _api_focused_body(value, field, scene):
    """Display an overview and an explicitly selected captured top-level field."""
    if field is None:
        return f'<pre class="body-box">{escape_text("(no request body)" if value is None else _json_display(value, 900, 12))}</pre>'
    if not isinstance(value, dict) or field not in value:
        raise DemoThemeError("API focus field not found in captured body")
    try:
        lines = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False).splitlines()
        prefix = "  " + json.dumps(field, ensure_ascii=False) + ":"
        index = next(i for i, line in enumerate(lines) if line.startswith(prefix))
    except (TypeError, ValueError, StopIteration):
        raise DemoThemeError("Invalid API focus body") from None
    overview = "\n".join(lines[:9]) + ("\n… more below" if len(lines) > 9 else "")
    start, end = max(0, index - 2), min(len(lines), index + 3)
    detail_lines = [('<span class="api-field-focus">' + escape_text(line) + '</span>') if i == index else escape_text(line)
                    for i, line in enumerate(lines[start:end], start)]
    detail = ("… above\n" if start else "") + "\n".join(detail_lines) + ("\n… more below" if end < len(lines) else "")
    transition = min(scene["duration"] - 0.3, scene["beats"]["result"]["start"] + 0.8)
    return (f'<pre class="body-box clip api-overview" data-start="0" data-duration="{transition:.3f}" data-track-index="2">{escape_text(overview)}</pre>'
            f'<pre class="body-box clip api-detail" data-start="{transition:.3f}" data-duration="{scene["duration"] - transition:.3f}" data-track-index="2">{detail}</pre>')


def _api_html(scene: Mapping, record: Mapping, synthetic: bool, calls=()) -> tuple[str, str]:
    method, url, status, passed = (record.get(k) for k in ("method", "url", "status", "passed"))
    if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"} or not isinstance(url, str) or isinstance(status, bool) or not isinstance(status, int) or not isinstance(passed, bool):
        raise DemoThemeError("Invalid API capture record")
    focus = scene.get("api_focus", {})
    request_body = _api_focused_body(record.get("request_body"), focus.get("request"), scene)
    response_body = _api_focused_body(record.get("response_body"), focus.get("response"), scene)
    try:
        status_text = f"{status} {HTTPStatus(status).phrase}"
    except ValueError:
        status_text = str(status)
    beats = scene["beats"]
    timing = (f"Editorial pacing: {_duration_text(scene['duration_ms'])} ms (unverified, not captured)"
              if "duration_ms" in scene else "Captured duration not recorded · editorial reading hold")
    rows = []
    for other, captured in calls:
        verb, endpoint = captured.get("method"), captured.get("url")
        if verb not in {"GET", "POST", "PUT", "PATCH", "DELETE"} or not isinstance(endpoint, str):
            raise DemoThemeError("Invalid API capture record")
        path = urlsplit(endpoint).path or "/"
        active = " active" if other["id"] == scene["id"] else ""
        rows.append(f'<div class="api-call{active}"><span>{escape_text(verb)}</span><span>{escape_text(path)}</span></div>')
    body = f"""
      <div class="api-workspace"><aside class="api-sidebar"><div class="api-sidebar-title">Requests</div>{''.join(rows)}</aside>
        <div class="api-main"><div class="req-top"><span class="method-pill">{escape_text(method)}</span>
          <span class="url-bar"><span class="url-text">{escape_text(url)}</span></span>
          <span class="send-wrap"><span class="send-btn">Send</span></span></div>
          <div class="api-split"><div class="api-pane request-pane"><div class="meta-label">Request body</div>{request_body}{_highlight("input", "INPUT · request", beats["input"], scene["comp_id"] + "-hl-input")}</div>
            <div class="api-pane response-pane"><div class="response-layer">
              <div class="state-card clip" id="api-idle" data-start="0" data-duration="{beats['result']['start']:.3f}" data-track-index="2"><div class="state-title">Ready to send</div><div class="state-copy">Response appears in the result.</div></div>
              <div class="response-content clip" id="api-response" data-start="{beats['result']['start']:.3f}" data-duration="{scene['duration'] - beats['result']['start']:.3f}" data-track-index="2"><div class="response-inner"><div class="resp-top"><span class="status-pill {'pass' if passed else 'fail'}">{escape_text(status_text)}</span><span class="duration-note">{escape_text(timing)}</span></div><div class="meta-label">Response body</div>{response_body}</div></div>
            </div>{_highlight("result", "RESULT · response", beats["result"], scene["comp_id"] + "-hl-result")}</div>
          </div></div></div>"""
    script = f"""const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#root .response-inner", {{ opacity: 0, y: 8 }}, {{ opacity: 1, y: 0, duration: 0.22 }}, {beats['result']['start']:.3f});
      window.__timelines["{scene['comp_id']}"] = tl;"""
    return _window("api", "API workspace", ["RECONSTRUCTED EVIDENCE PANEL · FROM CAPTURED RECORD"], body), script


def _browser_frames(scene: Mapping, record: Mapping, artifact_root: Path,
                    capture_path: Path) -> tuple[list[dict], list[tuple[Path, str]]]:
    frames = record.get("frames")
    if not isinstance(frames, list) or not frames:
        raise DemoThemeError("Invalid browser capture frames")
    resolved = []
    for frame in frames:
        if not isinstance(frame, Mapping):
            raise DemoThemeError("Invalid browser capture frame")
        relative = frame.get("asset")
        expected_hash = frame.get("sha256")
        if not isinstance(relative, str) or not isinstance(expected_hash, str):
            raise DemoThemeError("Invalid browser capture frame")
        source = _confined(capture_path.parent, relative, must_exist=True)
        if source.stat().st_size > MAX_ASSET_BYTES:
            raise DemoThemeError("Browser frame exceeds display limit")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if digest != expected_hash:
            raise DemoThemeError("Browser frame checksum mismatch")
        resolved.append({"source": source, "sha256": expected_hash})
    return resolved, []


def _browser_html(scene: Mapping, record: Mapping, synthetic: bool,
                  frames: list[Mapping], asset_paths: list[str]) -> tuple[str, str]:
    if not isinstance(record.get("passed"), bool):
        raise DemoThemeError("Invalid browser capture record")
    beats = scene["beats"]
    focus = record.get("focus")
    viewport = None
    rects = {}
    if focus is not None:
        import struct
        if not isinstance(focus, Mapping) or "viewport" not in focus or set(focus) - {"viewport", "input", "action", "result"}:
            raise DemoThemeError("Invalid browser focus")
        viewport = focus["viewport"]
        if not isinstance(viewport, Mapping):
            raise DemoThemeError("Invalid browser focus")
        width, height = viewport.get("width"), viewport.get("height")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in (width, height)):
            raise DemoThemeError("Invalid browser focus")
        for frame in frames:
            header = frame["source"].read_bytes()[:24]
            if (len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n"
                    or struct.unpack(">II", header[16:24]) != (width, height)):
                raise DemoThemeError("Browser focus viewport does not match captured frame")
        for kind in ("input", "action", "result"):
            if kind not in focus:
                continue
            rect = focus[kind]
            if not isinstance(rect, Mapping):
                raise DemoThemeError("Invalid browser focus")
            values = [rect.get(k) for k in ("x", "y", "width", "height")]
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
                raise DemoThemeError("Invalid browser focus")
            x, y, w, h = values
            if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
                raise DemoThemeError("Invalid browser focus")
            rects[kind] = (x, y, w, h)
    width, height = (viewport["width"], viewport["height"]) if viewport else (16, 9)
    stages = [("input", 0, beats["action"]["start"], asset_paths[0]),
              ("action", beats["action"]["start"], beats["result"]["start"], asset_paths[1] if len(asset_paths) > 2 else asset_paths[0]),
              ("result", beats["result"]["start"], scene["duration"], asset_paths[-1])]
    zoom_specs = {}
    for kind, preferred in (("action", 2.4), ("result", 2.0)):
        if kind not in rects:
            continue
        x, y, w, h = rects[kind]
        scale = max(1.0, min(preferred, width / (w + 16), height / (h + 16)))
        tx = min(0, max(width * (1 - scale), width / 2 - scale * (x + w / 2)))
        ty = min(0, max(height * (1 - scale), height / 2 - scale * (y + h / 2)))
        zoom_specs[kind] = (scale, tx, ty)
    shots = []
    for kind, start, end, path in stages:
        mark = ""
        if kind in rects:
            x, y, w, h = rects[kind]
            pad = 8
            left, top = max(0, x-pad), max(0, y-pad)
            right, bottom = min(width, x+w+pad), min(height, y+h+pad)
            scale, tx, ty = zoom_specs.get(kind, (1, 0, 0))
            final_left, final_top = max(0, x*scale+tx-pad), max(0, y*scale+ty-pad)
            final_right, final_bottom = min(width, (x+w)*scale+tx+pad), min(height, (y+h)*scale+ty+pad)
            label_vertical = "below" if min(top, final_top) < 40 else "above"
            label_horizontal = "right" if max(left, final_left) + 160 > width else "left"
            mark = (f'<div class="target-outline target-{kind}" style="left:{left/width*100:.6f}%;top:{top/height*100:.6f}%;'
                    f'width:{(right-left)/width*100:.6f}%;height:{(bottom-top)/height*100:.6f}%">'
                    f'<span class="target-label {label_vertical} {label_horizontal}">{kind.upper()}</span></div>')
        shots.append(f'<div id="{scene["comp_id"]}-shot-{kind}" class="browser-shot clip" '
                     f'style="aspect-ratio:{width}/{height}" data-start="{start:.3f}" data-duration="{end-start:.3f}" data-track-index="1">'
                     f'<img class="browser-frame" src="{escape_text(path)}" alt="Captured {kind} browser state">{mark}</div>')
    url_text = scene.get("url", "loopback fixture (URL not stored in capture)")
    body = f'''<div class="browser-body"><div class="browser-nav"><span class="nav-controls"><span>‹</span><span>›</span><span>↻</span></span>
      <span class="url-shell"><span class="url-label">URL · MANIFEST (NOT CAPTURED PROOF)</span><span class="url-text">{escape_text(url_text)}</span></span>
      <span class="nav-tag">PRESENTATION FRAMING</span></div>
      <div class="browser-viewport">{''.join(shots)}</div></div>'''
    zoom = ""
    for kind, (scale, tx, ty) in zoom_specs.items():
        x, y, w, h = rects[kind]
        pad = 8
        left, top = max(0, x-pad), max(0, y-pad)
        right, bottom = min(width, x+w+pad), min(height, y+h+pad)
        final_left, final_top = max(0, x*scale+tx-pad), max(0, y*scale+ty-pad)
        final_right, final_bottom = min(width, (x+w)*scale+tx+pad), min(height, (y+h)*scale+ty+pad)
        shot = f"#root #{scene['comp_id']}-shot-{kind}"
        zoom += f'const box_{kind} = document.querySelector("{shot}");'
        zoom += f'tl.to("{shot} .browser-frame", {{scale: {scale}, transformOrigin: "0 0", x: {tx/width:.9f} * box_{kind}.clientWidth, y: {ty/height:.9f} * box_{kind}.clientHeight, duration: 0.35}}, {beats[kind]["start"]:.3f});'
        zoom += f'tl.to("{shot} .target-outline", {{left: "{final_left/width*100:.6f}%", top: "{final_top/height*100:.6f}%", width: "{(final_right-final_left)/width*100:.6f}%", height: "{(final_bottom-final_top)/height*100:.6f}%", duration: 0.35}}, {beats[kind]["start"]:.3f});'
        if kind == "result":
            reset = max(beats[kind]["start"] + 0.4, scene["duration"] - 0.45)
            zoom += f'tl.to("{shot} .browser-frame", {{scale: 1, x: 0, y: 0, duration: 0.35}}, {reset:.3f});'
            zoom += f'tl.to("{shot} .target-outline", {{left: "{left/width*100:.6f}%", top: "{top/height*100:.6f}%", width: "{(right-left)/width*100:.6f}%", height: "{(bottom-top)/height*100:.6f}%", duration: 0.35}}, {reset:.3f});'
    script = f'const tl = gsap.timeline({{ paused: true }}); {zoom} window.__timelines["{scene["comp_id"]}"] = tl;'
    return _window("browser", "Browser", [], body), script

def _diff_html(scene: Mapping, record: Mapping, synthetic: bool) -> tuple[str, str]:
    from itertools import zip_longest
    from difflib import SequenceMatcher
    patches = record.get("patches")
    if not isinstance(patches, list) or not all(isinstance(item, str) for item in patches):
        raise DemoThemeError("Invalid diff capture record")
    rows = []
    for patch in patches:
        path, old, new, removed, added = "", None, None, [], []
        def flush():
            nonlocal removed, added
            for left, right in zip_longest(removed, added):
                rows.append(("change", left, right))
            removed, added = [], []
        for line in patch.splitlines():
            if line.startswith("diff --git "):
                flush(); path = line[len("diff --git "):]; old = new = None
            elif line.startswith("+++ ") and old is None:
                shown = line[4:]
                path = shown[2:] if shown.startswith("b/") else shown
            elif line.startswith("@@ "):
                flush()
                match = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
                if not match:
                    raise DemoThemeError("Invalid diff hunk")
                old, new = map(int, match.groups())
                rows.append(("header", path, line))
            elif old is not None and line.startswith("-"):
                removed.append((old, line[1:])); old += 1
            elif new is not None and line.startswith("+"):
                added.append((new, line[1:])); new += 1
            elif old is not None and line.startswith(" "):
                flush(); rows.append(("context", (old, line[1:]), (new, line[1:]))); old += 1; new += 1
            elif line == "[REDACTED]":
                flush(); rows.append(("notice", "Redacted line; position unavailable", None))
        flush()
    if not rows:
        rows = [("notice", "No textual changes available", None)]
    truncated = len(rows) > MAX_DIFF_LINES
    rows = rows[:MAX_DIFF_LINES]
    def cell(left, right, kind, contents=None):
        item = left if left is not None else right
        if item is None:
            return ""
        text = item[1]
        marker = "-" if kind == "del" else "+" if kind == "add" else " "
        old_number = str(left[0]) if left is not None else ""
        new_number = str(right[0]) if right is not None else ""
        code = contents if contents is not None else escape_text(text[:MAX_DIFF_CHARS])
        return (f'<div class="diff-cell {kind}"><span class="diff-number">{old_number}</span>'
                f'<span class="diff-number">{new_number}</span><span class="diff-marker">{marker}</span><code>{code}</code></div>')
    before, comparison, removed_rows, added_rows = [], [], [], []
    def flush_comparison():
        comparison.extend(removed_rows)
        comparison.extend(added_rows)
        removed_rows.clear()
        added_rows.clear()
    for kind, left, right in rows:
        if kind == "header":
            flush_comparison()
            header = f'<div class="diff-header"><strong>{escape_text(left)}</strong><br>{escape_text(right)}</div>'
            before.append(header); comparison.append(header)
        elif kind == "notice":
            flush_comparison()
            notice = f'<div class="diff-header">{escape_text(left)}</div>'
            before.append(notice); comparison.append(notice)
        elif kind == "context":
            flush_comparison()
            before.append(cell(left, None, "context"))
            comparison.append(cell(left, right, "context"))
        else:
            if left is not None:
                before.append(cell(left, None, "context"))
            old_html = new_html = None
            if left is not None and right is not None:
                old_text, new_text = left[1][:MAX_DIFF_CHARS], right[1][:MAX_DIFF_CHARS]
                old_parts, new_parts = [], []
                for tag, i1, i2, j1, j2 in SequenceMatcher(None, old_text, new_text, autojunk=False).get_opcodes():
                    old_piece, new_piece = escape_text(old_text[i1:i2]), escape_text(new_text[j1:j2])
                    old_parts.append(old_piece if tag == "equal" else f'<span class="diff-word-del">{old_piece}</span>')
                    new_parts.append(new_piece if tag == "equal" else f'<span class="diff-word-add">{new_piece}</span>')
                old_html, new_html = "".join(old_parts), "".join(new_parts)
            if left is not None:
                removed_rows.append(cell(left, None, "del", old_html))
            if right is not None:
                added_rows.append(cell(None, right, "add", new_html))
    flush_comparison()
    if len(comparison) > MAX_DIFF_LINES:
        comparison = comparison[:MAX_DIFF_LINES]
        truncated = True
    if truncated:
        before.append('<div class="diff-header">… additional changes omitted from view</div>')
        comparison.append('<div class="diff-header">… additional changes omitted from view</div>')
    transition = scene["beats"]["result"]["start"]
    body = f'''<div class="diff-body"><div class="diff-wrap">
      <div class="diff-area clip" data-start="0" data-duration="{transition:.3f}" data-track-index="1"><div class="meta-label">Before</div>{''.join(before)}</div>
      <div class="diff-area clip" data-start="{transition:.3f}" data-duration="{scene['duration'] - transition:.3f}" data-track-index="1"><div class="meta-label">Changes</div>{''.join(comparison)}</div>
      </div></div>'''
    script = f'const tl = gsap.timeline({{ paused: true }}); window.__timelines["{scene["comp_id"]}"] = tl;'
    return _window("diff", "Changes", [], body), script

def _scene_template(comp_id: str, theme: Mapping[str, str], body_html: str,
                    script_js: str, extra_css: str, duration: float) -> str:
    return f"""<template>
  <style>
    {_font_faces(theme)}
    #root {{
      position: absolute;
      inset: 0;
{_theme_variables(theme)}
      font-family: var(--demo-font);
      color: var(--demo-foreground);
      background: var(--demo-canvas);
      overflow: hidden;
    }}
    #root * {{ box-sizing: border-box; }}
    #root .scene-head {{
      position: absolute; left: 96px; top: 64px; width: 1728px; height: 88px;
      display: flex; flex-direction: column; justify-content: space-between;
    }}
    #root .head-row {{ display: flex; align-items: center; justify-content: space-between; }}
    #root .kicker {{
      display: flex; align-items: center; gap: 16px;
      color: var(--demo-cyan); font-size: 24px; font-weight: 700; letter-spacing: 0.10em;
    }}
    #root .scene-index {{
      background: var(--demo-raised); color: var(--demo-foreground);
      padding: 4px 12px; border-radius: 999px; letter-spacing: 0.06em;
    }}
    #root .kicker-type {{ color: var(--demo-muted); }}
    #root .head-tags {{ display: flex; align-items: center; gap: 12px; }}
    #root .synthetic-badge {{
      border: 1px solid var(--demo-rose); color: var(--demo-rose); border-radius: 999px;
      padding: 4px 12px; font-size: 24px; font-weight: 700; letter-spacing: 0.06em;
    }}
    #root .criteria {{ display: flex; gap: 8px; }}
    #root .criterion {{
      background: var(--demo-surface); border: 1px solid rgba(184, 179, 199, 0.24);
      color: var(--demo-muted); border-radius: 999px; padding: 4px 12px;
      font-size: 24px; font-weight: 700; letter-spacing: 0.04em;
    }}
    #root .scene-title {{
      margin: 0; font-size: 36px; line-height: 1.1; font-weight: 700;
      letter-spacing: -0.02em; color: var(--demo-foreground);
    }}
    #root .app-window {{
      position: absolute; left: 96px; top: 168px; width: 1728px; height: 760px;
      background: var(--demo-surface);
      border: 1px solid rgba(184, 179, 199, 0.22);
      border-radius: 16px; overflow: hidden; display: flex; flex-direction: column;
    }}
    #root .win-bar {{
      height: 56px; flex: 0 0 56px; background: var(--demo-raised);
      border-bottom: 1px solid rgba(184, 179, 199, 0.18);
      display: flex; align-items: center; gap: 16px; padding: 0 20px;
    }}
    #root .traffic {{ display: flex; gap: 8px; }}
    #root .dot {{ width: 12px; height: 12px; border-radius: 50%; display: block; }}
    #root .dot.rose {{ background: var(--demo-rose); }}
    #root .dot.violet {{ background: var(--demo-violet); }}
    #root .dot.cyan {{ background: var(--demo-cyan); }}
    #root .win-title {{ font-size: 24px; font-weight: 700; color: var(--demo-foreground); white-space: nowrap; }}
    #root .win-badges {{ margin-left: auto; display: flex; gap: 8px; min-width: 0; }}
    #root .win-badge {{
      color: var(--demo-muted); border: 1px solid rgba(184, 179, 199, 0.22);
      background: rgba(3, 5, 12, 0.35); border-radius: 999px;
      padding: 4px 12px; font-size: 24px; font-weight: 700; letter-spacing: 0.04em;
      white-space: nowrap;
    }}
    #root .hl {{
      position: absolute; border: 3px solid var(--demo-violet); border-radius: 12px;
      background: rgba(143, 63, 242, 0.12); pointer-events: none; z-index: 20;
    }}
    #root .hl-action {{ border-color: var(--demo-cyan); background: rgba(25, 200, 222, 0.10); }}
    #root .hl-result {{ border-color: var(--demo-rose); background: rgba(246, 86, 147, 0.10); }}
    #root .hl-label {{
      position: absolute; top: -20px; left: 16px; background: var(--demo-violet);
      color: #FFFFFF; border-radius: 999px; padding: 4px 12px;
      font-size: 24px; font-weight: 700; letter-spacing: 0.04em; white-space: nowrap;
    }}
    #root .hl-action .hl-label {{ background: var(--demo-cyan); color: var(--demo-canvas); }}
    #root .hl-result .hl-label {{ background: var(--demo-rose); color: var(--demo-canvas); }}
    #root .playback-note {{ color: var(--demo-muted); font-size: 24px; line-height: 1.2; }}
    #root .terminal-body {{ padding: 16px 20px 12px; display: flex; flex-direction: column; flex: 1; min-height: 0; }}
    #root .prompt-area {{ position: relative; margin: 8px 0 8px; padding: 12px 16px; background: var(--demo-canvas); border-radius: 12px; }}
    #root .prompt-line {{ display: flex; gap: 12px; align-items: baseline; font-size: 24px; line-height: 1.35; }}
    #root .prompt-mark {{ color: var(--demo-cyan); font-weight: 700; }}
    #root .prompt-cmd {{ color: var(--demo-foreground); font-weight: 400; overflow-wrap: anywhere; max-width: 1520px; }}
    #root .prompt-cmd.missing {{ color: var(--demo-muted); }}
    #root .hl-input {{ inset: -8px; }}
    #root .output-wrap {{ position: relative; flex: 1; min-height: 0; }}
    #root .output-area {{
      position: relative; height: 100%; background: var(--demo-canvas); border-radius: 12px;
      padding: 12px 16px; border: 1px solid rgba(184, 179, 199, 0.14);
      display: flex; flex-direction: column; gap: 4px; overflow: hidden;
    }}
    #root .term-line {{ font-size: 24px; line-height: 1.4; white-space: pre; color: var(--demo-foreground); }}
    #root .term-line.note {{ color: var(--demo-muted); font-size: 24px; white-space: pre-wrap; }}
    #root .term-line-inner {{ display: inline-block; }}
    #root .terminal-view {{ position: absolute; inset: 12px 16px; }}
    #root .terminal-detail .term-line {{ font-size: 32px; }}
    #root .term-focus {{ background: rgba(143, 63, 242, 0.32); border-radius: 4px; padding: 0 8px; }}
    #root .hl-action, #root .hl-result {{ inset: 0; }}
    #root .status-row {{ display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-top: 8px; }}
    #root .exit-chip {{ font-size: 24px; font-weight: 700; padding: 4px 16px; border-radius: 999px; border: 1px solid var(--demo-cyan); color: var(--demo-cyan); white-space: nowrap; }}
    #root .exit-chip.fail {{ border-color: var(--demo-rose); color: var(--demo-rose); }}
    #root .api-workspace {{ display: flex; flex: 1; min-height: 0; }}
    #root .api-sidebar {{ width: 300px; flex: 0 0 300px; padding: 24px 12px; border-right: 1px solid rgba(184,179,199,.18); }}
    #root .api-sidebar-title {{ color: var(--demo-muted); font-size: 24px; font-weight: 700; padding: 8px 12px 24px; }}
    #root .api-call {{ display: flex; gap: 12px; padding: 16px 12px; font-size: 24px; overflow: hidden; white-space: nowrap; }}
    #root .api-call span:first-child {{ color: var(--demo-cyan); font-weight: 700; }}
    #root .api-call.active {{ background: var(--demo-raised); border-radius: 8px; }}
    #root .api-main {{ flex: 1; min-width: 0; display: flex; flex-direction: column; padding: 24px; gap: 24px; }}
    #root .api-split {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; flex: 1; min-height: 0; }}
    #root .api-split .api-pane {{ padding-top: 64px; }}
    #root .api-overview, #root .api-detail {{ position: absolute; left: 16px; right: 16px; top: 108px; }}
    #root .response-inner {{ position: relative; }}
    #root .response-inner .api-overview, #root .response-inner .api-detail {{ top: 116px; left: 0; right: 0; }}
    #root .api-pane .api-detail {{ font-size: 32px; border-color: var(--demo-violet); }}
    #root .api-field-focus {{ display: block; background: rgba(143,63,242,.32); color: var(--demo-foreground); }}
    #root .api-body {{ display: grid; grid-template-columns: 720px 1fr; grid-template-rows: minmax(0, 1fr); gap: 16px; padding: 16px 20px 12px; flex: 1; min-height: 0; }}
    #root .api-pane {{ position: relative; background: var(--demo-canvas); border-radius: 16px; border: 1px solid rgba(184, 179, 199, 0.16); padding: 48px 16px 12px; min-width: 0; min-height: 0; overflow: hidden; }}
    #root .api-pane .hl-label {{ top: 0; line-height: 1.1; }}
    #root .req-top {{ display: flex; align-items: flex-start; gap: 8px; margin-bottom: 0; }}
    #root .method-pill {{ background: var(--demo-cyan); color: var(--demo-canvas); border-radius: 8px; padding: 4px 8px; font-size: 24px; font-weight: 700; letter-spacing: 0.04em; }}
    #root .url-bar {{ display: flex; align-items: center; gap: 8px; flex: 1; min-width: 0; background: var(--demo-surface); border-radius: 8px; padding: 4px 12px; }}
    #root .url-label {{ color: var(--demo-muted); font-size: 24px; font-weight: 700; letter-spacing: 0.06em; }}
    #root .url-text {{ color: var(--demo-foreground); font-size: 24px; flex: 1; min-width: 0; white-space: normal; overflow-wrap: anywhere; line-height: 1.2; }}
    #root .send-wrap {{ position: relative; display: inline-flex; flex: 0 0 auto; }}
    #root .send-btn {{ background: var(--demo-violet); color: #FFFFFF; border: 0; border-radius: 8px; padding: 4px 12px; font-family: var(--demo-font); font-size: 24px; font-weight: 700; }}
    #root .send-wrap .hl-action {{ inset: -8px; border-radius: 12px; }}
    #root .send-wrap .hl-label {{ top: -36px; left: auto; right: 0; transform: none; }}
    #root .meta-label {{ color: var(--demo-cyan); font-size: 24px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; margin: 4px 0; line-height: 1.1; }}
    #root .kv-box, #root .body-box {{
      margin: 0; background: var(--demo-surface); border-radius: 8px; padding: 4px 12px;
      color: var(--demo-foreground); border: 1px solid rgba(184, 179, 199, 0.12);
      font-family: var(--demo-font); font-size: 24px; line-height: 1.3;
      white-space: pre-wrap; overflow-wrap: anywhere;
    }}
    #root .body-box {{ font-size: 24px; line-height: 1.3; }}
    #root .request-pane .hl-input {{ inset: 8px; }}
    #root .response-layer {{ position: relative; height: 100%; }}
    #root .state-card, #root .response-content {{ position: absolute; inset: 0; }}
    #root .state-card {{ display: flex; flex-direction: column; justify-content: center; align-items: flex-start; padding: 0 24px; gap: 12px; }}
    #root .state-title {{ font-size: 28px; font-weight: 700; color: var(--demo-foreground); }}
    #root .pending-state .state-title {{ color: var(--demo-cyan); }}
    #root .state-copy {{ font-size: 24px; line-height: 1.4; color: var(--demo-muted); max-width: 640px; }}
    #root .response-inner {{ height: 100%; }}
    #root .resp-top {{ display: flex; flex-direction: column; align-items: flex-start; gap: 4px; margin-bottom: 4px; }}
    #root .status-pill {{ font-size: 24px; font-weight: 700; border-radius: 999px; padding: 4px 12px; border: 1px solid var(--demo-cyan); color: var(--demo-cyan); }}
    #root .status-pill.fail {{ border-color: var(--demo-rose); color: var(--demo-rose); }}
    #root .duration-note {{ color: var(--demo-muted); font-size: 24px; line-height: 1.2; }}
    #root .response-pane .hl-result {{ inset: 8px; }}
    #root .browser-body {{ flex: 1; min-height: 0; display: flex; flex-direction: column; }}
    #root .browser-nav {{ height: 56px; flex: 0 0 56px; display: flex; align-items: center; gap: 12px; padding: 0 20px; border-bottom: 1px solid rgba(184, 179, 199, 0.14); }}
    #root .nav-controls {{ color: var(--demo-muted); font-size: 24px; display: flex; gap: 12px; }}
    #root .url-shell {{ position: relative; flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; background: var(--demo-canvas); border-radius: 999px; padding: 4px 16px; }}
    #root .url-shell .hl-input {{ inset: -4px; border-radius: 999px; }}
    #root .url-shell .hl-label {{ top: 50%; left: auto; right: 8px; transform: translateY(-50%); }}
    #root .url-shell .url-text {{ margin-right: 352px; }}
    #root .nav-tag {{ color: var(--demo-muted); font-size: 24px; font-weight: 700; letter-spacing: 0.04em; white-space: nowrap; }}
    #root .browser-viewport {{ position: relative; flex: 1; min-height: 0; margin: 12px 20px 8px; background: var(--demo-canvas); border-radius: 12px; border: 1px solid rgba(184, 179, 199, 0.14); overflow: hidden; }}
    #root .browser-shot {{ position: absolute; inset: 0; margin: auto; width: 100%; height: auto; max-width: 100%; max-height: 100%; }}
    #root .browser-frame {{ display: block; width: 100%; height: 100%; object-fit: contain; }}
    #root .target-outline {{ position: absolute; box-sizing: border-box; border: 3px solid var(--demo-violet); border-radius: 12px; background: rgba(143, 63, 242, 0.12); pointer-events: none; }}
    #root .target-label {{ position: absolute; padding: 4px 12px; border-radius: 999px; font: 700 24px/normal var(--demo-font); letter-spacing: 0.04em; color: #FFFFFF; background: var(--demo-violet); white-space: nowrap; }}
    #root .target-label.above {{ bottom: calc(100% + 4px); }}
    #root .target-label.below {{ top: calc(100% + 4px); }}
    #root .target-label.left {{ left: 0; }}
    #root .target-label.right {{ right: 0; }}
    #root .target-action .target-label {{ background: var(--demo-cyan); color: var(--demo-canvas); }}
    #root .target-result .target-label {{ background: var(--demo-rose); color: var(--demo-canvas); }}
    #root .target-action {{ border-color: var(--demo-cyan); background: rgba(25, 200, 222, 0.10); }}
    #root .target-result {{ border-color: var(--demo-rose); background: rgba(246, 86, 147, 0.10); }}
    #root .browser-foot {{ padding: 0 20px 12px; color: var(--demo-muted); font-size: 24px; line-height: 1.2; }}
    #root .diff-body {{ flex: 1; min-height: 0; padding: 16px 20px 12px; display: flex; flex-direction: column; }}
    #root .diff-wrap {{ position: relative; flex: 1; min-height: 0; }}
    #root .diff-area {{ position: absolute; inset: 0; height: 100%; background: var(--demo-canvas); border-radius: 12px; padding: 12px 16px; border: 1px solid rgba(184, 179, 199, 0.14); overflow: hidden; }}
    #root .diff-header {{ color: var(--demo-muted); background: var(--demo-raised); font: 24px/1.25 ui-monospace, monospace; padding: 4px 8px; white-space: pre-wrap; }}
    #root .diff-columns, #root .diff-pair {{ display: grid; grid-template-columns: 1fr 1fr; }}
    #root .diff-columns {{ color: var(--demo-muted); font-size: 24px; font-weight: 700; padding: 4px 12px; }}
    #root .diff-cell {{ min-width: 0; display: flex; gap: 8px; padding: 4px 8px; font: 24px/1.25 ui-monospace, monospace; color: var(--demo-foreground); overflow: hidden; white-space: pre; }}
    #root .diff-cell.del {{ background: rgba(246,86,147,.16); }}
    #root .diff-cell.add {{ background: rgba(47,180,115,.18); }}
    #root .diff-number {{ color: var(--demo-muted); width: 40px; flex: 0 0 40px; text-align: right; }}
    #root .diff-marker {{ width: 24px; flex: 0 0 24px; font-weight: 700; }}
    #root .diff-cell code {{ overflow: hidden; text-overflow: ellipsis; }}
    #root .diff-word-del {{ background: rgba(246,86,147,.4); }}
    #root .diff-word-add {{ background: rgba(47,180,115,.4); }}
    #root .diff-line {{ font-size: 24px; line-height: 1.35; white-space: pre; color: var(--demo-muted); }}
    #root .diff-line.add {{ color: var(--demo-cyan); }}
    #root .diff-line.del {{ color: var(--demo-rose); }}
    #root .diff-line.note {{ color: var(--demo-muted); white-space: pre-wrap; }}
    #root .diff-wrap .hl {{ inset: 0; }}
    #root .diff-body .playback-note {{ margin-top: 8px; }}
    #root .title-body {{
      position: absolute; left: 96px; top: 88px; width: 1728px; height: 880px;
      display: flex; flex-direction: column; justify-content: center; gap: 24px;
    }}
    #root .title-accent {{ width: 76px; height: 8px; border-radius: 999px; background: linear-gradient(90deg, var(--demo-violet), var(--demo-cyan), var(--demo-rose)); }}
    #root .title-kicker {{ color: var(--demo-cyan); font-size: 24px; font-weight: 700; letter-spacing: 0.12em; }}
    #root .title-main {{ margin: 0; font-weight: 700; line-height: 1.08; letter-spacing: -0.025em; color: var(--demo-foreground); max-width: 1560px; }}
    #root .title-meta {{ display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }}
    #root .task-pill {{ background: var(--demo-raised); border: 1px solid rgba(184, 179, 199, 0.22); color: var(--demo-foreground); border-radius: 999px; padding: 4px 16px; font-size: 24px; font-weight: 700; }}
    #root .rev-text {{ color: var(--demo-muted); font-size: 24px; overflow-wrap: anywhere; max-width: 1200px; }}
    #root .title-note {{ color: var(--demo-muted); font-size: 24px; margin-top: 8px; }}
    #root .agenda-body {{ position: absolute; left: 96px; top: 88px; width: 1728px; height: 880px; display: flex; flex-direction: column; gap: 20px; }}
    #root .section-kicker {{ color: var(--demo-cyan); font-size: 24px; font-weight: 700; letter-spacing: 0.12em; }}
    #root .section-heading {{ margin: 0; font-size: 44px; line-height: 1.1; font-weight: 700; letter-spacing: -0.02em; }}
    #root .agenda-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-top: 8px; }}
    #root .agenda-grid.single {{ grid-template-columns: 1fr; gap: 16px; }}
    #root .agenda-grid.dense .agenda-card {{ padding: 12px 16px; }}
    #root .agenda-grid.dense .agenda-title {{ font-size: 24px; }}
    #root .agenda-grid.dense .agenda-caption {{ font-size: 24px; }}
    #root .agenda-card {{
      background: var(--demo-surface); border: 1px solid rgba(184, 179, 199, 0.20);
      border-radius: 16px; padding: 16px 20px; display: flex; flex-direction: column; gap: 8px;
      min-width: 0;
    }}
    #root .agenda-top {{ display: flex; align-items: center; gap: 12px; }}
    #root .agenda-num {{ color: var(--demo-violet); font-size: 24px; font-weight: 700; }}
    #root .agenda-title {{ font-size: 28px; font-weight: 700; color: var(--demo-foreground); line-height: 1.15; }}
    #root .type-pill {{ margin-left: auto; color: var(--demo-cyan); border: 1px solid rgba(25, 200, 222, 0.45); border-radius: 999px; padding: 4px 12px; font-size: 24px; font-weight: 700; letter-spacing: 0.04em; white-space: nowrap; }}
    #root .agenda-caption {{ color: var(--demo-muted); font-size: 24px; line-height: 1.3; }}
    #root .agenda-criteria {{ display: flex; gap: 8px; margin-top: 4px; }}
    #root .closing-body {{ position: absolute; left: 96px; top: 88px; width: 1728px; height: 880px; display: flex; flex-direction: column; justify-content: center; gap: 24px; }}
    #root .closing-heading {{ margin: 0; font-size: 56px; line-height: 1.1; font-weight: 700; letter-spacing: -0.025em; max-width: 1560px; }}
    #root .closing-meta {{ display: flex; gap: 12px; flex-wrap: wrap; }}
    #root .closing-card {{ background: var(--demo-surface); border: 1px solid rgba(184, 179, 199, 0.20); border-radius: 16px; padding: 20px 24px; color: var(--demo-muted); font-size: 24px; line-height: 1.4; max-width: 1400px; }}
    #root .closing-list {{ color: var(--demo-foreground); font-size: 24px; line-height: 1.4; }}
    {extra_css}
  </style>
  <div id="root" data-composition-id="{escape_text(comp_id)}" data-width="1920" data-height="1080" data-duration="{duration:.3f}">
    {body_html}
  </div>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
  <script>
    (function () {{
      {script_js}
    }})();
  </script>
</template>"""


def _title_template(comp_id: str, theme: Mapping[str, str], manifest: Mapping) -> str:
    title = manifest["title"]
    size = 104 if len(title) <= 38 else 84 if len(title) <= 78 else 64
    extra_css = f"#root .title-main {{ font-size: {size}px; }}"
    body = f"""
      <div class="title-body">
        <div class="title-accent"></div>
        <div class="title-kicker anim-meta">{escape_text(manifest["repo_name"])}</div>
        <h1 class="title-main anim-title">{escape_text(title)}</h1>
      </div>
    """
    script = f"""
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#root .title-accent", {{ opacity: 0, scaleX: 0.2 }}, {{ opacity: 1, scaleX: 1, duration: 0.32, ease: "power2.out" }}, 0.12);
      tl.fromTo("#root .anim-title", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.42, ease: "power2.out" }}, 0.18);
      tl.fromTo("#root .anim-meta", {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.32, stagger: 0.06, ease: "power2.out" }}, 0.34);
      window.__timelines["{comp_id}"] = tl;
    """
    return _scene_template(comp_id, theme, body, script, extra_css, TERMINAL_DURATION)


def _agenda_template(comp_id: str, theme: Mapping[str, str], manifest: Mapping) -> str:
    scenes = manifest["scenes"]
    count = len(scenes)
    grid_class = "agenda-grid" + (" single" if count <= 6 else " dense")
    grid_style = "" if count <= 6 else "grid-template-rows:repeat(6, auto);grid-auto-flow:column;"
    cards = []
    for index, scene in enumerate(scenes, 1):
        criteria = _status_criteria(scene["criteria"])
        if criteria:
            criteria = f'<div class="agenda-criteria">{criteria}</div>'

        cards.append(
            f'<div class="agenda-card anim-card">'
            f'<div class="agenda-top"><span class="agenda-num">{index:02d}</span>'
            f'<span class="agenda-title">{escape_text(scene["title"])}</span>'
            f'<span class="type-pill">{escape_text(scene["type"].upper())}</span></div>'
            f'<div class="agenda-caption">{escape_text(scene["caption"])}</div>{criteria}</div>'
        )
    synthetic = ('<span class="synthetic-badge">SYNTHETIC FIXTURE</span>'
                 if manifest["synthetic"] else "")
    body = f"""
      <div class="agenda-body">
        <div class="head-row">
          <div><div class="section-kicker">AGENDA</div>
            <h1 class="section-heading">What this demo shows</h1></div>
          {synthetic}
        </div>
        <div class="{grid_class}" style="{grid_style}">
          {''.join(cards)}
        </div>
      </div>
    """
    script = f"""
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#root .section-kicker, #root .section-heading", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.28, stagger: 0.06, ease: "power2.out" }}, 0.10);
      tl.fromTo("#root .anim-card", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.30, stagger: 0.07, ease: "power2.out" }}, 0.22);
      window.__timelines["{comp_id}"] = tl;
    """
    return _scene_template(comp_id, theme, body, script, "", AGENDA_DURATION)


def _closing_template(comp_id: str, theme: Mapping[str, str], manifest: Mapping) -> str:
    body = f"""
      <div class="closing-body">
        <div class="title-accent anim-close"></div>
        <h1 class="closing-heading anim-close">{escape_text(manifest["closing"])}</h1>
      </div>
    """
    script = f"""
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#root .anim-close", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.34, stagger: 0.08, ease: "power2.out" }}, 0.12);
      window.__timelines["{comp_id}"] = tl;
    """
    return _scene_template(comp_id, theme, body, script, "", CLOSING_DURATION)


def _captions_template(comp_id: str, theme: Mapping[str, str], manifest: Mapping,
                       scene_starts: list[float], total_duration: float) -> str:
    groups = []
    animations = []
    for scene, start in zip(manifest["scenes"], scene_starts):
        caption_window = scene["beats"]["caption"]
        abs_start = round(start + caption_window["start"], 3)
        duration = round(caption_window["end"] - caption_window["start"], 3)
        group_id = f"cap-{scene['id']}"
        groups.append(
            f'<div id="{group_id}" class="caption-group clip" data-start="{abs_start:.3f}" '
            f'data-duration="{duration:.3f}" data-track-index="0">'
            f'<div class="caption-card anim-caption">{escape_text(scene["caption"])}</div></div>'
        )
        fade_in = abs_start + 0.04
        fade_out = abs_start + duration - 0.16
        animations.append(
            f'tl.fromTo("#{group_id} .anim-caption", {{ opacity: 0, y: 6 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.18, ease: "power2.out" }}, {fade_in:.3f});'
        )
        animations.append(
            f'tl.to("#{group_id} .anim-caption", {{ opacity: 0, duration: 0.12, ease: "power2.in" }}, {fade_out:.3f});'
        )
    body = "".join(groups)
    extra_css = """
    #root .caption-group {
      position: absolute; left: 0; right: 0; top: 948px; height: 112px;
      display: flex; align-items: center; justify-content: center; padding: 0 240px;
    }
    #root .caption-card {
      max-width: 1400px; background: var(--demo-surface);
      border: 1px solid rgba(184, 179, 199, 0.22); border-radius: 16px;
      padding: 8px 20px; color: var(--demo-foreground);
      font-size: 32px; line-height: 1.3; font-weight: 400; text-align: center;
    }
    """
    script = f"""
      const tl = gsap.timeline({{ paused: true }});
      {''.join(animations)}
      window.__timelines["{comp_id}"] = tl;
    """
    return f"""<template>
  <style>
    {_font_faces(theme)}
    #root {{
{_theme_variables(theme)}
      font-family: var(--demo-font); color: var(--demo-foreground);
      position: absolute; inset: 0; overflow: hidden;
    }}
    #root * {{ box-sizing: border-box; }}
    {extra_css}
  </style>
  <div id="root" data-composition-id="{escape_text(comp_id)}" data-width="1920" data-height="1080" data-duration="{total_duration:.3f}">
    {body}
  </div>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
  <script>
    (function () {{
      {script}
    }})();
  </script>
</template>"""


FONT_ASSET_NAMES = ("Inter-400.woff2", "Inter-700.woff2", "OFL-inter.txt", "PROVENANCE.md")


def _font_assets() -> list[tuple[str, Path]]:
    source = _canonical_assets() / "fonts"
    return [(name, source / name) for name in FONT_ASSET_NAMES
            if (source / name).is_file()]


def _copy_font_assets(output_dir: Path, *,
                      protected_inodes: frozenset[tuple[int, int]] = frozenset()) -> None:
    for name, src in _font_assets():
        target = output_dir / "assets" / "fonts" / name
        _write_bytes(target, src.read_bytes(), output_dir,
                     protected_inodes=protected_inodes)


def _index_html(theme: Mapping[str, str], hosts: list[dict], total_duration: float) -> str:
    host_html = []
    for host in hosts:
        host_html.append(
            f'<div id="{escape_text(host["id"])}" class="scene-host" '
            f'data-composition-id="{escape_text(host["id"])}" '
            f'data-composition-src="compositions/{escape_text(host["id"])}.html" '
            f'data-start="{host["start"]:.3f}" data-duration="{host["duration"]:.3f}" '
            f'data-track-index="{host["track"]}"'
            + (f' data-track-kind="{host["kind"]}"' if host.get("kind") else "")
            + '></div>'
        )
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <title>{escape_text("DevLoop demo")}</title>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      {_font_faces(theme)}
      :root {{
{_theme_variables(theme)}
      }}
      * {{ box-sizing: border-box; }}
      html, body {{ margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; background: var(--demo-canvas); font-family: var(--demo-font); }}
      #root {{
        position: relative; width: 1920px; height: 1080px; overflow: hidden;
        background: var(--demo-canvas);
      }}
      #main-backdrop {{ position: absolute; inset: 0; background:
        radial-gradient(circle at 84% 10%, rgba(143, 63, 242, 0.20), transparent 38%),
        radial-gradient(circle at 12% 88%, rgba(25, 200, 222, 0.12), transparent 36%),
        var(--demo-canvas); }}
      .scene-host {{ position: absolute; inset: 0; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_duration:.3f}"
         data-width="1920" data-height="1080" data-fps="30">
      <div id="main-backdrop"></div>
      {''.join(host_html)}
    </div>
    <script>
      (function () {{
        const tl = gsap.timeline({{ paused: true }});
        window.__timelines = window.__timelines || {{}};
        window.__timelines["main"] = tl;
      }})();
    </script>
  </body>
</html>
"""


def build_composition(manifest: Mapping, *, artifact_root: Path | str,
                      output_dir: Path | str,
                      theme: Mapping[str, str] | None = None,
                      preset: str = "dark") -> dict:
    """Write a confined HyperFrames composition for sanitized capture records.

    Returns a small metadata mapping with paths, durations, scene beats and the
    validated theme.  This helper does not render or validate the final video.
    """
    raw_root = Path(artifact_root)
    if not raw_root.is_dir() or raw_root.is_symlink():
        raise DemoThemeError("Artifact directory must be a real directory")
    artifact_root = raw_root.resolve()
    out_dir = _output_dir(artifact_root, output_dir)
    resolved_theme = validate_theme(theme, preset=preset)
    policy = _load_policy(artifact_root)
    parsed = _validate_manifest(manifest, policy)
    # Pre-load and validate every capture before writing any output files.
    prepared: list[dict] = []
    input_paths: list[Path] = []
    for index, scene in enumerate(parsed["scenes"], 1):
        capture_path, record = _load_capture(artifact_root, scene["asset"])
        if record.get("policy_revision") != policy.revision:
            raise DemoThemeError("Capture policy revision does not match project policy")
        if record.get("type") != scene["type"]:
            raise DemoThemeError("Capture type does not match scene type")
        if scene["type"] == "terminal" and "terminal_focus" in scene:
            _terminal_focus_lines(record.get("output"), scene["terminal_focus"])
        scene["comp_id"] = f"scene-{scene['id']}"
        entry = {"scene": scene, "index": index, "capture_path": capture_path, "record": record}
        input_paths.append(capture_path)
        if scene["type"] == "browser":
            frames, _ = _browser_frames(scene, record, artifact_root, capture_path)
            entry["frames"] = frames
            input_paths.extend(frame["source"] for frame in frames)
        prepared.append(entry)
    # Reject any output/input overlap before creating directories or writing.
    for source in input_paths:
        resolved_source = source.resolve(strict=True)
        if resolved_source == out_dir or out_dir in resolved_source.parents:
            raise DemoThemeError("Output directory overlaps loaded evidence")
    font_assets = _font_assets()
    protected_inodes = set()
    for source in (*input_paths, *(path for _, path in font_assets)):
        info = source.stat()
        protected_inodes.add((info.st_dev, info.st_ino))
    protected_inodes = frozenset(protected_inodes)
    planned_targets = [
        out_dir / "compositions" / "scene-title.html",
        out_dir / "compositions" / "scene-agenda.html",
        out_dir / "compositions" / "scene-closing.html",
        out_dir / "compositions" / "captions.html",
        out_dir / "index.html",
        out_dir / "hyperframes.json",
        *(out_dir / "assets" / "fonts" / name for name, _ in font_assets),
    ]
    for entry in prepared:
        scene = entry["scene"]
        planned_targets.append(out_dir / "compositions" / f"{scene['comp_id']}.html")
        if scene["type"] == "browser":
            for frame_index in range(len(entry["frames"])):
                planned_targets.append(
                    out_dir / "assets" / "media" / scene["id"] / f"frame-{frame_index:03d}.png")
    for target in planned_targets:
        if target.is_symlink():
            raise DemoThemeError("Refusing to write through a symlink")
        if target.exists() and not target.is_dir():
            info = target.stat()
            if (info.st_dev, info.st_ino) in protected_inodes:
                raise DemoThemeError("Output target aliases loaded evidence")
    # Prepare confined output directories and copy canonical fonts/media.
    out_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    compositions_dir = out_dir / "compositions"
    if compositions_dir.exists() and compositions_dir.is_symlink():
        raise DemoThemeError("Symlink output path rejected")
    compositions_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    _copy_font_assets(out_dir, protected_inodes=protected_inodes)
    hosts = []
    timeline = 0.0
    scene_starts = []
    scene_summaries = []
    title_start = timeline
    hosts.append({"id": "scene-title", "start": title_start, "duration": TERMINAL_DURATION, "track": 1, "kind": "graphics"})
    timeline += TERMINAL_DURATION
    hosts.append({"id": "scene-agenda", "start": round(timeline, 3), "duration": AGENDA_DURATION, "track": 1, "kind": "graphics"})
    timeline += AGENDA_DURATION
    scene_starts = []
    for entry in prepared:
        scene = entry["scene"]
        start = round(timeline, 3)
        scene_starts.append(start)
        hosts.append({"id": scene["comp_id"], "start": start, "duration": scene["duration"], "track": 1, "kind": "graphics"})
        timeline += scene["duration"]
    closing_start = round(timeline, 3)
    hosts.append({"id": "scene-closing", "start": closing_start, "duration": CLOSING_DURATION, "track": 1, "kind": "graphics"})
    timeline += CLOSING_DURATION
    total_duration = round(timeline, 3)
    hosts.append({"id": "captions", "start": 0.0, "duration": total_duration, "track": 2, "kind": "captions"})
    # Fix title/agenda/closing template script ids and write their files.
    _write_text(out_dir / "compositions" / "scene-title.html",
                _title_template("scene-title", resolved_theme, parsed), out_dir,
                protected_inodes=protected_inodes)
    _write_text(out_dir / "compositions" / "scene-agenda.html",
                _agenda_template("scene-agenda", resolved_theme, parsed), out_dir,
                protected_inodes=protected_inodes)
    _write_text(out_dir / "compositions" / "scene-closing.html",
                _closing_template("scene-closing", resolved_theme, parsed), out_dir,
                protected_inodes=protected_inodes)
    for position, entry in enumerate(prepared):
        scene = entry["scene"]
        record = entry["record"]
        synthetic = parsed["synthetic"]
        media_assets = []
        if scene["type"] == "terminal":
            window, script = _terminal_html(scene, record, synthetic)
        elif scene["type"] == "api":
            window, script = _api_html(scene, record, synthetic, [(e["scene"], e["record"]) for e in prepared if e["scene"]["type"] == "api"])
        elif scene["type"] == "browser":
            media_dir = out_dir / "assets" / "media" / scene["id"]
            asset_paths = []
            for frame_index, frame in enumerate(entry["frames"]):
                filename = f"frame-{frame_index:03d}.png"
                asset_paths.append(f"assets/media/{scene['id']}/{filename}")
                _write_bytes(media_dir / filename, frame["source"].read_bytes(), out_dir,
                             protected_inodes=protected_inodes)
                media_assets.append({"path": f"assets/media/{scene['id']}/{filename}",
                                     "sha256": frame["sha256"]})
            window, script = _browser_html(scene, record, synthetic, entry["frames"], asset_paths)
            entry["media_assets"] = media_assets
        else:
            window, script = _diff_html(scene, record, synthetic)
        frame_html = _scene_frame(entry["index"], len(prepared), scene, synthetic, window)
        template = _scene_template(scene["comp_id"], resolved_theme, frame_html, script, "", scene["duration"])
        _write_text(out_dir / "compositions" / f"{scene['comp_id']}.html", template, out_dir,
                    protected_inodes=protected_inodes)
        scene_summaries.append({
            "id": scene["id"], "type": scene["type"], "title": scene["title"],
            "start": scene_starts[position], "duration": scene["duration"],
            "beats": scene["beats"], "asset": scene["asset"],
            "composition": f"compositions/{scene['comp_id']}.html",
            **({"media": media_assets} if media_assets else {}),
        })
    _write_text(out_dir / "compositions" / "captions.html",
                _captions_template("captions", resolved_theme, parsed, scene_starts, total_duration),
                out_dir, protected_inodes=protected_inodes)
    _write_text(out_dir / "index.html", _index_html(resolved_theme, hosts, total_duration), out_dir,
                protected_inodes=protected_inodes)
    _write_text(out_dir / "hyperframes.json", json.dumps({
        "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
        "media": {"autoProxy": False},
    }, indent=2) + "\n", out_dir, protected_inodes=protected_inodes)
    return {
        "composition_dir": str(out_dir),
        "index": "index.html",
        "total_duration": total_duration,
        "theme": resolved_theme,
        "synthetic": parsed["synthetic"],
        "scenes": scene_summaries,
        "title": {"start": title_start, "duration": TERMINAL_DURATION},
        "agenda": {"start": round(title_start + TERMINAL_DURATION, 3), "duration": AGENDA_DURATION},
        "closing": {"start": closing_start, "duration": CLOSING_DURATION},
    }
