#!/usr/bin/env python3
"""Install canonical DevLoop skills directly from the Git skills/ tree.

This script uses only the Python 3.11+ standard library and does not import the
pip-installed devloop package. Skills are discovered dynamically from child
directories with a valid SKILL.md file. Installs are either ordinary portable
copies or explicit conflict-preserving symlinks; existing differing files,
directories and unrelated or dangling links are refused before any write.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from importlib.util import source_from_cache
import os
from pathlib import Path
import shutil
import stat
import sys
import unicodedata

REPOSITORY = Path(__file__).resolve().parents[1]


class InstallError(ValueError):
    """A preflight or installation failure that must leave targets untouched."""


@dataclass(frozen=True)
class SkillSource:
    name: str
    path: Path
    files: dict[str, tuple[bytes, int]]
    dirs: tuple[str, ...]


@dataclass(frozen=True)
class InstallPlan:
    source_root: Path
    target: Path
    anchor: Path
    link: bool
    skills: tuple[SkillSource, ...]
    actions: tuple[tuple[str, SkillSource, Path], ...]


def _absolute(path: Path) -> Path:
    return Path(os.path.abspath(os.fspath(Path(path).expanduser())))


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _check_path(path: Path, anchor: Path) -> None:
    """Reject symlink components and lexical escapes from anchor."""
    path = _absolute(path)
    anchor = _absolute(anchor)
    if not _within(path, anchor):
        raise InstallError(f"Unsafe skill destination outside root: {path}")
    current = anchor
    for part in path.relative_to(anchor).parts:
        current = current / part
        if current.is_symlink():
            raise InstallError(f"Refusing symlink in skill destination: {current}")


def _portable_component(component: str) -> str:
    """Conservative portable identity for one path component."""
    return unicodedata.normalize("NFC", component).casefold().rstrip(" .")


def _portable_key(parts: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(_portable_component(part) for part in parts)


def _check_planned_collisions(skills: tuple[SkillSource, ...]) -> None:
    """Reject portable collisions across every path the install would create.

    Every component of every skill directory, file and directory is folded
    with Unicode NFC normalization, casefolding and trailing dot/space removal.
    Names that collide under that conservative portable identity are refused
    during preflight before any target path is created, so a case-sensitive or
    normalization-sensitive source cannot partially install to a conservative
    case-insensitive or normalization-insensitive target. The target filesystem
    is never probed by writing paths.
    """
    claimed: dict[tuple[str, ...], str] = {}

    def claim(parts: tuple[str, ...], label: str) -> None:
        key = _portable_key(parts)
        if not all(key):
            raise InstallError(f"Unsafe portable path component in skill source: {label}")
        if key in claimed:
            raise InstallError(
                "Portable path collision between planned skill entries: "
                f"{claimed[key]} and {label}")
        claimed[key] = label

    for skill in skills:
        claim((skill.name,), f"skill {skill.name}")
        for relative in sorted(skill.dirs):
            claim((skill.name, *relative.split("/")), f"{skill.name}/{relative}")
        for relative in sorted(skill.files):
            claim((skill.name, *relative.split("/")), f"{skill.name}/{relative}")


def _location_identity(path: Path) -> Path:
    """Resolve parent directories without following a final existing entry."""
    path = _absolute(path)
    parent = path.parent.resolve(strict=False)
    return parent / path.name if path.name else parent


def _inside_identity(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        pass
    path_key = _portable_key(tuple(path.parts))
    root_key = _portable_key(tuple(root.parts))
    return len(path_key) >= len(root_key) and path_key[:len(root_key)] == root_key


def _reject_inside_source(path: Path, source_identity: Path, *, what: str) -> None:
    if _inside_identity(_location_identity(path), source_identity):
        raise InstallError(f"Refusing {what} inside canonical skills source: {path}")


def _validate_skill_md(name: str, text: str) -> None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise InstallError(f"Invalid SKILL.md frontmatter: {name}")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration as exc:
        raise InstallError(f"Unterminated SKILL.md frontmatter: {name}") from exc
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip("\"'")
    if fields.get("name") != name:
        raise InstallError(f"SKILL.md name does not match directory: {name}")
    if not fields.get("description"):
        raise InstallError(f"SKILL.md description is missing: {name}")


def _check_generated_cache(directory: Path) -> None:
    """Ignore only standard bytecode caches backed by a regular source file."""
    for entry in directory.iterdir():
        if entry.is_symlink() or not entry.is_file() or entry.suffix != ".pyc":
            raise InstallError(f"Unexpected entry in generated Python cache: {entry}")
        try:
            source = Path(source_from_cache(str(entry)))
        except ValueError as exc:
            raise InstallError(f"Unexpected entry in generated Python cache: {entry}") from exc
        if source.parent != directory.parent or source.is_symlink() or not source.is_file():
            raise InstallError(f"Python cache has no regular source file: {entry}")


def discover_skills(source: Path, *, anchor: Path | None = None) -> tuple[SkillSource, ...]:
    source = _absolute(source)
    if source.is_symlink():
        raise InstallError(f"Canonical skills source must not be a symlink: {source}")
    if not source.is_dir():
        raise InstallError(f"Canonical skills source not found: {source}")
    _check_path(source, anchor or source.parent)
    skills: list[SkillSource] = []
    for child in sorted(source.iterdir(), key=lambda p: p.name):
        if child.is_symlink():
            raise InstallError(f"Canonical skills source contains a symlink: {child}")
        if not child.is_dir():
            continue
        skill_md = child / "SKILL.md"
        if skill_md.is_symlink():
            raise InstallError(f"SKILL.md must not be a symlink: {skill_md}")
        if not skill_md.exists():
            continue
        if not skill_md.is_file():
            raise InstallError(f"SKILL.md must be a regular file: {skill_md}")
        try:
            text = skill_md.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise InstallError(f"SKILL.md must be UTF-8: {skill_md}") from exc
        _validate_skill_md(child.name, text)
        files: dict[str, tuple[bytes, int]] = {}
        dirs: list[str] = []
        for entry in sorted(child.rglob("*"), key=lambda p: p.as_posix()):
            if entry.is_symlink():
                raise InstallError(f"Canonical skill contains a symlink: {entry}")
            relative_path = entry.relative_to(child)
            if "__pycache__" in relative_path.parts:
                if entry.name == "__pycache__":
                    if not entry.is_dir():
                        raise InstallError(f"Unexpected entry at Python cache path: {entry}")
                    _check_generated_cache(entry)
                # The cache directory was checked before its children in sorted traversal.
                continue
            relative = relative_path.as_posix()
            if entry.is_dir():
                dirs.append(relative)
            elif entry.is_file():
                mode = stat.S_IMODE(entry.stat().st_mode) & 0o777
                try:
                    data = entry.read_bytes()
                except OSError as exc:
                    raise InstallError(f"Cannot read canonical skill file: {entry}") from exc
                files[relative] = (data, mode)
            else:
                raise InstallError(f"Unsupported entry in canonical skill: {entry}")
        if "SKILL.md" not in files:
            raise InstallError(f"SKILL.md missing after traversal: {child}")
        skills.append(SkillSource(child.name, child, files, tuple(dirs)))
    if not skills:
        raise InstallError(f"No valid skills discovered in: {source}")
    return tuple(skills)


def _link_matches(link: Path, source: SkillSource) -> bool:
    if not link.is_symlink() or not link.exists():
        return False
    try:
        return link.resolve(strict=True) == source.path.resolve(strict=True)
    except OSError:
        return False


def _compare_existing_copy(destination: Path, skill: SkillSource) -> None:
    expected_dirs = set(skill.dirs)
    expected_files = skill.files
    for entry in destination.rglob("*"):
        relative = entry.relative_to(destination).as_posix()
        if entry.is_symlink():
            raise InstallError(f"Refusing symlink in skill destination: {entry}")
        if entry.is_dir():
            if relative not in expected_dirs:
                raise InstallError(f"Existing skill differs (extra directory): {entry}")
            continue
        if not entry.is_file():
            raise InstallError(f"Existing skill differs (unsupported file): {entry}")
        if relative not in expected_files:
            raise InstallError(f"Existing skill differs (custom file): {entry}")
        data, mode = expected_files[relative]
        try:
            actual = entry.read_bytes()
            actual_mode = stat.S_IMODE(entry.stat().st_mode) & 0o777
        except OSError as exc:
            raise InstallError(f"Existing skill differs (unreadable): {entry}") from exc
        if actual != data or actual_mode != mode:
            raise InstallError(f"Existing skill differs: {entry}")
    for relative in sorted(expected_dirs):
        path = destination / relative
        if path.is_symlink() or not path.is_dir():
            raise InstallError(f"Existing skill differs (missing directory): {path}")
    for relative in sorted(expected_files):
        path = destination / relative
        if path.is_symlink() or not path.is_file():
            raise InstallError(f"Existing skill differs (missing file): {path}")


def plan_install(source: Path, target: Path, *, link: bool = False,
                 anchor: Path | None = None) -> InstallPlan:
    source_root = _absolute(source)
    skills = discover_skills(source_root, anchor=source_root.parent)
    _check_planned_collisions(skills)
    source_identity = source_root.resolve(strict=True)
    target_path = _absolute(target)
    anchor_path = _absolute(anchor) if anchor is not None else Path(target_path.anchor)
    _check_path(target_path, anchor_path)
    _reject_inside_source(target_path, source_identity, what="install target")
    if target_path.exists() and not target_path.is_dir():
        raise InstallError(f"Existing target is not a directory: {target_path}")
    actions: list[tuple[str, SkillSource, Path]] = []
    for skill in skills:
        destination = target_path / skill.name
        _reject_inside_source(destination, source_identity, what="skill destination")
        if link:
            if destination.is_symlink():
                if not _link_matches(destination, skill):
                    raise InstallError(f"Existing link points elsewhere: {destination}")
                actions.append(("verify-link", skill, destination))
            elif destination.exists():
                raise InstallError(f"Existing local skill preserved: {destination}")
            else:
                _check_path(destination, anchor_path)
                actions.append(("link", skill, destination))
        else:
            _check_path(destination, anchor_path)
            if destination.is_symlink():
                raise InstallError(f"Refusing symlink in skill destination: {destination}")
            if destination.exists():
                if not destination.is_dir():
                    raise InstallError(f"Existing skill differs (not a directory): {destination}")
                _compare_existing_copy(destination, skill)
                actions.append(("verify-copy", skill, destination))
            else:
                actions.append(("copy", skill, destination))
    return InstallPlan(_absolute(source), target_path, anchor_path, link, skills, tuple(actions))


def execute_plan(plan: InstallPlan) -> list[Path]:
    target = plan.target
    if not target.exists():
        target.mkdir(parents=True, exist_ok=True)
    installed: list[Path] = []
    for action, skill, destination in plan.actions:
        if action == "link":
            destination.symlink_to(skill.path, target_is_directory=True)
            installed.append(destination)
        elif action == "verify-link":
            installed.append(destination)
        elif action == "copy":
            destination.mkdir(parents=True, exist_ok=True)
            for relative in skill.dirs:
                directory = destination / relative
                if not directory.exists():
                    directory.mkdir(parents=True, exist_ok=True)
            for relative in sorted(skill.files):
                data, mode = skill.files[relative]
                path = destination / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as handle:
                    handle.write(data)
                os.chmod(path, mode)
                installed.append(path)
        elif action == "verify-copy":
            for relative in sorted(skill.files):
                installed.append(destination / relative)
        else:  # pragma: no cover - guards internal plan consistency
            raise InstallError(f"Unknown install action: {action}")
    return installed


def install_skills(source: Path, target: Path, *, link: bool = False,
                   anchor: Path | None = None) -> list[Path]:
    return execute_plan(plan_install(source, target, link=link, anchor=anchor))


def verify_install(source: Path, target: Path, *, anchor: Path | None = None) -> list[Path]:
    source_root = _absolute(source)
    skills = discover_skills(source_root, anchor=source_root.parent)
    target_path = _absolute(target)
    anchor_path = _absolute(anchor) if anchor is not None else Path(target_path.anchor)
    _check_path(target_path, anchor_path)
    if not target_path.is_dir():
        raise InstallError(f"Installed skill directory not found: {target_path}")
    verified: list[Path] = []
    for skill in skills:
        destination = target_path / skill.name
        if destination.is_symlink():
            if not _link_matches(destination, skill):
                raise InstallError(f"Existing link points elsewhere: {destination}")
        elif destination.exists():
            _check_path(destination, anchor_path)
            if not destination.is_dir():
                raise InstallError(f"Installed skill differs (not a directory): {destination}")
            _compare_existing_copy(destination, skill)
        else:
            raise InstallError(f"Installed skill missing: {destination}")
        for relative in sorted(skill.files):
            path = destination / relative
            if not path.is_file():
                raise InstallError(f"Installed asset missing: {path}")
            verified.append(path)
    return verified


def resolve_target(workspace: Path, harness: str, target: Path | None) -> tuple[Path, Path]:
    if target is not None:
        target_path = _absolute(target)
        return target_path, Path(target_path.anchor)
    if harness == "hermes":
        raise InstallError("Hermes installs require an explicit --target skills directory; "
                           "no real profile is modified by default")
    workspace_path = _absolute(workspace)
    _check_path(workspace_path, Path(workspace_path.anchor))
    root = workspace_path.resolve()
    roots = {"codex": ".agents", "claude": ".claude", "opencode": ".opencode"}
    if harness not in roots:
        raise InstallError("Unsupported skill installation target")
    target_path = root / roots[harness] / "skills"
    _check_path(target_path, root)
    return target_path, root


def _display(paths: list[Path], base: Path | None) -> list[str]:
    output = []
    for path in paths:
        if base is not None:
            try:
                output.append(str(path.relative_to(base)))
                continue
            except ValueError:
                pass
        output.append(str(path))
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=REPOSITORY / "skills",
                        help="Canonical skills directory (default: repository skills/)")
    parser.add_argument("--workspace", type=Path, default=Path.cwd(),
                        help="Workspace root for codex/claude/opencode targets")
    parser.add_argument("--harness", choices=["codex", "claude", "opencode", "hermes"], default="codex",
                        help="Target interface; hermes requires --target")
    parser.add_argument("--target", type=Path,
                        help="Explicit skill directory for copies or links")
    parser.add_argument("--link", action="store_true",
                        help="Install explicit conflict-preserving links instead of copies")
    parser.add_argument("--check", action="store_true",
                        help="Validate canonical skill discovery and completeness without installing")
    parser.add_argument("--verify", type=Path, metavar="DIR",
                        help="Verify an installed directory contains complete matching skills")
    args = parser.parse_args(argv)
    try:
        if args.check:
            skills = discover_skills(args.source)
            files = sum(len(skill.files) for skill in skills)
            print(f"Validated {len(skills)} canonical skills ({files} files): "
                  + ", ".join(skill.name for skill in skills))
            return 0
        if args.verify is not None:
            verified = verify_install(args.source, args.verify)
            print(f"Verified {len(verified)} installed skill files in {_absolute(args.verify)}")
            return 0
        target, anchor = resolve_target(args.workspace, args.harness, args.target)
        paths = install_skills(args.source, target, link=args.link, anchor=anchor)
        base = anchor if args.target is None else None
        print("\n".join(_display(paths, base)))
        return 0
    except (InstallError, OSError) as exc:
        parser.exit(2, f"install-skills: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
