"""Read-only ticket discovery from local project configuration (Python 3.11+)."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tomllib

ID = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+\Z")


def metadata(text):
    if not text.startswith("---\n"):
        return {}
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        raise ValueError("Unterminated task frontmatter")
    result = {}
    for line in parts[1].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t", "-")) or ":" not in line:
            raise ValueError("Task frontmatter must use scalar keys and inline depends_on")
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if key in result:
            raise ValueError("Duplicate task metadata key: " + key)
        if key == "depends_on":
            if not (value.startswith("[") and value.endswith("]")):
                raise ValueError("depends_on must be an inline list")
            value = [v.strip().strip("\"'") for v in value[1:-1].split(",") if v.strip()]
            if not all(ID.fullmatch(v) for v in value):
                raise ValueError("Invalid dependency ID")
        else:
            value = value.strip("\"'")
        result[key] = value
    return result


def read_note(path, root):
    path = path.resolve()
    if not path.is_relative_to(root):
        raise ValueError("Task note escapes configured root: " + str(path))
    data = path.read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest(),
            "metadata": metadata(data.decode("utf-8"))}


def resolve(config_path, ticket):
    if not ID.fullmatch(ticket):
        raise ValueError("Invalid ticket ID")
    with Path(config_path).open("rb") as handle:
        config = tomllib.load(handle)
    project = config["project"]
    root = Path(project["tasks_root"]).expanduser().resolve(strict=True)
    repository = Path(project["repository"]).expanduser().resolve(strict=True)
    workflow = Path(project["workflow"]).expanduser().resolve(strict=True)
    if not root.is_dir() or not repository.is_dir() or not workflow.is_relative_to(root):
        raise ValueError("Invalid project roots or workflow path")
    index = {}
    for path in sorted(root.rglob("*.md")):
        # Ignore evidence/support notes without an id; never follow symlink directories.
        if path.is_symlink() and not path.resolve().is_relative_to(root):
            raise ValueError("Markdown symlink escapes task root: " + str(path))
        text = path.read_text(encoding="utf-8")
        front = text.split("---\n", 2)[1] if text.startswith("---\n") and len(text.split("---\n", 2)) == 3 else ""
        if not re.search(r"^id:\s*", front, re.M):
            continue
        note = read_note(path, root)
        note_id = note["metadata"].get("id", "")
        if not ID.fullmatch(note_id):
            raise ValueError("Invalid note ID: " + str(path))
        key = note_id.upper()
        if key in index:
            raise ValueError("Ambiguous duplicate ticket ID: " + key)
        index[key] = note
    key = ticket.upper()
    if key not in index:
        raise ValueError("Unknown ticket ID: " + key)
    task = index[key]
    dependencies = []
    for dep in task["metadata"].get("depends_on", []):
        if dep.upper() not in index:
            raise ValueError("Missing dependency: " + dep)
        note = index[dep.upper()]
        dependencies.append({**note, "complete": note["metadata"].get("status") == "done"})
    subdir = project.get("artifact_subdir", "evidence")
    if not subdir or Path(subdir).is_absolute() or ".." in Path(subdir).parts:
        raise ValueError("artifact_subdir must stay beside the task")
    artifact = (Path(task["path"]).parent / subdir / key.lower()).resolve()
    if not artifact.is_relative_to(root):
        raise ValueError("Artifact destination escapes task root")
    return {"ticket": key, "repository": str(repository), "workflow": read_note(workflow, root),
            "task": task, "dependencies": dependencies, "artifact_directory": str(artifact),
            "routing": config.get("routing", {}), "readiness": "requires-coordinator-review",
            "incomplete_dependencies": [d["metadata"]["id"] for d in dependencies if not d["complete"]],
            "mode": "read-only-resolution", "feature_implementation_authorized": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("action", choices=["resolve"])
    parser.add_argument("ticket")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(resolve(args.config, args.ticket), indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"ticket: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
