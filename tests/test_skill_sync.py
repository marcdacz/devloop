import importlib.util
from pathlib import Path
import tempfile
import unittest
from devloop.skills import NAMES

spec = importlib.util.spec_from_file_location('sync_skills', Path(__file__).resolve().parents[1] / 'scripts/sync_skills.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SkillSyncTests(unittest.TestCase):
    def fixture(self, root):
        for name in NAMES:
            source = root / 'skills' / name
            source.mkdir(parents=True)
            (source / 'SKILL.md').write_text('canonical')

    def test_live_edits_from_both_paths_and_package_refresh(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            self.fixture(root)
            local = root / 'local'
            module.sync(root, local)
            (root / 'skills/devloop-demo/SKILL.md').write_text('repo edit')
            self.assertEqual((local / 'devloop-demo/SKILL.md').read_text(), 'repo edit')
            (local / 'devloop-demo/SKILL.md').write_text('local edit')
            module.sync(root, local)
            self.assertEqual((root / 'skills/devloop-demo/SKILL.md').read_text(), 'local edit')
            self.assertEqual((root / 'src/devloop/skill_assets/devloop-demo/SKILL.md').read_text(), 'local edit')

    def test_existing_customization_blocks_all_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            self.fixture(root)
            local = root / 'local'
            conflict = local / NAMES[-1]
            conflict.mkdir(parents=True)
            (conflict / 'SKILL.md').write_text('custom')
            with self.assertRaises(ValueError):
                module.sync(root, local)
            self.assertFalse((root / 'src').exists())
            self.assertFalse((local / NAMES[0]).exists())
            self.assertEqual((conflict / 'SKILL.md').read_text(), 'custom')

    def test_unrelated_link_and_packaged_symlink_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            self.fixture(root)
            local = root / 'local'
            local.mkdir()
            other = root / 'other'
            other.mkdir()
            (local / NAMES[0]).symlink_to(other)
            with self.assertRaises(ValueError):
                module.sync(root, local)
            (local / NAMES[0]).unlink()
            packaged = root / 'src/devloop/skill_assets'
            packaged.mkdir(parents=True)
            (packaged / NAMES[0]).symlink_to(other)
            with self.assertRaises(ValueError):
                module.sync(root, local)
            self.assertEqual(list(other.iterdir()), [])

    def test_removed_source_files_are_not_silently_retained(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            self.fixture(root)
            module.sync(root)
            extra = root / 'src/devloop/skill_assets/devloop-demo/old.md'
            extra.write_text('old')
            with self.assertRaises(ValueError):
                module.sync(root)
            self.assertEqual(extra.read_text(), 'old')
