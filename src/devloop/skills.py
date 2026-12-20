"""Canonical DevLoop skills access and installation.

The Git ``skills/`` tree is the single source of truth. Source checkouts and
extracted sdists read it directly through their verified ``src/devloop``
layout; installed wheels always use their paired bundled installer engine and
``skill_assets/`` copy generated during the build, never unrelated ancestor
scripts or skills. Installation delegates to the standalone
``scripts/install_skills.py`` implementation so copies, links and conflict
checks share one code path.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import hashlib
import os
import sys

ROLES = {"planner": "devloop-plan", "implementer": "devloop-implement",
         "fallback": "devloop-implement", "reviewer": "devloop-review",
         "validator": "devloop-validate", "demo": "devloop-demo"}

# Canonical source and extracted sdists keep this false and use a verified
# source layout. setup.py's build_py rewrites this one explicit flag to true
# only in the transient build output, so an installed wheel never falls back
# to ancestor source-looking paths even if its bundled pair is absent/damaged.
_PACKAGED_WHEEL = False


def _layout():
    """Select one consistent (engine, skills) pair for this module location.

    A present bundled pair always wins, even when the package path looks like
    ``<root>/src/devloop/skills.py`` (for example a wheel installed with
    ``pip --target <root>/src``). A wheel (``_PACKAGED_WHEEL`` true) always
    requires its own complete pair and never falls back to ancestors, even
    when both bundle entries are absent. In source/sdist mode any present but
    incomplete pair also fails closed; dangling bundle entries count as
    present/incomplete. Only when both entries are absent outside wheel mode
    may a verified source/sdist layout select canonical files (no Git metadata
    is required, so an extracted sdist works).
    """
    here = Path(__file__).resolve()
    package = here.parent
    bundled_engine = package / "_install_skills_engine.py"
    bundled_skills = package / "skill_assets"
    engine_present = os.path.lexists(bundled_engine)
    skills_present = os.path.lexists(bundled_skills)
    engine_ok = bundled_engine.is_file()
    skills_ok = bundled_skills.is_dir()
    if engine_ok and skills_ok:
        return bundled_engine, bundled_skills
    if _PACKAGED_WHEEL or engine_present or skills_present:
        if not engine_ok:
            raise ValueError("Bundled canonical skill installer engine not found")
        raise ValueError("Bundled canonical skills source not found")
    if (here.parent.name == "devloop" and len(here.parents) >= 3
            and here.parents[1].name == "src"):
        root = here.parents[2]
        source_engine = root / "scripts" / "install_skills.py"
        source_skills = root / "skills"
        if (source_engine.is_file() and source_skills.is_dir()
                and (root / "pyproject.toml").is_file()):
            return source_engine, source_skills
    raise ValueError("Bundled canonical skill installer engine not found")


def _engine():
    engine_path, _ = _layout()
    spec = spec_from_file_location("devloop._install_skills_engine", engine_path)
    if spec is None or spec.loader is None:
        raise ValueError("Canonical skill installer implementation not found")
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(spec.name, None)
        raise
    return module


def _skills_source():
    _, source = _layout()
    return source


def names():
    return tuple(skill.name for skill in _engine().discover_skills(_skills_source()))


NAMES = names()


def assets(name):
    if name not in names():
        raise ValueError("Unknown skill")
    skill = next(skill for skill in _engine().discover_skills(_skills_source())
                 if skill.name == name)
    return {relative: data for relative, (data, _mode) in sorted(skill.files.items())}


def version(name):
    h = hashlib.sha256()
    for path, data in sorted(assets(name).items()):
        h.update(path.encode() + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()


def instruction(role):
    name = ROLES[role]
    return assets(name)["SKILL.md"].decode("utf-8")


def install(workspace, harness="codex", *, link=False, target=None):
    engine = _engine()
    target_path, anchor = engine.resolve_target(Path(workspace), harness,
                                                Path(target) if target is not None else None)
    paths = engine.install_skills(_skills_source(), target_path, link=link, anchor=anchor)
    root = Path(workspace).expanduser().resolve()
    result = []
    for path in paths:
        try:
            result.append(str(path.relative_to(root)))
        except ValueError:
            result.append(str(path))
    return result
