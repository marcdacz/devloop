"""Strict, layered local demo configuration."""
from __future__ import annotations

import copy
import math
from pathlib import Path
import sys
import tomllib

from .demo_theme import validate_theme


class ConfigError(ValueError):
    """Demo configuration is invalid or unsupported."""


DEFAULTS = {"width": 1920, "height": 1080, "fps": 30, "cache": True,
            "theme": {}, "theme_preset": "dark", "music": {"enabled": False, "path": None, "license": None, "volume": 0.2},
            "narration": {"enabled": False, "voice": None, "path": None, "volume": 1.0},
            "ducking": 0.5}


def _merge(target, source):
    if not isinstance(source, dict):
        raise ConfigError("Demo settings must be a table")
    for key, value in source.items():
        if key not in target:
            raise ConfigError("Unknown demo setting")
        if key in ("theme", "music", "narration"):
            if not isinstance(value, dict):
                raise ConfigError("Demo setting must be a table")
            if key == "theme":
                target[key].update(value)
            else:
                _merge(target[key], value)
        else:
            target[key] = value


def _local_file(root, value):
    if not isinstance(value, str) or not value:
        raise ConfigError("A local audio file is required")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise ConfigError("Audio path must remain in the artifact directory")
    current = root
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise ConfigError("Audio symlinks are unsupported")
    if not current.is_file() or not current.resolve().is_relative_to(root):
        raise ConfigError("Audio file is unavailable")
    return value


def resolve(project=None, task=None, *, artifact_root):
    result = copy.deepcopy(DEFAULTS)
    for path in (project, task):
        if path is not None:
            try:
                with open(path, "rb") as stream:
                    doc = tomllib.load(stream)
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
                raise ConfigError("Cannot read demo configuration") from None
            _merge(result, doc.get("demo", {}))
    for field in ("width", "height"):
        value = result[field]
        if isinstance(value, bool) or not isinstance(value, int) or value < 2 or value > 3840 or value % 2:
            raise ConfigError("Invalid output dimensions")
    if isinstance(result["fps"], bool) or not isinstance(result["fps"], int) or not 1 <= result["fps"] <= 60:
        raise ConfigError("Invalid output frame rate")
    if not isinstance(result["cache"], bool):
        raise ConfigError("Invalid cache setting")
    try:
        validate_theme(result["theme"], preset=result["theme_preset"])
    except ValueError:
        raise ConfigError("Invalid theme") from None
    for field in ("ducking",):
        value = result[field]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ConfigError("Invalid audio gain")
    root = Path(artifact_root).resolve()
    for name in ("music", "narration"):
        setting = result[name]
        if not isinstance(setting["enabled"], bool):
            raise ConfigError("Invalid audio setting")
        volume = setting["volume"]
        if isinstance(volume, bool) or not isinstance(volume, (int, float)) or not math.isfinite(volume) or not 0 <= volume <= 1:
            raise ConfigError("Invalid audio volume")
        if setting["path"] is not None:
            _local_file(root, setting["path"])
    music = result["music"]
    if music["enabled"] and (music["path"] is None or not isinstance(music["license"], str) or not music["license"].strip()):
        raise ConfigError("Music requires a licensed local file")
    narration = result["narration"]
    if narration["voice"] is not None and (not isinstance(narration["voice"], str) or not narration["voice"].strip()):
        raise ConfigError("Invalid narration voice")
    if narration["enabled"] and narration["path"] is None and sys.platform != "darwin":
        raise ConfigError("Native narration is unsupported on this platform")
    return result
