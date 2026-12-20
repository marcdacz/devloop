"""Optional music and narration audio for verified demo MP4 assembly.

Stdlib only. Planning and filter-graph construction are pure and testable;
external tools (say, ffprobe) are isolated behind small helpers. Narration
text is never logged or included in error messages.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

NARRATION_TOLERANCE = 0.15
MUSIC_FADE_IN = 0.8
MUSIC_FADE_OUT = 1.5


class AudioError(ValueError):
    """Audio input is invalid or unsupported."""


def _num(value):
    """Return a sanitized, deterministic decimal for ffmpeg expressions."""
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise AudioError("Invalid audio gain or timing")
    return format(value, ".6f")


def _confined_audio_file(root, value):
    """Resolve a relative audio path confined to the artifact root."""
    if not isinstance(value, str) or not value:
        raise AudioError("A local audio file is required")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise AudioError("Audio path must remain in the artifact directory")
    current = root
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise AudioError("Audio symlinks are unsupported")
    resolved = root / path
    if not resolved.is_file() or not resolved.resolve().is_relative_to(root):
        raise AudioError("Audio file is unavailable")
    return resolved


def probe_audio_duration(path, env):
    """Measure an audio file's duration with ffprobe; fail closed."""
    path = Path(path)
    if not path.is_file():
        raise AudioError("Narration audio is missing or empty")
    try:
        data = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "json", str(path)],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=120, check=True).stdout)
        duration = float(data["format"]["duration"])
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError):
        raise AudioError("Narration audio is missing or empty") from None
    if not math.isfinite(duration) or duration <= 0:
        raise AudioError("Narration audio is missing or empty")
    return duration


def plan_music(config, artifact_root):
    """Return the music track plan, or None when music is disabled."""
    setting = config["music"]
    if not setting["enabled"]:
        return None
    path = _confined_audio_file(Path(artifact_root), setting["path"])
    return {"kind": "music", "path": path, "gain": float(setting["volume"]),
            "loop": True, "intervals": []}


def plan_supplied_narration(config, total_duration, artifact_root, env):
    """Return a supplied-narration track plan, or None when disabled/absent."""
    setting = config["narration"]
    if not setting["enabled"] or setting["path"] is None:
        return None
    path = _confined_audio_file(Path(artifact_root), setting["path"])
    duration = probe_audio_duration(path, env)
    return {"kind": "narration", "path": path, "gain": float(setting["volume"]),
            "loop": False, "start": 0.0,
            "end": min(float(total_duration), duration)}


def synthesize_narrations(scenes, *, voice, volume, temp_dir, env):
    """Synthesize per-scene narration with macOS say; return track plans."""
    if sys.platform != "darwin":
        raise AudioError("Native narration is unsupported on this platform")
    say = shutil.which("say", path=(env or {}).get("PATH"))
    if say is None:
        fallback = Path("/usr/bin/say")
        say = str(fallback) if fallback.is_file() else None
    if say is None:
        raise AudioError("Narration synthesis tool is unavailable")
    narrated = [(position, scene) for position, scene in enumerate(scenes)
                if isinstance(scene.get("narration"), str) and scene["narration"].strip()]
    if not narrated:
        raise AudioError("Narration is enabled but no scene has narration text")
    tracks = []
    for position, scene in narrated:
        output = Path(temp_dir) / f"narration-{position}.aiff"
        args = [say]
        if voice is not None:
            args += ["-v", str(voice)]
        args += ["-o", str(output), scene["narration"]]
        try:
            subprocess.run(args, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=300, check=True)
        except (OSError, subprocess.SubprocessError):
            raise AudioError("Narration synthesis failed") from None
        duration = probe_audio_duration(output, env)
        if duration > float(scene["duration"]) + NARRATION_TOLERANCE:
            raise AudioError("Narration audio exceeds its scene duration")
        start = float(scene["start"])
        tracks.append({"kind": "narration", "path": output, "gain": float(volume),
                       "loop": False, "start": start, "end": start + duration})
    return tracks


def build_audio_plan(config, *, scenes, total_duration, artifact_root, temp_dir, env):
    """Return ordered audio tracks (music first) for final assembly."""
    if not config["music"]["enabled"] and not config["narration"]["enabled"]:
        return []
    root = Path(artifact_root)
    tracks = []
    music = plan_music(config, root)
    if music is not None:
        tracks.append(music)
    if config["narration"]["enabled"]:
        if config["narration"]["path"] is not None:
            tracks.append(plan_supplied_narration(config, total_duration, root, env))
        else:
            tracks.extend(synthesize_narrations(
                scenes, voice=config["narration"]["voice"],
                volume=config["narration"]["volume"], temp_dir=temp_dir, env=env))
    if music is not None and len(tracks) > 1:
        music["intervals"] = [(track["start"], track["end"]) for track in tracks[1:]]
    return tracks


def _delay_millis(track):
    """Validate a track start and return its integer-millisecond adelay delay."""
    try:
        start = float(track.get("start", 0.0))
    except (TypeError, ValueError):
        raise AudioError("Invalid narration timing") from None
    if not math.isfinite(start) or start < 0:
        raise AudioError("Invalid narration timing")
    return int(round(start * 1000))


def _ducking_expression(gain, ducking, intervals):
    """Music gain expression: ducked during narration intervals, else base."""
    duck = min(1.0, max(0.0, float(ducking)))
    expression = _num(gain)
    for start, end in sorted(intervals, reverse=True):
        expression = (f"if(between(t,{_num(start)},{_num(end)}),"
                      f"{_num(gain * duck)},{expression})")
    return expression


def build_audio_filter(tracks, *, base_index, total_duration, ducking):
    """Return an ffmpeg filter graph fragment mixing tracks into [outa].

    Every track is trimmed (or looped) to the video duration; narration starting
    later than t=0 is delayed with adelay to its scene start, then padded with
    silence so amix always spans the full duration. Music is the first input so
    amix duration=first defines the final length.
    """
    if not tracks:
        return None
    total = _num(total_duration)
    total_seconds = float(total)
    stages = []
    labels = []
    for offset, track in enumerate(tracks):
        source = f"[{base_index + offset}:a:0]"
        if not track.get("loop"):
            delay_ms = _delay_millis(track)
            if delay_ms > 0:
                source += f"adelay={delay_ms}:all=1,"
        chain = source + f"atrim=start=0:end={total},asetpts=PTS-STARTPTS"
        if not track.get("loop"):
            chain += f",apad=whole_dur={total}"
        if track["kind"] == "music" and track.get("intervals"):
            expression = _ducking_expression(track["gain"], ducking, track["intervals"])
            chain += f",volume=volume='{expression}':eval=frame"
        else:
            chain += f",volume={_num(track['gain'])}"
        if track["kind"] == "music":
            fade_in = min(MUSIC_FADE_IN, total_seconds / 4)
            fade_out = min(MUSIC_FADE_OUT, total_seconds / 4)
            chain += (f",afade=t=in:st=0:d={_num(fade_in)},"
                      f"afade=t=out:st={_num(total_seconds - fade_out)}:d={_num(fade_out)}")
        label = f"track{offset}"
        stages.append(chain + f"[{label}]")
        labels.append(f"[{label}]")
    if len(labels) == 1:
        stages.append(f"{labels[0]}anull[outa]")
    else:
        stages.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[outa]")
    return ";".join(stages)
