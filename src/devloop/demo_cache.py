"""Fail-closed visual cache identity for already captured demo evidence."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from . import demo_theme
from .git_snapshot import snapshot


class CacheError(ValueError):
    """Evidence or visual inputs cannot safely be cached."""


def scene_keys(manifest, *, workspace, artifact_root, theme=None, fps=30, preset="dark"):
    """Return independent scene identities after checking source provenance.

    Identity is only a cache key, not proof a cached media file is intact or
    playable. Callers must separately validate cached files and final media.
    """
    root = Path(artifact_root)
    if root.is_symlink() or not root.is_dir():
        raise CacheError("Unsafe artifact root")
    root = root.resolve()
    try:
        revision = snapshot(workspace)
        policy = demo_theme._load_policy(root)
        parsed = demo_theme._validate_manifest(manifest, policy)
        if parsed["revision"] != revision:
            raise CacheError("Manifest source revision is stale")
        resolved_theme = demo_theme.validate_theme(theme, preset=preset)
        if isinstance(fps, bool) or not isinstance(fps, int) or not 1 <= fps <= 240:
            raise CacheError("Invalid frame rate")
        renderer = hashlib.sha256(Path(demo_theme.__file__).read_bytes()).hexdigest()
        fonts = {name: hashlib.sha256(path.read_bytes()).hexdigest()
                 for name, path in demo_theme._font_assets()}
        result = {}
        for position, scene in enumerate(parsed["scenes"], 1):
            capture_path, record = demo_theme._load_capture(root, scene["asset"])
            if record.get("source_revision") != revision:
                raise CacheError("Capture source revision is stale or missing")
            if record.get("policy_revision") != policy.revision or record.get("type") != scene["type"]:
                raise CacheError("Capture policy or type mismatch")
            capture_hash = hashlib.sha256(capture_path.read_bytes()).hexdigest()
            review_path = capture_path.with_suffix(".review.json")
            if review_path.is_symlink() or not review_path.is_file() or review_path.stat().st_size > 4096:
                raise CacheError("Privacy review attestation is missing")
            review = json.loads(review_path.read_text(encoding="utf-8"))
            if (not isinstance(review, dict) or set(review) != {"decision", "reviewer", "capture_sha256", "source_revision", "policy_revision"}
                    or review["decision"] != "approved"
                    or not isinstance(review["reviewer"], str) or not review["reviewer"].strip()
                    or len(review["reviewer"]) > 120
                    or review["capture_sha256"] != capture_hash
                    or review["source_revision"] != revision
                    or review["policy_revision"] != policy.revision):
                raise CacheError("Privacy review attestation is invalid or stale")
            inputs = {"capture": capture_hash}
            if scene["type"] == "browser":
                frames, _ = demo_theme._browser_frames(scene, record, root, capture_path)
                inputs["frames"] = [frame["sha256"] for frame in frames]
            value = {"format": 1, "source": revision, "policy": policy.revision,
                     "scene": {k: v for k, v in scene.items() if k != "narration"},
                     "synthetic": parsed["synthetic"], "position": position, "scene_count": len(parsed["scenes"]),
                     "theme": resolved_theme, "fps": fps, "renderer": renderer,
                     "fonts": fonts, "inputs": inputs}
            encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                                 allow_nan=False).encode()
            result[scene["id"]] = hashlib.sha256(encoded).hexdigest()

        def segment_digest(value):
            encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
                                 allow_nan=False).encode()
            return hashlib.sha256(encoded).hexdigest()

        # Reserved segment ids cannot be manifest scene ids (validated elsewhere),
        # so these keys never collide with per-scene keys.
        common = {"format": 1, "source": revision, "policy": policy.revision,
                  "synthetic": parsed["synthetic"], "theme": resolved_theme,
                  "fps": fps, "renderer": renderer, "fonts": fonts}
        result["title"] = segment_digest({**common, "segment": "title",
                                          "title": parsed["title"],
                                          "repo_name": parsed["repo_name"]})
        result["agenda"] = segment_digest({
            **common, "segment": "agenda", "scene_count": len(parsed["scenes"]),
            "scenes": [{"id": scene["id"], "title": scene["title"],
                        "type": scene["type"], "caption": scene["caption"]}
                       for scene in parsed["scenes"]]})
        result["closing"] = segment_digest({**common, "segment": "closing",
                                            "closing": parsed["closing"]})
        return result
    except CacheError:
        raise
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        raise CacheError("Invalid scene cache inputs") from exc
