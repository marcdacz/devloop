import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from devloop.demo_cache import CacheError, scene_keys
from devloop.demo_capture import Capture
from devloop.git_snapshot import snapshot


class SceneKeyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        git("init", "-q")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        (self.root / ".gitignore").write_text(".devloop/\n")
        (self.root / "app.py").write_text("print('ok')\n")
        git("add", ".")
        git("commit", "-qm", "fixture")
        cap = Capture(self.root, synthetic=True, track_revision=True)
        for scene in ("a", "b"):
            path = cap.save(cap.command([sys.executable, "app.py"]), "task", scene)
            # Fixture output is inspected and known synthetic before attestation.
            record = json.loads(path.read_text())
            self.assertEqual(record["output"].strip(), "ok")
            review = {"decision": "approved", "reviewer": "fixture reviewer",
                      "capture_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "source_revision": record["source_revision"],
                      "policy_revision": record["policy_revision"]}
            path.with_suffix(".review.json").write_text(json.dumps(review))
        self.artifacts = self.root / ".devloop/task/demo"
        self.manifest = {"version": 1, "task_id": "task", "title": "Fixture",
                         "revision": snapshot(self.root), "synthetic": True,
                         "scenes": [{"id": s, "type": "terminal", "caption": "Result",
                                     "criteria": ["AC-1"], "asset": f"captures/{s}.json",
                                     "duration": 4} for s in ("a", "b")]}

    def keys(self, manifest):
        return scene_keys(manifest, workspace=self.root, artifact_root=self.artifacts)

    def test_caption_change_is_isolated_and_narration_is_not_visual(self):
        first = self.keys(self.manifest)
        changed = copy.deepcopy(self.manifest)
        changed["scenes"][1]["caption"] = "Updated result"
        second = self.keys(changed)
        self.assertEqual(first["a"], second["a"])
        self.assertNotEqual(first["b"], second["b"])
        changed["scenes"][1]["narration"] = "Speak this result"
        self.assertEqual(second, self.keys(changed))

    def test_source_change_blocks_cache(self):
        (self.root / "app.py").write_text("print('changed')\n")
        with self.assertRaises(CacheError):
            self.keys(self.manifest)

    def test_recapture_required_even_if_manifest_revision_is_updated(self):
        (self.root / "app.py").write_text("print('changed')\n")
        self.manifest["revision"] = snapshot(self.root)
        with self.assertRaises(CacheError):
            self.keys(self.manifest)

    def test_theme_change_invalidates_each_scene(self):
        first = self.keys(self.manifest)
        changed = scene_keys(self.manifest, workspace=self.root, artifact_root=self.artifacts,
                             theme={"violet": "#112233"})
        self.assertTrue(all(first[key] != changed[key] for key in first))

    def test_reserved_segment_keys_are_present_and_deterministic(self):
        first = self.keys(self.manifest)
        for name in ("title", "agenda", "closing"):
            self.assertIn(name, first)
        self.assertEqual(first, self.keys(copy.deepcopy(self.manifest)))
        self.assertEqual(first, self.keys(self.manifest))

    def test_unchanged_manifest_yields_identical_keys(self):
        first = self.keys(self.manifest)
        self.assertEqual(first, self.keys(self.manifest))
        self.assertTrue(all(isinstance(key, str) and len(key) == 64 for key in first.values()))

    def test_caption_change_updates_scene_and_agenda_only(self):
        first = self.keys(self.manifest)
        changed = copy.deepcopy(self.manifest)
        changed["scenes"][1]["caption"] = "Updated result"
        second = self.keys(changed)
        self.assertNotEqual(first["b"], second["b"])
        self.assertNotEqual(first["agenda"], second["agenda"])
        self.assertEqual(first["a"], second["a"])
        self.assertEqual(first["title"], second["title"])
        self.assertEqual(first["closing"], second["closing"])

    def test_agenda_tracks_scene_list_changes(self):
        first = self.keys(self.manifest)
        reordered = copy.deepcopy(self.manifest)
        reordered["scenes"].reverse()
        self.assertNotEqual(self.keys(reordered)["agenda"], first["agenda"])
        fewer = copy.deepcopy(self.manifest)
        fewer["scenes"] = fewer["scenes"][:1]
        reduced = self.keys(fewer)
        self.assertNotEqual(reduced["agenda"], first["agenda"])
        self.assertNotIn("b", reduced)

    def test_title_and_closing_changes_are_scoped(self):
        first = self.keys(self.manifest)
        changed_title = copy.deepcopy(self.manifest)
        changed_title["title"] = "Renamed fixture"
        second = self.keys(changed_title)
        self.assertNotEqual(first["title"], second["title"])
        self.assertEqual(first["agenda"], second["agenda"])
        self.assertEqual(first["closing"], second["closing"])
        changed_closing = copy.deepcopy(self.manifest)
        changed_closing["closing"] = "That is all for today"
        third = self.keys(changed_closing)
        self.assertNotEqual(first["closing"], third["closing"])
        self.assertEqual(first["title"], third["title"])
        self.assertEqual(first["agenda"], third["agenda"])

    def test_narration_change_does_not_change_any_key(self):
        first = self.keys(self.manifest)
        changed = copy.deepcopy(self.manifest)
        changed["scenes"][0]["narration"] = "Narrate this result"
        self.assertEqual(first, self.keys(changed))

    def test_theme_and_fps_changes_change_all_keys(self):
        first = self.keys(self.manifest)
        themed = scene_keys(self.manifest, workspace=self.root, artifact_root=self.artifacts,
                            theme={"violet": "#112233"})
        self.assertEqual(set(first), set(themed))
        self.assertTrue(all(first[key] != themed[key] for key in first))
        faster = scene_keys(self.manifest, workspace=self.root, artifact_root=self.artifacts, fps=24)
        self.assertEqual(set(first), set(faster))
        self.assertTrue(all(first[key] != faster[key] for key in first))

    def test_missing_or_stale_privacy_review_blocks(self):
        review = self.artifacts / "captures/a.review.json"
        review.unlink()
        with self.assertRaises(CacheError):
            self.keys(self.manifest)
        review.write_text("{}")
        with self.assertRaises(CacheError):
            self.keys(self.manifest)
