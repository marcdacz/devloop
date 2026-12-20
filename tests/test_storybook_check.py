import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHECK_BUILD = REPO_ROOT / "storybook" / "check_build.py"
FIXTURE_MANIFEST = REPO_ROOT / "storybook" / "fixtures" / "manifest.json"

EXPECTED_STORY_IDS = [
    "demo-scenes-title--result",
    "demo-scenes-agenda--result",
    "demo-scenes-terminal--input",
    "demo-scenes-terminal--result",
    "demo-scenes-terminal-long-output--overview",
    "demo-scenes-terminal-long-output--focus",
    "demo-scenes-api--input",
    "demo-scenes-api--result",
    "demo-scenes-api-long-body--overview",
    "demo-scenes-api-long-body--focus",
    "demo-scenes-browser--input",
    "demo-scenes-browser--action",
    "demo-scenes-browser--result",
    "demo-scenes-diff--before",
    "demo-scenes-diff--after",
    "demo-scenes-closing--result",
]
FORBIDDEN_STORY_IDS = ("demo-scenes-terminal--action", "demo-scenes-api--action")
THEMES = ("dark", "light")


class StorybookCheckBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name).resolve()
        self.manifest = json.loads(FIXTURE_MANIFEST.read_text(encoding="utf-8"))
        self.scene_ids = [scene["id"] for scene in self.manifest["scenes"]]

    def build_valid_build(self, name=None):
        """Create a minimal valid Storybook build and return its directory."""
        if name is None:
            self.build_count = getattr(self, "build_count", 0) + 1
            name = f"valid-{self.build_count}"
        root = self.workspace / name
        root.mkdir(parents=True)
        index = {"entries": {story_id: {"type": "story"} for story_id in EXPECTED_STORY_IDS}}
        (root / "index.json").write_text(json.dumps(index), encoding="utf-8")
        for theme in THEMES:
            theme_dir = root / "demo-fixture" / theme
            (theme_dir / "compositions").mkdir(parents=True)
            metadata = {"scenes": []}
            for scene_id in self.scene_ids:
                composition = f"compositions/scene-{scene_id}.html"
                (theme_dir / composition).write_text(f"<html>{scene_id}</html>", encoding="utf-8")
                metadata["scenes"].append({"id": scene_id, "composition": composition})
            (theme_dir / "scene-metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        return root

    def copy_build(self, source, name):
        target = self.workspace / name
        shutil.copytree(source, target)
        return target

    def run_checker(self, root):
        index_path = root / "index.json"
        return subprocess.run(
            [sys.executable, str(CHECK_BUILD), str(index_path)],
            cwd=self.workspace, capture_output=True, text=True,
        )

    def read_index(self, root):
        return json.loads((root / "index.json").read_text(encoding="utf-8"))

    def write_index(self, root, index):
        (root / "index.json").write_text(json.dumps(index), encoding="utf-8")

    def test_valid_build_passes(self):
        root = self.build_valid_build()
        result = self.run_checker(root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("OK:"), result.stdout)
        self.assertNotIn("FAIL:", result.stdout + result.stderr)

    def assert_fails(self, root):
        result = self.run_checker(root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FAIL:", result.stderr)

    def test_missing_index_file_fails(self):
        root = self.build_valid_build()
        (root / "index.json").unlink()
        self.assert_fails(root)

    def test_forbidden_stories_fail(self):
        for forbidden in FORBIDDEN_STORY_IDS:
            with self.subTest(forbidden=forbidden):
                root = self.copy_build(self.build_valid_build(), f"forbidden-{forbidden}")
                index = self.read_index(root)
                index["entries"][forbidden] = {"type": "story"}
                self.write_index(root, index)
                self.assert_fails(root)

    def test_missing_expected_story_fails(self):
        root = self.build_valid_build()
        index = self.read_index(root)
        del index["entries"]["demo-scenes-diff--after"]
        self.write_index(root, index)
        self.assert_fails(root)

    def test_unexpected_story_fails(self):
        root = self.build_valid_build()
        index = self.read_index(root)
        index["entries"]["demo-scenes-extra--result"] = {"type": "story"}
        self.write_index(root, index)
        self.assert_fails(root)

    def test_expected_story_with_non_story_type_fails(self):
        root = self.build_valid_build()
        index = self.read_index(root)
        index["entries"]["demo-scenes-title--result"] = {"type": "docs"}
        self.write_index(root, index)
        self.assert_fails(root)

    def test_missing_theme_metadata_fails(self):
        for theme in THEMES:
            with self.subTest(theme=theme):
                root = self.copy_build(self.build_valid_build(), f"no-metadata-{theme}")
                (root / "demo-fixture" / theme / "scene-metadata.json").unlink()
                self.assert_fails(root)

    def test_metadata_missing_manifest_scene_fails(self):
        for theme in THEMES:
            with self.subTest(theme=theme):
                root = self.copy_build(self.build_valid_build(), f"metadata-gap-{theme}")
                metadata_path = root / "demo-fixture" / theme / "scene-metadata.json"
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                metadata["scenes"] = [scene for scene in metadata["scenes"]
                                      if scene["id"] != self.scene_ids[0]]
                metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
                self.assert_fails(root)

    def test_missing_composition_file_fails(self):
        for theme in THEMES:
            with self.subTest(theme=theme):
                root = self.copy_build(self.build_valid_build(), f"no-composition-{theme}")
                scene_id = self.scene_ids[0]
                (root / "demo-fixture" / theme / "compositions" / f"scene-{scene_id}.html").unlink()
                self.assert_fails(root)


if __name__ == "__main__":
    unittest.main()
