"""Portable, packaged DevLoop skill instructions."""
from importlib.resources import files
from pathlib import Path
import hashlib

NAMES = ("devloop-plan", "devloop-implement", "devloop-validate",
         "devloop-review", "devloop-demo", "devloop-retro", "devloop-ticket")
ROLES = {"planner": "devloop-plan", "implementer": "devloop-implement",
         "fallback": "devloop-implement", "reviewer": "devloop-review",
         "validator": "devloop-validate", "demo": "devloop-demo"}

def assets(name):
    if name not in NAMES:
        raise ValueError("Unknown skill")
    root = files("devloop").joinpath("skill_assets", name)
    def walk(node, prefix=""):
        for child in sorted(node.iterdir(), key=lambda x: x.name):
            path = prefix + child.name
            if child.is_dir():
                yield from walk(child, path + "/")
            elif child.name.endswith((".md", ".yaml")):
                yield path, child.read_bytes()
    result = dict(walk(root))
    if "SKILL.md" not in result:
        raise ValueError("Skill asset missing")
    return result

def version(name):
    h = hashlib.sha256()
    for path, data in sorted(assets(name).items()):
        h.update(path.encode() + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()

def instruction(role):
    name = ROLES[role]
    return assets(name)["SKILL.md"].decode("utf-8")

def install(workspace, harness="codex"):
    roots = {"codex": ".agents", "claude": ".claude"}
    if harness not in roots:
        raise ValueError("Unsupported skill installation target")
    root = Path(workspace).resolve()
    base = root / roots[harness] / "skills"
    targets = []
    for name in NAMES:
        for relative, data in assets(name).items():
            target = base / name / relative
            for parent in (target, *target.parents):
                if parent == root:
                    break
                if parent.is_symlink():
                    raise ValueError("Refusing symlink in skill destination")
            if not target.resolve().is_relative_to(root):
                raise ValueError("Unsafe skill destination")
            if target.exists() and (not target.is_file() or target.read_bytes() != data):
                raise ValueError(f"Existing skill differs: {target}")
            targets.append((target, data))
    for target, data in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("xb") as f:
                f.write(data)
    return [str(p.relative_to(root)) for p, _ in targets]
