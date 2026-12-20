import tempfile
import unittest
from pathlib import Path
from devloop.skills import NAMES, assets, install, instruction, names, version

ROOT = Path(__file__).resolve().parents[1]


class SkillTests(unittest.TestCase):
    def test_canonical_assets_include_complete_skill_directories(self):
        canonical = ROOT / "skills"
        expected_names = tuple(sorted(
            path.name for path in canonical.iterdir()
            if path.is_dir() and (path / "SKILL.md").is_file()
        ))
        self.assertEqual(names(), expected_names)
        self.assertEqual(tuple(NAMES), expected_names)
        for name in expected_names:
            expected = {
                path.relative_to(canonical / name).as_posix(): path.read_bytes()
                for path in (canonical / name).rglob("*")
                if path.is_file()
            }
            self.assertEqual(assets(name), expected)
            self.assertIn("SKILL.md", expected)

    def test_complete_assets_present_and_modes_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            first = install(root)
            self.assertEqual(first, install(root))
            expected = {
                "devloop-demo/references/demoignore.md",
                "devloop-plan/references/backend-spike.md",
                "devloop-plan/scripts/probe-webkit-image-decode.swift",
                "devloop-plan/templates/contract-proposal.md",
                "devloop-retro/agents/openai.yaml",
                "devloop-ticket/references/project-config.md",
                "devloop-validate/scripts/wkwebview_format_probe.swift",
            }
            for relative in expected:
                path = root / ".agents/skills" / relative
                self.assertTrue(path.is_file(), relative)
                source = ROOT / "skills" / relative
                self.assertEqual(path.read_bytes(), source.read_bytes())
                self.assertEqual(path.stat().st_mode & 0o777,
                                 source.stat().st_mode & 0o777)

    def test_conflict_preserved_and_no_partial_install(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            p = root / ".agents/skills/devloop-validate/SKILL.md"
            p.parent.mkdir(parents=True)
            p.write_text("custom")
            with self.assertRaises(ValueError) as caught:
                install(root)
            self.assertIn("Existing skill differs", str(caught.exception))
            self.assertEqual(p.read_text(), "custom")
            self.assertFalse((root / ".agents/skills/devloop-demo").exists())
            self.assertFalse((root / ".agents/skills/devloop-ticket").exists())

    def test_extra_custom_asset_rejected_and_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            install(root)
            extra = root / ".agents/skills/devloop-plan/custom-notes.md"
            extra.write_text("keep")
            with self.assertRaises(ValueError):
                install(root)
            self.assertEqual(extra.read_text(), "keep")

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as other:
            root = Path(temp).resolve()
            outside = Path(other).resolve()
            (root / ".agents").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                install(root)
            self.assertEqual(list(outside.iterdir()), [])

    def test_hermes_requires_explicit_target(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            with self.assertRaises(ValueError):
                install(root, "hermes")
            paths = install(root, "hermes", target=root / "custom-skills")
            self.assertIn("custom-skills/devloop-plan/SKILL.md", paths)
            self.assertTrue((root / "custom-skills/devloop-plan/templates/contract-proposal.md").is_file())

    def test_explicit_link_install(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            target = root / "linked-skills"
            paths = install(root, target=target, link=True)
            self.assertIn("linked-skills/devloop-plan", paths)
            link = target / "devloop-plan"
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), (ROOT / "skills/devloop-plan").resolve())
            self.assertTrue((link / "scripts/probe-webkit-image-decode.swift").is_file())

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
            root = Path(temp).resolve()
            paths = install(root)
            relative = ".agents/skills/devloop-retro/agents/openai.yaml"
            self.assertIn(relative, paths)
            self.assertEqual((root / relative).read_bytes(), assets("devloop-retro")["agents/openai.yaml"])
            self.assertTrue((root / ".agents/skills/devloop-retro/SKILL.md").is_file())
            self.assertFalse((root / ".agents/skills/chat-retrospective").exists())

    def test_ticket_installs_for_runtime_discovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            install(root)
            self.assertTrue((root / ".agents/skills/devloop-ticket/SKILL.md").is_file())
            self.assertTrue((root / ".agents/skills/devloop-ticket/references/project-config.md").is_file())
