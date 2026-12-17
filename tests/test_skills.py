import tempfile
import unittest
from pathlib import Path
from devloop.skills import NAMES, assets, install, instruction, version

class SkillTests(unittest.TestCase):
    def test_package_mirrors_canonical(self):
        root = Path(__file__).resolve().parents[1] / "skills"
        for name in NAMES:
            expected = {str(p.relative_to(root/name)): p.read_bytes()
                        for p in (root/name).rglob("*")
                        if p.is_file() and p.suffix in (".md", ".yaml")}
            self.assertEqual(assets(name), expected)

    def test_install_idempotent_and_references(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first = install(root)
            self.assertEqual(first, install(root))
            self.assertTrue((root/".agents/skills/devloop-demo/references/demoignore.md").is_file())

    def test_conflict_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            p = root/".agents/skills/devloop-plan/SKILL.md"
            p.parent.mkdir(parents=True)
            p.write_text("custom")
            with self.assertRaises(ValueError):
                install(root)
            self.assertEqual(p.read_text(), "custom")

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as other:
            root = Path(temp)
            (root/".agents").symlink_to(other, target_is_directory=True)
            with self.assertRaises(ValueError):
                install(root)
            self.assertEqual(list(Path(other).iterdir()), [])

    def test_roles_and_version(self):
        self.assertEqual(instruction("implementer"), instruction("fallback"))
        self.assertIn("acceptance criteria", instruction("planner"))
        self.assertEqual(len(version("devloop-plan")), 64)
        self.assertNotEqual(version("devloop-plan"), version("devloop-review"))

    def test_unknown_skill(self):
        with self.assertRaises(ValueError):
            assets("../bad")

    def test_retro_installs_with_ui_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = install(root)
            relative = ".agents/skills/devloop-retro/agents/openai.yaml"
            self.assertIn(relative, paths)
            self.assertEqual((root/relative).read_bytes(), assets("devloop-retro")["agents/openai.yaml"])
            self.assertTrue((root/".agents/skills/devloop-retro/SKILL.md").is_file())
            self.assertFalse((root/".agents/skills/chat-retrospective").exists())

    def test_ticket_installs_for_runtime_discovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            install(root)
            self.assertTrue((root/".agents/skills/devloop-ticket/SKILL.md").is_file())
            self.assertTrue((root/".agents/skills/devloop-ticket/references/project-config.md").is_file())
