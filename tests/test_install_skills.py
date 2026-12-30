import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "install_skills.py"


def skill_text(name):
    return f"---\nname: {name}\ndescription: Test skill fixture.\n---\n\n# {name}\n"


def tree_digest(root):
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        digest.update(relative.encode() + b"\0")
        if path.is_symlink():
            digest.update(b"link:" + os.readlink(path).encode())
        elif path.is_file():
            digest.update(b"file:" + path.read_bytes())
        elif path.is_dir():
            digest.update(b"dir")
    return digest.hexdigest()


class InstallSkillsTests(unittest.TestCase):
    def fixture(self, root):
        source = root / "skills"
        for name in ("devloop-alpha", "devloop-future"):
            skill = source / name
            (skill / "references").mkdir(parents=True)
            (skill / "templates").mkdir()
            (skill / "scripts").mkdir()
            (skill / "assets" / "fonts").mkdir(parents=True)
            (skill / "SKILL.md").write_text(skill_text(name))
            (skill / "references" / "guide.md").write_text(f"{name} guide\n")
            (skill / "templates" / "contract-proposal.md").write_text(f"{name} template\n")
            (skill / "scripts" / "helper.swift").write_text("print(\"helper\")\n")
            (skill / "scripts" / "helper.swift").chmod(0o755)
            (skill / "assets" / "fonts" / "fixture.bin").write_bytes(bytes([0, 1, 2, 255]))
        (source / "shared-docs").mkdir()
        (source / "shared-docs" / "README.md").write_text("not a skill\n")
        return source

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *map(str, args)],
            cwd="/", text=True, capture_output=True, timeout=20,
        )

    def test_standalone_copy_discovers_new_skills_and_all_assets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "target" / "skills"
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("devloop-alpha", "devloop-future"):
                for relative in ("SKILL.md", "references/guide.md",
                                 "templates/contract-proposal.md",
                                 "scripts/helper.swift", "assets/fonts/fixture.bin"):
                    installed = target / name / relative
                    self.assertTrue(installed.is_file(), installed)
                    self.assertEqual(installed.read_bytes(), (source / name / relative).read_bytes())
                self.assertEqual((target / name / "scripts/helper.swift").stat().st_mode & 0o777, 0o755)
            self.assertFalse((target / "shared-docs").exists())
            self.assertEqual(self.run_script("--source", source, "--target", target).returncode, 0)
            verify = self.run_script("--source", source, "--verify", target)
            self.assertEqual(verify.returncode, 0, verify.stderr)
            self.assertIn("10 installed skill files", verify.stdout)

    def test_generated_source_bytecode_is_not_copied_or_compared(self):
        import py_compile
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            helper = source / "devloop-alpha/scripts/helper.py"
            helper.write_text("print(42)\n")
            target = root / "target"
            self.assertEqual(self.run_script("--source", source, "--target", target).returncode, 0)
            digest = tree_digest(target)
            cache = helper.parent / "__pycache__" / f"helper.{sys.implementation.cache_tag}.pyc"
            cache.parent.mkdir(exist_ok=True)
            self.assertEqual(Path(py_compile.compile(str(helper), cfile=str(cache), doraise=True)), cache)
            self.assertTrue(cache.is_file())
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(tree_digest(target), digest)
            fresh = root / "fresh"
            self.assertEqual(self.run_script("--source", source, "--target", fresh).returncode, 0)
            self.assertEqual(tree_digest(fresh), digest)
            self.assertFalse((fresh / "devloop-alpha/scripts/__pycache__").exists())
            self.assertEqual(self.run_script("--source", source, "--verify", fresh).returncode, 0)
            # An arbitrary file or destination cache is still a conflict, never silently removed.
            user_file = cache.parent / "notes.txt"
            user_file.write_text("keep")
            blocked = root / "blocked"
            self.assertEqual(self.run_script("--source", source, "--target", blocked).returncode, 2)
            self.assertFalse(blocked.exists())
            self.assertEqual(user_file.read_text(), "keep")
            user_file.unlink()
            extra = fresh / "devloop-alpha/scripts/__pycache__"
            extra.mkdir()
            self.assertEqual(self.run_script("--source", source, "--target", fresh).returncode, 2)
            self.assertTrue(extra.exists())

    def test_copy_conflict_preflight_is_atomic_and_preserves_custom_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            before = tree_digest(source)
            target = root / "target"
            conflict = target / "devloop-future" / "custom.txt"
            conflict.parent.mkdir(parents=True)
            conflict.write_text("custom data")
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing skill differs", result.stderr)
            self.assertFalse((target / "devloop-alpha").exists())
            self.assertEqual(conflict.read_text(), "custom data")
            self.assertEqual(tree_digest(source), before)

    def test_copy_differing_file_and_stale_extra_after_install_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "target"
            self.assertEqual(self.run_script("--source", source, "--target", target).returncode, 0)
            extra = target / "devloop-alpha" / "assets" / "fonts" / "user-font.ttf"
            extra.write_bytes(b"user asset")
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(extra.read_bytes(), b"user asset")
            extra.unlink()
            different = target / "devloop-future" / "templates" / "contract-proposal.md"
            different.write_text("changed")
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing skill differs", result.stderr)
            self.assertEqual(different.read_text(), "changed")

    def test_links_exact_idempotent_and_refuse_unrelated_dangling_or_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "link-target"
            first = self.run_script("--source", source, "--link", "--target", target)
            self.assertEqual(first.returncode, 0, first.stderr)
            link = target / "devloop-alpha"
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), (source / "devloop-alpha").resolve())
            self.assertEqual((link / "templates" / "contract-proposal.md").read_text(),
                             "devloop-alpha template\n")
            self.assertEqual(self.run_script("--source", source, "--link", "--target", target).returncode, 0)

            outside = root / "elsewhere"
            outside.mkdir()
            (outside / "marker.txt").write_text("unchanged")
            unrelated = root / "unrelated"
            unrelated.mkdir()
            (unrelated / "devloop-alpha").symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--link", "--target", unrelated)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing link points elsewhere", result.stderr)
            self.assertEqual((unrelated / "devloop-alpha").resolve(), outside.resolve())
            self.assertFalse((unrelated / "devloop-future").exists())
            self.assertEqual((outside / "marker.txt").read_text(), "unchanged")

            dangling = root / "dangling"
            dangling.mkdir()
            (dangling / "devloop-alpha").symlink_to(root / "missing-source", target_is_directory=True)
            result = self.run_script("--source", source, "--link", "--target", dangling)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((dangling / "devloop-future").exists())
            self.assertTrue((dangling / "devloop-alpha").is_symlink())
            self.assertFalse((dangling / "devloop-alpha").exists())

            existing = root / "existing"
            child = existing / "devloop-alpha"
            child.mkdir(parents=True)
            (child / "SKILL.md").write_text("custom directory")
            result = self.run_script("--source", source, "--link", "--target", existing)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Existing local skill preserved", result.stderr)
            self.assertEqual((child / "SKILL.md").read_text(), "custom directory")
            self.assertFalse((existing / "devloop-future").exists())

    def test_workspace_and_parent_symlinks_refused_without_writes(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as other:
            root = Path(folder).resolve()
            source = self.fixture(root)
            outside = Path(other).resolve()
            (root / ".agents").symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--workspace", root, "--harness", "codex")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(list(outside.iterdir()), [])

            (root / ".agents").unlink()
            (root / "escape").symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--target", root / "escape" / "skills")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(list(outside.iterdir()), [])

    def test_target_and_source_symlinks_refused_without_overwrite(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as other:
            root = Path(folder).resolve()
            source = self.fixture(root)
            outside = Path(other).resolve()
            (outside / "marker.txt").write_text("safe")
            target = root / "target"
            (target / "devloop-alpha").mkdir(parents=True)
            (target / "devloop-alpha" / "references").symlink_to(outside, target_is_directory=True)
            result = self.run_script("--source", source, "--target", target)
            self.assertEqual(result.returncode, 2)
            self.assertEqual((outside / "marker.txt").read_text(), "safe")
            self.assertFalse((target / "devloop-future").exists())
            self.assertTrue((target / "devloop-alpha" / "references").is_symlink())

            bad_source = root / "bad-source"
            bad_skill = bad_source / "devloop-alpha"
            bad_skill.mkdir(parents=True)
            (bad_skill / "SKILL.md").write_text(skill_text("devloop-alpha"))
            (bad_skill / "escape").symlink_to(outside, target_is_directory=True)
            bad_target = root / "bad-target"
            result = self.run_script("--source", bad_source, "--target", bad_target)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(bad_target.exists())
            self.assertEqual((outside / "marker.txt").read_text(), "safe")

    def test_verify_detects_missing_asset_and_check_rejects_invalid_source(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "target"
            install_result = self.run_script("--source", source, "--target", target)
            self.assertEqual(install_result.returncode, 0, install_result.stderr)
            missing = target / "devloop-alpha" / "templates" / "contract-proposal.md"
            missing.unlink()
            verify = self.run_script("--source", source, "--verify", target)
            self.assertEqual(verify.returncode, 2)
            self.assertIn("Existing skill differs", verify.stderr)

            invalid = root / "invalid"
            skill = invalid / "devloop-alpha"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: wrong\ndescription: bad\n---\n")
            check = self.run_script("--source", invalid, "--check")
            self.assertEqual(check.returncode, 2)
            self.assertIn("does not match directory", check.stderr)

    def test_opencode_workspace_install_preserves_existing_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            config = root / ".opencode"
            config.mkdir()
            settings = config / "opencode.json"
            settings.write_text("{}")
            for _ in range(2):
                result = self.run_script("--harness", "opencode", "--workspace", root)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(settings.read_text(), "{}")
            self.assertTrue((config / "skills/devloop-onboard/SKILL.md").is_file())
            result = self.run_script("--verify", config / "skills")
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_hermes_requires_explicit_target_without_profile_access(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            result = self.run_script("--source", source, "--harness", "hermes")
            self.assertEqual(result.returncode, 2)
            self.assertIn("explicit --target", result.stderr)
            explicit = root / "fake-profile" / "skills"
            result = self.run_script("--source", source, "--harness", "hermes", "--target", explicit)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((explicit / "devloop-alpha" / "SKILL.md").is_file())

    def test_existing_normal_links_stay_untouched_and_resolve(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            target = root / "local-skills"
            target.mkdir()
            (target / "devloop-alpha").symlink_to(source / "devloop-alpha", target_is_directory=True)
            before = os.readlink(target / "devloop-alpha")
            result = self.run_script("--source", source, "--link", "--target", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(os.readlink(target / "devloop-alpha"), before)
            self.assertEqual((target / "devloop-alpha" / "SKILL.md").read_text(),
                             skill_text("devloop-alpha"))
            self.assertEqual((target / "devloop-future" / "templates" / "contract-proposal.md").read_text(),
                             "devloop-future template\n")
