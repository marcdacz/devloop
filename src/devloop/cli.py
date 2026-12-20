"""DevLoop skills CLI.

Orchestration belongs to the consuming agent harness; the legacy workflow
commands were removed. Canonical skills are discovered dynamically from the
Git skills/ tree (or the transient wheel copy).
"""
import argparse
import json
from pathlib import Path

from .skills import install, names, version


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="devloop",
        description="List or install canonical DevLoop skills. "
                    "Orchestration commands were removed; see README.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    skills = sub.add_parser("skills", help="List skill versions or install skill files")
    skills.add_argument("action", choices=["list", "install"])
    skills.add_argument("--harness", choices=["codex", "claude", "hermes"], default="codex")
    skills.add_argument("--target", type=Path,
                        help="Explicit skills directory; required for Hermes")
    skills.add_argument("--link", action="store_true",
                        help="Install explicit conflict-preserving links instead of copies")
    args = parser.parse_args(argv)
    try:
        if args.action == "list":
            print(json.dumps({name: version(name) for name in names()}, indent=2))
        else:
            print("\n".join(install(Path.cwd(), args.harness, link=args.link,
                                    target=args.target)))
        return 0
    except (OSError, ValueError) as exc:
        parser.exit(2, f"devloop: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
