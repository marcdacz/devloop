import tempfile
import unittest
from pathlib import Path
from devloop.tickets import resolve


class TicketTests(unittest.TestCase):
    def fixture(self, folder):
        root = Path(folder)
        tasks = root / "notes"
        tasks.mkdir()
        (tasks / "workflow.md").write_text("Rules")
        (tasks / "feature.md").write_text("---\nid: EX-01\nstatus: in-progress\n---\nFeature")
        (tasks / "prerequisite.md").write_text("---\nid: EX-01-T01\nstatus: done\n---\nEvidence")
        (tasks / "task.md").write_text("---\nid: EX-01-T02\nstatus: proposed\ndepends_on: [EX-01-T01]\n---\nTask")
        config = root / "project.toml"
        config.write_text(f'[project]\nrepository = "{root}"\ntasks_root = "{tasks}"\nworkflow = "{tasks}/workflow.md"\n')
        return config, tasks

    def test_exact_lookup_is_read_only_and_does_not_promote_status(self):
        with tempfile.TemporaryDirectory() as folder:
            config, tasks = self.fixture(folder)
            before = {str(p): p.read_bytes() for p in tasks.rglob("*") if p.is_file()}
            result = resolve(config, "ex-01-t02")
            self.assertEqual(result["task"]["metadata"]["status"], "proposed")
            self.assertTrue(result["dependencies"][0]["complete"])
            self.assertFalse(result["feature_implementation_authorized"])
            self.assertFalse(Path(result["artifact_directory"]).exists())
            self.assertEqual(before, {str(p): p.read_bytes() for p in tasks.rglob("*") if p.is_file()})
            with self.assertRaisesRegex(ValueError, "Unknown"):
                resolve(config, "EX-01-T0")

    def test_duplicates_missing_dependencies_and_invalid_shapes_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            config, tasks = self.fixture(folder)
            duplicate = tasks / "duplicate.md"
            duplicate.write_text((tasks / "task.md").read_text())
            with self.assertRaisesRegex(ValueError, "duplicate"):
                resolve(config, "EX-01-T02")
            duplicate.unlink()
            (tasks / "prerequisite.md").unlink()
            with self.assertRaisesRegex(ValueError, "Missing dependency"):
                resolve(config, "EX-01-T02")
            (tasks / "task.md").write_text("---\nid: EX-01-T02\ndepends_on:\n  - EX-01-T01\n---\n")
            with self.assertRaisesRegex(ValueError, "inline list"):
                resolve(config, "EX-01-T02")

    def test_path_escape_and_incomplete_prerequisite(self):
        with tempfile.TemporaryDirectory() as folder:
            config, tasks = self.fixture(folder)
            (tasks / "prerequisite.md").write_text("---\nid: EX-01-T01\nstatus: in-review\n---\n")
            self.assertEqual(resolve(config, "EX-01-T02")["incomplete_dependencies"], ["EX-01-T01"])
            with self.assertRaisesRegex(ValueError, "Invalid ticket"):
                resolve(config, "../../task")
            config.write_text(config.read_text() + 'artifact_subdir = "../../escape"\n')
            with self.assertRaisesRegex(ValueError, "artifact_subdir"):
                resolve(config, "EX-01-T02")

    def test_external_markdown_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as other:
            config, tasks = self.fixture(folder)
            outside = Path(other) / "outside.md"
            outside.write_text("private")
            (tasks / "outside.md").symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "symlink escapes"):
                resolve(config, "EX-01-T02")
