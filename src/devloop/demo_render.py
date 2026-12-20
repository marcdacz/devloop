"""Local HyperFrames scene rendering and verified MP4 assembly."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .demo_audio import AudioError, build_audio_filter, build_audio_plan
from .demo_cache import CacheError, scene_keys
from .demo_theme import DemoThemeError, build_composition


class RenderError(RuntimeError):
    """A local renderer or media inspection failed."""


def _run(args, env):
    try:
        return subprocess.run(args, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=900, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        raise RenderError("Local media tool failed") from None


def _probe(path, env, expected_duration=None, *, width=1920, height=1080, fps=30, expected_audio=None):
    try:
        data = json.loads(_run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                                "-of", "json", str(path)], env))
        streams = [s for s in data["streams"] if s.get("codec_type") == "video"]
        audio_streams = [s for s in data["streams"] if s.get("codec_type") == "audio"]
        if (len(streams) != 1 or streams[0].get("codec_name") != "h264"
                or streams[0].get("width") != width or streams[0].get("height") != height
                or float(data["format"]["duration"]) <= 0
                or streams[0].get("avg_frame_rate") != f"{fps}/1"):
            raise RenderError("Invalid rendered media")
        if expected_audio is True and (len(audio_streams) != 1
                                       or audio_streams[0].get("codec_name") != "aac"):
            raise RenderError("Invalid rendered media")
        if expected_audio is False and audio_streams:
            raise RenderError("Invalid rendered media")
        if expected_duration is not None and abs(float(data["format"]["duration"]) - expected_duration) > max(0.15, 1 / fps + 0.02):
            raise RenderError("Rendered media duration mismatch")
        _run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"], env)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise RenderError("Invalid rendered media") from None


def _private_dir(root, name):
    path = root / name
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise CacheError("Unsafe render directory")
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def render(manifest, *, workspace, artifact_root, output, config=None):
    """Render reviewed scenes locally; output must be a new artifact path."""
    root = Path(artifact_root)
    if root.is_symlink() or not root.is_dir():
        raise CacheError("Unsafe artifact root")
    root = root.resolve()
    target = Path(output)
    if not target.is_absolute():
        target = root / target
    try:
        relative = target.relative_to(root)
    except ValueError:
        raise CacheError("Output must remain inside artifact directory") from None
    if len(relative.parts) != 1 or target.suffix.lower() != ".mp4" or target.exists() or target.is_symlink():
        raise CacheError("Output must be a new MP4 in the artifact directory")
    from .demo_config import DEFAULTS
    import copy
    config = copy.deepcopy(DEFAULTS) if config is None else config
    fps = config["fps"]
    theme = config["theme"]
    preset = config["theme_preset"]
    keys = scene_keys(manifest, workspace=workspace, artifact_root=root, theme=theme, fps=fps, preset=preset)
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "PLAYWRIGHT_BROWSERS_PATH", "HYPERFRAMES_FFMPEG_PATH", "HYPERFRAMES_FFPROBE_PATH") if k in os.environ}
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    if not all(shutil.which(name, path=env.get("PATH")) for name in ("hyperframes", "ffmpeg", "ffprobe")):
        raise RenderError("Required local media tool is missing")
    tool_identity = hashlib.sha256(b"\0".join(
        _run([tool, flag], env).splitlines()[0]
        for tool, flag in (("hyperframes", "--version"), ("ffmpeg", "-version")))).hexdigest()
    keys = {name: hashlib.sha256((key + tool_identity).encode()).hexdigest()
            for name, key in keys.items()}
    cache = _private_dir(root, "scene-cache")
    runs = _private_dir(root, "render-runs")
    run = Path(tempfile.mkdtemp(prefix="run-", dir=runs))
    composition = run / "composition"
    try:
        built = build_composition(manifest, artifact_root=root, output_dir=composition, theme=theme, preset=preset)
        parts = []
        statuses = []
        scene_ids = {scene["id"] for scene in built["scenes"]}
        groups = [("title", built["title"]), ("agenda", built["agenda"])]
        groups.extend((scene["id"], scene) for scene in built["scenes"])
        groups.append(("closing", built["closing"]))
        for index, (name, timing) in enumerate(groups):
            scene_key = keys.get(name)
            key = scene_key if config["cache"] else None
            segment = cache / (key + ".mp4") if key else run / f"segment-{index}.mp4"
            digest_path = cache / (key + ".sha256") if key else None
            hit = False
            if key and not segment.is_symlink() and not digest_path.is_symlink() and segment.is_file() and digest_path.is_file():
                expected = digest_path.read_text(encoding="ascii").strip()
                if expected == hashlib.sha256(segment.read_bytes()).hexdigest():
                    try:
                        _probe(segment, env, timing["duration"], fps=fps)
                        hit = True
                    except RenderError:
                        pass
            if not hit:
                fresh = run / f"segment-{index}.mp4"
                _run(["hyperframes", "render", str(composition), "-o", str(fresh),
                      "--fps", str(fps), "--quality", "draft", "--no-wait",
                      "--start", str(timing["start"]), "--end", str(timing["start"] + timing["duration"])], env)
                _probe(fresh, env, timing["duration"], fps=fps)
                if key:
                    if segment.is_symlink() or digest_path.is_symlink():
                        raise CacheError("Unsafe cache target")
                    os.replace(fresh, segment)
                    fresh_digest = run / f"digest-{index}.txt"
                    fresh_digest.write_text(hashlib.sha256(segment.read_bytes()).hexdigest() + "\n", encoding="ascii")
                    os.replace(fresh_digest, digest_path)
                else:
                    segment = fresh
            parts.append(segment)
            if scene_key and name in scene_ids:
                statuses.append({"id": name, "cache": ("hit" if hit else "miss") if key else "disabled"})
        narration_by_id = {}
        for raw in (manifest.get("scenes") if isinstance(manifest, dict) else None) or []:
            if isinstance(raw, dict) and isinstance(raw.get("id"), str):
                narration_by_id[raw["id"]] = raw.get("narration")
        audio_scenes = [{"id": scene["id"], "start": scene["start"],
                         "duration": scene["duration"], "narration": narration_by_id.get(scene["id"])}
                        for scene in built["scenes"]]
        tracks = build_audio_plan(config, scenes=audio_scenes, total_duration=built["total_duration"],
                                  artifact_root=root, temp_dir=run, env=env)
        args = ["ffmpeg", "-v", "error"]
        for part in parts:
            args += ["-i", str(part)]
        for track in tracks:
            if track.get("loop"):
                args += ["-stream_loop", "-1"]
            args += ["-i", str(track["path"])]
        video_label = "outv" if tracks else "out"
        filters = ("".join(f"[{i}:v:0]" for i in range(len(parts)))
                   + f"concat=n={len(parts)}:v=1:a=0,scale={config['width']}:{config['height']}[{video_label}]")
        audio_filter = build_audio_filter(tracks, base_index=len(parts),
                                          total_duration=built["total_duration"], ducking=config["ducking"])
        if audio_filter is not None:
            filters += ";" + audio_filter
        temp_output = run / "assembled.mp4"
        args += ["-filter_complex", filters, "-map", f"[{video_label}]"]
        if audio_filter is not None:
            args += ["-map", "[outa]", "-c:a", "aac", "-b:a", "192k"]
        _run(args + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(temp_output)], env)
        _probe(temp_output, env, built["total_duration"], width=config["width"], height=config["height"],
               fps=fps, expected_audio=bool(tracks))
        current_keys = scene_keys(manifest, workspace=workspace, artifact_root=root, theme=theme, fps=fps, preset=preset)
        current_keys = {name: hashlib.sha256((key + tool_identity).encode()).hexdigest()
                        for name, key in current_keys.items()}
        if current_keys != keys:
            raise CacheError("Evidence changed during render")
        os.link(temp_output, target)
        result = {"status": "ok", "output": target.name, "scenes": statuses, "media_verified": True}
        result_path = run / "result.json"
        result["result"] = str(result_path.relative_to(root))
        result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result
    except (DemoThemeError, OSError, ValueError) as exc:
        if isinstance(exc, (CacheError, AudioError)):
            raise
        raise RenderError("Composition or media output failed") from None
