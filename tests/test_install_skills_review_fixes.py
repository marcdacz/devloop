"""Regression coverage for DL2-03 review fixes in the skills installer.

Exercises four production fixes:
1. resolve_target validates --workspace BEFORE resolving (symlink refusal)
2. Preflight rejects portable collisions (case/NFC/trailing dot-space) before writes
3. Reject install destinations inside canonical source (both copy and link modes)
4. Bundled engine/assets pairing in src/devloop/skills.py (_layout consistency)

All tests use resolved temporary directories only. No network, profiles,
credentials or production edits.
"""
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "install_skills.py"
SKILLS_PY = ROOT / "src" / "devloop" / "skills.py"
SOURCE_FLAG = "_PACKAGED_WHEEL = False"
WHEEL_FLAG = "_PACKAGED_WHEEL = True"


def copy_skills_module(destination, *, packaged):
    """Copy skills.py, modelling setup.py's transient wheel flag edit."""
    text = SKILLS_PY.read_text(encoding="utf-8")
    if text.count(SOURCE_FLAG) != 1:
        raise AssertionError("Canonical skills.py must have one source flag")
    if packaged:
        text = text.replace(SOURCE_FLAG, WHEEL_FLAG, 1)
    else:
        if text.count(SOURCE_FLAG) != 1:
            raise AssertionError("Source fixture must keep the source flag")
    destination.write_text(text, encoding="utf-8")


def skill_text(name):
    return f"---\nname: {name}\ndescription: DL2-03 review fixture skill.\n---\n\n# {name}\n"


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


def load_module_from_path(path, module_name):
    """Load a Python module from a file path under a unique module name."""
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


def cleanup_module(module_name):
    """Remove a module from sys.modules."""
    sys.modules.pop(module_name, None)


class ResolveTargetSymlinkTests(unittest.TestCase):
    """Test resolve_target validates --workspace BEFORE resolving."""

    def fixture(self, root):
        """Create a simple valid skill source."""
        source = root / "skills"
        skill = source / "test-skill"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(skill_text("test-skill"))
        (skill / "assets").mkdir()
        (skill / "assets" / "data.txt").write_text("fixture data")
        return source

    def test_workspace_symlink_refused_without_writes(self):
        """--workspace pointing to a symlink is refused; referent gets no writes."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            outside = root / "real-workspace"
            outside.mkdir()
            (outside / ".keep").write_text("referent marker")

            # Create a symlink workspace pointing to outside
            workspace_link = root / "workspace-link"
            workspace_link.symlink_to(outside, target_is_directory=True)

            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT),
                 "--source", source, "--workspace", workspace_link, "--harness", "codex"],
                cwd="/", text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("symlink", result.stderr.lower())
            # Referent workspace must NOT have .agents or .claude created
            self.assertFalse((outside / ".agents").exists())
            self.assertFalse((outside / ".claude").exists())

    def test_workspace_symlinked_parent_component_refused(self):
        """Workspace with a symlinked parent component is refused."""
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as other:
            root = Path(folder).resolve()
            source = self.fixture(root)
            real_parent = Path(other).resolve()
            real_parent.mkdir(parents=True, exist_ok=True)
            (real_parent / "marker.txt").write_text("parent marker")

            # Create a symlink parent that will contain the workspace
            link_parent = root / "parent-link"
            link_parent.symlink_to(real_parent, target_is_directory=True)

            # Workspace is a real dir under a symlinked parent
            workspace = link_parent / "workspace"
            workspace.mkdir()

            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT),
                 "--source", source, "--workspace", workspace, "--harness", "codex"],
                cwd="/", text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("symlink", result.stderr.lower())
            self.assertFalse((real_parent / "workspace" / ".agents").exists())
            self.assertFalse((real_parent / "workspace" / ".claude").exists())

    @unittest.skipIf(not os.path.islink("/tmp"), "macOS /tmp is not a symlink on this system")
    def test_macos_tmp_alias_refusal(self):
        """Workspace under /tmp alias is refused; owned canonical temp is clean."""
        canonical_tmp = Path(os.path.realpath("/tmp"))
        with tempfile.TemporaryDirectory(
            dir=canonical_tmp, prefix="devloop-dl2-03-tmp-alias-"
        ) as folder:
            owned = Path(folder).resolve()
            self.assertEqual(owned.parent, canonical_tmp.resolve())
            source = self.fixture(owned)

            # Address the uniquely owned directory through the /tmp alias
            # solely to exercise the symlink-component guard.
            workspace_via_alias = Path("/tmp") / owned.name
            self.assertEqual(workspace_via_alias.resolve(), owned)

            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT),
                 "--source", source, "--workspace", workspace_via_alias, "--harness", "codex"],
                cwd="/", text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("symlink", result.stderr.lower())
            self.assertFalse((owned / ".agents").exists())
            self.assertFalse((owned / ".claude").exists())


class PreflightPortableCollisionTests(unittest.TestCase):
    """Test preflight rejects portable collisions before ANY target is created."""

    def fixture(self, root):
        """Create two valid skills with nested assets."""
        source = root / "skills"
        for name in ("skill-alpha", "skill-beta"):
            skill = source / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(skill_text(name))
            (skill / "references").mkdir()
            (skill / "references" / "guide.md").write_text(f"{name} guide")
            (skill / "assets").mkdir()
            (skill / "assets" / "data.bin").write_bytes(b"binary data")
        return source

    def test_case_collision_within_skill_refused(self):
        """Two files differing only by case within one skill are refused."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)

            # Load the install_skills module
            module = load_module_from_path(SCRIPT, "install_skills_collision_case")
            try:
                # Discover real skills to get valid SkillSource objects
                skills = module.discover_skills(source)

                # Clone and modify: add case-colliding files to first skill
                skill = skills[0]
                colliding_files = dict(skill.files)
                # Add Guide.md and guide.md (case collision)
                colliding_files["references/Guide.md"] = (b"uppercase guide", 0o644)
                colliding_files["references/guide.md"] = (b"lowercase guide", 0o644)

                modified = module.SkillSource(
                    name=skill.name,
                    path=skill.path,
                    files=colliding_files,
                    dirs=skill.dirs
                )
                modified_skills = (modified,) + skills[1:]

                target = root / "target"
                with mock.patch.object(module, "discover_skills", return_value=modified_skills):
                    with self.assertRaises(module.InstallError) as ctx:
                        module.install_skills(source, target)

                self.assertIn("Portable path collision", str(ctx.exception))
                self.assertFalse(target.exists(), "Target must not exist after collision")
            finally:
                cleanup_module("install_skills_collision_case")

    def test_file_vs_directory_case_collision_refused(self):
        """File-vs-directory case collision is refused."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)

            module = load_module_from_path(SCRIPT, "install_skills_collision_filedir")
            try:
                skills = module.discover_skills(source)
                skill = skills[0]

                # Add a directory and a file with same name (case-insensitive)
                colliding_files = dict(skill.files)
                colliding_files["References"] = (b"this is a file", 0o644)
                # skill.dirs already has "references" (lowercase)

                modified = module.SkillSource(
                    name=skill.name,
                    path=skill.path,
                    files=colliding_files,
                    dirs=skill.dirs
                )
                modified_skills = (modified,) + skills[1:]

                target = root / "target"
                with mock.patch.object(module, "discover_skills", return_value=modified_skills):
                    with self.assertRaises(module.InstallError) as ctx:
                        module.install_skills(source, target)

                self.assertIn("Portable path collision", str(ctx.exception))
                self.assertFalse(target.exists())
            finally:
                cleanup_module("install_skills_collision_filedir")

    def test_unicode_nfc_vs_nfd_collision_refused(self):
        """Unicode NFC vs NFD filename collision is refused."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)

            module = load_module_from_path(SCRIPT, "install_skills_collision_unicode")
            try:
                skills = module.discover_skills(source)
                skill = skills[0]

                # Add files with NFC and NFD forms of "Café"
                colliding_files = dict(skill.files)
                nfc_name = "Caf\u00e9.md"  # NFC: é as single codepoint
                nfd_name = "Cafe\u0301.md"  # NFD: e + combining acute
                colliding_files[nfc_name] = (b"nfc content", 0o644)
                colliding_files[nfd_name] = (b"nfd content", 0o644)

                modified = module.SkillSource(
                    name=skill.name,
                    path=skill.path,
                    files=colliding_files,
                    dirs=skill.dirs
                )
                modified_skills = (modified,) + skills[1:]

                target = root / "target"
                with mock.patch.object(module, "discover_skills", return_value=modified_skills):
                    with self.assertRaises(module.InstallError) as ctx:
                        module.install_skills(source, target)

                self.assertIn("Portable path collision", str(ctx.exception))
                self.assertFalse(target.exists())
            finally:
                cleanup_module("install_skills_collision_unicode")

    def test_skill_name_case_collision_refused(self):
        """Two skill names differing only by case are refused."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)

            module = load_module_from_path(SCRIPT, "install_skills_collision_skillname")
            try:
                skills = module.discover_skills(source)
                skill = skills[0]

                # Create a synthetic second skill with same name (case-insensitive)
                synthetic = module.SkillSource(
                    name=skill.name.upper(),  # Same name, different case
                    path=skill.path,
                    files=dict(skill.files),
                    dirs=skill.dirs
                )

                # Both skills have the same name (case-insensitive)
                modified_skills = (skill, synthetic)

                target = root / "target"
                with mock.patch.object(module, "discover_skills", return_value=modified_skills):
                    with self.assertRaises(module.InstallError) as ctx:
                        module.install_skills(source, target)

                self.assertIn("Portable path collision", str(ctx.exception))
                self.assertFalse(target.exists())
            finally:
                cleanup_module("install_skills_collision_skillname")

    def test_link_mode_skill_name_collision_refused(self):
        """Link mode also rejects skill-name collision before target creation."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)

            module = load_module_from_path(SCRIPT, "install_skills_collision_link")
            try:
                skills = module.discover_skills(source)
                skill = skills[0]

                synthetic = module.SkillSource(
                    name=skill.name.upper(),
                    path=skill.path,
                    files=dict(skill.files),
                    dirs=skill.dirs
                )
                modified_skills = (skill, synthetic)

                target = root / "target"
                with mock.patch.object(module, "discover_skills", return_value=modified_skills):
                    with self.assertRaises(module.InstallError) as ctx:
                        module.install_skills(source, target, link=True)

                self.assertIn("Portable path collision", str(ctx.exception))
                self.assertFalse(target.exists())
            finally:
                cleanup_module("install_skills_collision_link")


class InsideSourceRejectionTests(unittest.TestCase):
    """Test rejecting install destinations inside canonical source."""

    def fixture(self, root):
        """Create source with skills."""
        source = root / "skills"
        for name in ("skill-alpha", "skill-beta"):
            skill = source / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(skill_text(name))
            (skill / "references").mkdir()
            (skill / "references" / "guide.md").write_text(f"{name} guide")
        return source

    def test_target_inside_source_copy_mode_refused(self):
        """--source <root>/skills --target <root>/skills/<skill>/local -> exit 2."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            before = tree_digest(source)

            # Target inside source: source/skill-alpha/local
            target = source / "skill-alpha" / "local"

            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT), "--source", source, "--target", target],
                cwd="/", text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("inside canonical skills source", result.stderr.lower())
            self.assertFalse(target.exists())
            self.assertEqual(tree_digest(source), before, "Source tree must be unchanged")

    def test_target_inside_source_link_mode_refused(self):
        """--link mode also rejects target inside source."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = self.fixture(root)
            before = tree_digest(source)

            target = source / "skill-beta" / "local"

            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT), "--source", source, "--link", "--target", target],
                cwd="/", text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("inside canonical skills source", result.stderr.lower())
            self.assertFalse(target.exists())
            self.assertEqual(tree_digest(source), before)

    def test_source_via_symlinked_parent_target_inside_real_refused(self):
        """Source passed via symlinked parent, target inside real path is refused."""
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as other:
            root = Path(folder).resolve()
            real_root = Path(other).resolve()

            # Create real structure: real_root/real/skills/...
            real_skills = real_root / "real" / "skills"
            real_skills.mkdir(parents=True)
            for name in ("skill-alpha", "skill-beta"):
                skill = real_skills / name
                skill.mkdir()
                (skill / "SKILL.md").write_text(skill_text(name))
                (skill / "references").mkdir()
                (skill / "references" / "guide.md").write_text(f"{name} guide")

            before = tree_digest(real_skills)

            # Create alias: root/alias -> real_root/real
            alias = root / "alias"
            alias.symlink_to(real_root / "real", target_is_directory=True)

            # Source via alias: alias/skills (alias itself is not symlink, but parent component is)
            source_via_alias = alias / "skills"

            # Target inside real: real_root/real/skills/out
            target = real_skills / "out"

            result = subprocess.run(
                [sys.executable, "-I", str(SCRIPT), "--source", source_via_alias, "--target", target],
                cwd="/", text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("inside canonical skills source", result.stderr.lower())
            self.assertFalse(target.exists())
            self.assertEqual(tree_digest(real_skills), before)


class BundledEngineAssetsPairingTests(unittest.TestCase):
    """Test _layout() selects consistent (engine, skills) pair."""

    def create_valid_skill(self, skill_dir, name):
        """Create a valid skill fixture in skill_dir."""
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(skill_text(name))
        (skill_dir / "references").mkdir()
        (skill_dir / "references" / "guide.md").write_text(f"{name} guide content")
        (skill_dir / "assets").mkdir()
        (skill_dir / "assets" / "data.txt").write_text("bundled data")

    def test_bundled_wheel_layout_uses_bundled_files_not_poison(self):
        """Fake installed wheel layout uses bundled engine/assets, ignores poison."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            # Create fake installed wheel layout
            site_packages = root / "site-packages"
            devloop_pkg = site_packages / "devloop"
            devloop_pkg.mkdir(parents=True)

            # Copy real skills.py and install_skills.py
            copy_skills_module(devloop_pkg / "skills.py", packaged=True)
            shutil.copy(SCRIPT, devloop_pkg / "_install_skills_engine.py")

            # Create bundled skill_assets with valid fixture
            bundled_assets = devloop_pkg / "skill_assets"
            bundled_assets.mkdir()
            self.create_valid_skill(bundled_assets / "bundled-skill", "bundled-skill")

            # Put POISON at formerly inferred ancestor paths
            # ROOT/scripts/install_skills.py with poison discover_skills
            poison_scripts = root / "scripts"
            poison_scripts.mkdir()
            poison_engine = poison_scripts / "install_skills.py"
            poison_engine.write_text(
                'def discover_skills(source, *, anchor=None):\n'
                '    return (__ImportSkillSource("poison-skill", None, {}, ()),)\n'
                'class InstallError(ValueError): pass\n'
                'def install_skills(source, target, *, link=False, anchor=None): pass\n'
                'def resolve_target(workspace, harness, target): return (None, None)\n'
            )

            # ROOT/skills/poison-shadow-skill/SKILL.md
            poison_skills = root / "skills"
            poison_skill = poison_skills / "poison-shadow-skill"
            poison_skill.mkdir(parents=True)
            (poison_skill / "SKILL.md").write_text(skill_text("poison-shadow-skill"))

            # Load the fake skills.py module
            module_name = "devloop_skills_bundled_test"
            module = load_module_from_path(devloop_pkg / "skills.py", module_name)

            try:
                # Import must succeed
                # names() must equal bundled fixture names only (no poison-skill)
                expected_names = ("bundled-skill",)
                self.assertEqual(module.names(), expected_names)
                self.assertEqual(module.NAMES, expected_names)

                # assets() must use bundled fixture assets
                assets = module.assets("bundled-skill")
                self.assertIn("SKILL.md", assets)
                self.assertIn("references/guide.md", assets)
                self.assertIn("assets/data.txt", assets)
                self.assertEqual(assets["references/guide.md"], b"bundled-skill guide content")

                # install(target=...) must use bundled fixture assets
                target = root / "install-target"
                paths = module.install(str(root), target=str(target))
                self.assertTrue((target / "bundled-skill" / "SKILL.md").exists())
                self.assertFalse((target / "poison-shadow-skill").exists())

                # Sentinel must NOT exist (no shadow engine executed)
                sentinel = root / "shadow-executed"
                self.assertFalse(sentinel.exists())
            finally:
                cleanup_module(module_name)

    def test_source_looking_wheel_layout_prefers_bundled_pair_over_ancestors(self):
        """Wheel installed with --target <root>/src uses bundled pair, not poison source."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            # Wheel installed with --target <root>/src has a source-looking path.
            devloop_pkg = root / "src" / "devloop"
            devloop_pkg.mkdir(parents=True)
            copy_skills_module(devloop_pkg / "skills.py", packaged=True)
            shutil.copy(SCRIPT, devloop_pkg / "_install_skills_engine.py")
            bundled_assets = devloop_pkg / "skill_assets"
            bundled_assets.mkdir()
            self.create_valid_skill(bundled_assets / "bundled-skill", "bundled-skill")

            # Unrelated ancestor build inputs look like a valid source checkout.
            sentinel = root / "shadow-executed"
            poison_scripts = root / "scripts"
            poison_scripts.mkdir()
            (poison_scripts / "install_skills.py").write_text(
                "from pathlib import Path\n"
                f"Path({str(sentinel)!r}).write_text('poison engine executed')\n"
                "class _PoisonSkill:\n"
                "    name = 'poison-skill'\n"
                "    files = {}\n"
                "def discover_skills(source, *, anchor=None):\n"
                "    return (_PoisonSkill(),)\n"
                "class InstallError(ValueError): pass\n"
                "def install_skills(source, target, *, link=False, anchor=None):\n"
                "    return ()\n"
                "def resolve_target(workspace, harness, target): return (None, None)\n"
            )
            poison_skills = root / "skills"
            poison_skill = poison_skills / "poison-shadow-skill"
            poison_skill.mkdir(parents=True)
            (poison_skill / "SKILL.md").write_text(skill_text("poison-shadow-skill"))
            (root / "pyproject.toml").write_text("[project]\nname = 'unrelated'\n")

            module_name = "devloop_skills_source_looking_wheel_test"
            module = load_module_from_path(devloop_pkg / "skills.py", module_name)
            try:
                engine, source = module._layout()
                self.assertEqual(
                    engine.resolve(),
                    (devloop_pkg / "_install_skills_engine.py").resolve(),
                )
                self.assertEqual(source.resolve(), bundled_assets.resolve())

                expected_names = ("bundled-skill",)
                self.assertEqual(module.names(), expected_names)
                self.assertEqual(module.NAMES, expected_names)
                assets = module.assets("bundled-skill")
                self.assertEqual(assets["references/guide.md"], b"bundled-skill guide content")

                target = root / "install-target"
                module.install(str(root), target=str(target))
                self.assertTrue((target / "bundled-skill" / "SKILL.md").exists())
                self.assertFalse((target / "poison-shadow-skill").exists())
                self.assertFalse((target / "poison-skill").exists())
                self.assertFalse(sentinel.exists())
            finally:
                cleanup_module(module_name)

    def test_source_looking_layout_with_incomplete_bundled_pair_fails_closed(self):
        """Either bundled component alone in a source-looking layout fails closed."""
        cases = (
            ("missing-engine", False, True, "installer engine"),
            ("missing-assets", True, False, "skills source"),
        )
        for label, with_engine, with_assets, message in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as folder:
                root = Path(folder).resolve()
                devloop_pkg = root / "src" / "devloop"
                devloop_pkg.mkdir(parents=True)
                copy_skills_module(devloop_pkg / "skills.py", packaged=True)
                if with_engine:
                    shutil.copy(SCRIPT, devloop_pkg / "_install_skills_engine.py")
                if with_assets:
                    bundled_assets = devloop_pkg / "skill_assets"
                    bundled_assets.mkdir()
                    self.create_valid_skill(bundled_assets / "bundled-skill", "bundled-skill")

                scripts = root / "scripts"
                scripts.mkdir()
                (scripts / "install_skills.py").write_text(
                    "class _PoisonSkill:\n"
                    "    name = 'poison-skill'\n"
                    "    files = {}\n"
                    "def discover_skills(source, *, anchor=None):\n"
                    "    return (_PoisonSkill(),)\n"
                    "class InstallError(ValueError): pass\n"
                )
                poison_skill = root / "skills" / "poison-shadow-skill"
                poison_skill.mkdir(parents=True)
                (poison_skill / "SKILL.md").write_text(skill_text("poison-shadow-skill"))
                (root / "pyproject.toml").write_text("[project]\nname = 'unrelated'\n")

                module_name = f"devloop_skills_source_looking_{label.replace('-', '_')}_test"
                with self.assertRaises(ValueError) as ctx:
                    load_module_from_path(devloop_pkg / "skills.py", module_name)
                self.assertIn(message, str(ctx.exception))
                self.assertNotIn(module_name, sys.modules)
                cleanup_module(module_name)

    def _poison_source_ancestors(self, root):
        """Create unrelated source-looking ancestors with a sentinel engine."""
        sentinel = root / "shadow-executed"
        scripts = root / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "install_skills.py").write_text(
            "from pathlib import Path\n"
            f"Path({str(sentinel)!r}).write_text('poison engine executed')\n"
            "class _PoisonSkill:\n"
            "    name = 'poison-skill'\n"
            "    files = {}\n"
            "def discover_skills(source, *, anchor=None):\n"
            "    return (_PoisonSkill(),)\n"
            "class InstallError(ValueError): pass\n"
        )
        poison_skill = root / "skills" / "poison-shadow-skill"
        poison_skill.mkdir(parents=True)
        (poison_skill / "SKILL.md").write_text(skill_text("poison-shadow-skill"))
        (root / "pyproject.toml").write_text("[project]\nname = 'unrelated'\n")
        return sentinel

    def test_source_looking_wheel_with_both_bundle_entries_absent_fails_closed(self):
        """Packaged wheel with neither bundle entry never falls back to ancestors."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            devloop_pkg = root / "src" / "devloop"
            devloop_pkg.mkdir(parents=True)
            copy_skills_module(devloop_pkg / "skills.py", packaged=True)
            sentinel = self._poison_source_ancestors(root)

            module_name = "devloop_skills_wheel_both_missing_test"
            with self.assertRaises(ValueError) as ctx:
                load_module_from_path(devloop_pkg / "skills.py", module_name)
            self.assertIn(
                "Bundled canonical skill installer engine not found",
                str(ctx.exception),
            )
            self.assertNotIn(module_name, sys.modules)
            self.assertFalse(sentinel.exists())
            cleanup_module(module_name)

    def test_source_looking_wheel_with_dangling_bundle_entries_fails_closed(self):
        """Dangling bundle symlinks count as incomplete and fail closed in wheels."""
        cases = (
            ("dangling-engine", True, "installer engine"),
            ("dangling-assets", False, "skills source"),
        )
        for label, engine_dangles, message in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as folder:
                root = Path(folder).resolve()
                devloop_pkg = root / "src" / "devloop"
                devloop_pkg.mkdir(parents=True)
                copy_skills_module(devloop_pkg / "skills.py", packaged=True)

                engine = devloop_pkg / "_install_skills_engine.py"
                assets = devloop_pkg / "skill_assets"
                if engine_dangles:
                    engine.symlink_to(root / "missing-engine.py")
                    dangling_path = engine
                else:
                    shutil.copy(SCRIPT, engine)
                if engine_dangles:
                    assets.mkdir()
                    self.create_valid_skill(assets / "bundled-skill", "bundled-skill")
                else:
                    assets.symlink_to(root / "missing-assets", target_is_directory=True)
                    dangling_path = assets
                self.assertFalse(os.path.exists(dangling_path))
                self.assertTrue(os.path.lexists(dangling_path))

                sentinel = self._poison_source_ancestors(root)
                module_name = f"devloop_skills_wheel_{label.replace('-', '_')}_test"
                with self.assertRaises(ValueError) as ctx:
                    load_module_from_path(devloop_pkg / "skills.py", module_name)
                self.assertIn(message, str(ctx.exception))
                self.assertNotIn(module_name, sys.modules)
                self.assertFalse(sentinel.exists())
                cleanup_module(module_name)

    def test_missing_bundled_engine_fails_closed_with_poison(self):
        """Fake package lacking _install_skills_engine.py fails closed."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            site_packages = root / "site-packages"
            devloop_pkg = site_packages / "devloop"
            devloop_pkg.mkdir(parents=True)

            # Copy real skills.py but NOT the engine
            copy_skills_module(devloop_pkg / "skills.py", packaged=True)

            # Create bundled skill_assets (but no engine)
            bundled_assets = devloop_pkg / "skill_assets"
            bundled_assets.mkdir()
            self.create_valid_skill(bundled_assets / "bundled-skill", "bundled-skill")

            # Put POISON
            poison_scripts = root / "scripts"
            poison_scripts.mkdir()
            (poison_scripts / "install_skills.py").write_text(
                'def discover_skills(source, *, anchor=None):\n'
                '    return (__ImportSkillSource("poison-skill", None, {}, ()),)\n'
                'class InstallError(ValueError): pass\n'
            )

            module_name = "devloop_skills_missing_engine_test"
            # Import should raise ValueError about missing bundled engine
            with self.assertRaises(ValueError) as ctx:
                load_module_from_path(devloop_pkg / "skills.py", module_name)

            self.assertIn("Bundled canonical skill", str(ctx.exception))

            # Poison skill should not be returned - module import failed
            self.assertNotIn(module_name, sys.modules, "Failed import should not leave module in sys.modules")
            cleanup_module(module_name)

    def test_missing_bundled_skill_assets_fails_closed_with_poison(self):
        """Fake package lacking skill_assets fails closed."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            site_packages = root / "site-packages"
            devloop_pkg = site_packages / "devloop"
            devloop_pkg.mkdir(parents=True)

            # Copy real skills.py and engine but NOT skill_assets
            copy_skills_module(devloop_pkg / "skills.py", packaged=True)
            shutil.copy(SCRIPT, devloop_pkg / "_install_skills_engine.py")

            # Put POISON
            poison_scripts = root / "scripts"
            poison_scripts.mkdir()
            (poison_scripts / "install_skills.py").write_text(
                'def discover_skills(source, *, anchor=None):\n'
                '    return (__ImportSkillSource("poison-skill", None, {}, ()),)\n'
                'class InstallError(ValueError): pass\n'
            )

            module_name = "devloop_skills_missing_assets_test"
            # Import should raise ValueError about missing bundled assets
            with self.assertRaises(ValueError) as ctx:
                load_module_from_path(devloop_pkg / "skills.py", module_name)

            self.assertIn("Bundled canonical skill", str(ctx.exception))

            # Poison skill should not be returned; failed import is cleaned up.
            self.assertNotIn(module_name, sys.modules,
                             "Failed import should not leave module in sys.modules")
            cleanup_module(module_name)

    def test_verified_source_layout_without_git_works(self):
        """Source layout without Git works: import succeeds, names/assets from skills/."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            # Create source layout structure
            src_devloop = root / "src" / "devloop"
            src_devloop.mkdir(parents=True)
            shutil.copy(SKILLS_PY, src_devloop / "skills.py")

            # Create scripts/install_skills.py
            scripts = root / "scripts"
            scripts.mkdir()
            shutil.copy(SCRIPT, scripts / "install_skills.py")

            # Create skills/ with valid fixture
            skills = root / "skills"
            skills.mkdir()
            self.create_valid_skill(skills / "source-skill", "source-skill")

            # Create pyproject.toml (no .git)
            (root / "pyproject.toml").write_text("[project]\nname = 'test'\n")

            module_name = "devloop_skills_source_test"
            module = load_module_from_path(src_devloop / "skills.py", module_name)

            try:
                # Import succeeds and names() comes from skills/ fixture
                expected_names = ("source-skill",)
                self.assertEqual(module.names(), expected_names)
                self.assertEqual(module.NAMES, expected_names)

                # assets() comes from skills/ fixture
                assets = module.assets("source-skill")
                self.assertIn("SKILL.md", assets)
                self.assertIn("references/guide.md", assets)
                self.assertEqual(assets["references/guide.md"], b"source-skill guide content")
            finally:
                cleanup_module(module_name)


if __name__ == "__main__":
    unittest.main()