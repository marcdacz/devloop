"""Regression coverage for the standalone skills installer (DL2-03).

Exercises dynamic discovery, complete asset installation with preserved file
modes, atomic preflight conflict refusal, link idempotency and refusal of
unrelated/dangling links and custom directories, symlink escape defenses, and
--verify detection of removed assets. All targets use resolved temporary
directories only; no network, profiles, credentials or production edits.
"""
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "install_skills.py"

SKILL_NAMES = ("zeta-lab-skill", "atlas-audit-skill")


def skill_text(name):
    return f"---\nname: {name}\ndescription: Regression fixture skill.\n---\n\n# {name}\n"


class InstallSkillsRegressionTests(unittest.TestCase):
    def fixture(self, root):
        """Canonical source: two dynamic skills with full nested assets."""
        source = root / "skills"
        for name in SKILL_NAMES:
            skill = source / name
            (skill / "references").mkdir(parents=True)
            (skill / "templates").mkdir()
            (skill / "scripts").mkdir()
            (skill / "assets" / "fonts").mkdir(parents=True)
            (skill / "agents").mkdir()
            (skill / "SKILL.md").write_text(skill_text(name))
            (skill / "references" / "guide.md").write_text(f"{name} guide\n")
            (skill / "templates" / "contract-proposal.md").write_text(f"{name} template\n")
            (skill / "scripts" / "helper.swift").write_text("print(\"helper\")\n")
            os.chmod(skill / "scripts" / "helper.swift", 0o755)
            (skill / "assets" / "fonts" / "fixture.bin").write_bytes(bytes([0, 1, 2, 255]))
            (skill / "agents" / "openai.yaml").write_text(f"model: {name}\n")
        (source / "shared-docs").mkdir()
        (source / "shared-docs" / "README.md").write_text("not a skill\n")
        return source

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *map(str, args)],
            cwd="/", text=True, capture_output=True, timeout=20,
        )

    def assert_skill_assets(self, target, name, source):
        expected = {
            "SKILL.md": skill_text(name),
            "references/guide.md": f"{name} guide\n",
            "templates/contract-proposal.md": f"{name} template\n",
            "scripts/helper.swift": "print(\"helper\")\n",
            "assets/fonts/fixture.bin": None,
            "agents/openai.yaml": f"model: {name}\n",
        }
        for relative, content in expected.items():
            installed = target / name / relative
            self.assertTrue(installed.is_file(), installed)
            source_bytes = (source / name / relative).read_bytes()
            if content is not None:
                self.assertEqual(installed.read_text(), content, installed)
            self.assertEqual(installed.read_bytes(), source_bytes, installed)
        script = target / name / "scripts" / "helper.swift"
        self.assertEqual(stat.S_IMODE(script.stat().st_mode) & 0o777, 0o755)

    def test_copy_installs_dynamic_skills_complete_assets_and_modes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "target" / "skills"
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in SKILL_NAMES:
                self.assert_skill_assets(target, name, source)
            # Discovery is dynamic, not a fixed list; non-skill dirs ignored.
            self.assertFalse((target / "shared-docs").exists())
            # Exact-match copies are idempotent.
            rerun = self.run_script("--source", source, "--target", target)
            self.assertEqual(rerun.returncode, 0, rerun.stderr)
            verify = self.run_script("--source", source, "--verify", target)
            self.assertEqual(verify.returncode, 0, verify.stderr)
            self.assertIn("12 installed skill files", verify.stdout)

    def test_preflight_conflict_is_atomic_and_preserves_custom_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "target"
            # Conflict lives in the second skill; preflight must refuse before
            # writing the first skill.
            conflict = target / SKILL_NAMES[1] / "custom.txt"
            conflict.parent.mkdir(parents=True)
            conflict.write_text("custom data")
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing skill differs", result.stderr)
            self.assertFalse((target / SKILL_NAMES[0]).exists())
            self.assertEqual(conflict.read_text(), "custom data")

    def test_extra_custom_installed_asset_is_refused_and_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "target"
            self.assertEqual(self.run_script("--source", source, "--target", target).returncode, 0)
            extra = target / SKILL_NAMES[0] / "assets" / "fonts" / "user-font.ttf"
            extra.write_bytes(b"user asset")
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing skill differs", result.stderr)
            self.assertEqual(extra.read_bytes(), b"user asset")
            verify = self.run_script("--source", source, "--verify", target)
            self.assertEqual(verify.returncode, 2)

    def test_existing_links_idempotent_and_bad_links_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            # Exact existing links to canonical source are accepted idempotently.
            target = root / "link-target"
            target.mkdir()
            for name in SKILL_NAMES:
                (target / name).symlink_to(source / name, target_is_directory=True)
            before = {name: os.readlink(target / name) for name in SKILL_NAMES}
            result = self.run_script("--source", source, "--link", "--target", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in SKILL_NAMES:
                link = target / name
                self.assertTrue(link.is_symlink())
                self.assertEqual(os.readlink(link), before[name])
                self.assertEqual(link.resolve(), (source / name).resolve())
                self.assertEqual((link / "references" / "guide.md").read_text(),
                                 f"{name} guide\n")
            rerun = self.run_script("--source", source, "--link", "--target", target)
            self.assertEqual(rerun.returncode, 0, rerun.stderr)

            # Unrelated link, dangling link and custom directory are each
            # refused unchanged with no later links created.
            outside = root / "elsewhere"
            outside.mkdir()
            (outside / "marker.txt").write_text("unchanged")
            unrelated = root / "unrelated"
            unrelated.mkdir()
            (unrelated / SKILL_NAMES[0]).symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--link", "--target", unrelated)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing link points elsewhere", result.stderr)
            self.assertFalse((unrelated / SKILL_NAMES[1]).exists())
            self.assertEqual((outside / "marker.txt").read_text(), "unchanged")

            dangling = root / "dangling"
            dangling.mkdir()
            (dangling / SKILL_NAMES[0]).symlink_to(root / "missing-source", target_is_directory=True)
            result = self.run_script("--source", source, "--link", "--target", dangling)
            self.assertEqual(result.returncode, 2)
            self.assertTrue((dangling / SKILL_NAMES[0]).is_symlink())
            self.assertFalse((dangling / SKILL_NAMES[0]).exists())
            self.assertFalse((dangling / SKILL_NAMES[1]).exists())

            existing = root / "existing"
            child = existing / SKILL_NAMES[0]
            child.mkdir(parents=True)
            (child / "SKILL.md").write_text("custom directory")
            result = self.run_script("--source", source, "--link", "--target", existing)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing local skill preserved", result.stderr)
            self.assertEqual((child / "SKILL.md").read_text(), "custom directory")
            self.assertFalse((existing / SKILL_NAMES[1]).exists())

    def test_symlink_escapes_refused_without_outside_writes(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as other:
            root = Path(folder).resolve()
            source = self.fixture(root)
            outside = Path(other).resolve()
            (outside / "marker.txt").write_text("safe")

            # Workspace .agents symlink escape via --harness codex.
            (root / ".agents").symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--workspace", root,
                                     "--harness", "codex")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(sorted(p.name for p in outside.iterdir()), ["marker.txt"])

            (root / ".agents").unlink()
            # Explicit target whose parent is a symlink.
            (root / "escape").symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--target", root / "escape" / "skills")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(sorted(p.name for p in outside.iterdir()), ["marker.txt"])

            # Target inner symlink inside an existing skill directory.
            (root / "escape").unlink()
            target = root / "target"
            (target / SKILL_NAMES[0]).mkdir(parents=True)
            (target / SKILL_NAMES[0] / "references").symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((target / SKILL_NAMES[1]).exists())
            self.assertTrue((target / SKILL_NAMES[0] / "references").is_symlink())
            self.assertEqual(sorted(p.name for p in outside.iterdir()), ["marker.txt"])

            # Source containing a symlink inside a skill is refused without
            # creating the target.
            bad_source = root / "bad-source"
            bad_skill = bad_source / SKILL_NAMES[0]
            bad_skill.mkdir(parents=True)
            (bad_skill / "SKILL.md").write_text(skill_text(SKILL_NAMES[0]))
            (bad_skill / "escape").symlink_to(outside, target_is_directory=True)
            bad_target = root / "bad-target"
            result = self.run_script("--source", bad_source, "--target", bad_target)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(bad_target.exists())
            self.assertEqual(sorted(p.name for p in outside.iterdir()), ["marker.txt"])

    def test_verify_detects_removed_asset(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "target"
            self.assertEqual(self.run_script("--source", source, "--target", target).returncode, 0)
            verify = self.run_script("--source", source, "--verify", target)
            self.assertEqual(verify.returncode, 0, verify.stderr)
            removed = target / SKILL_NAMES[0] / "templates" / "contract-proposal.md"
            removed.unlink()
            verify = self.run_script("--source", source, "--verify", target)
            self.assertEqual(verify.returncode, 2)
            self.assertIn("Existing skill differs", verify.stderr)


if __name__ == "__main__":
    unittest.main()