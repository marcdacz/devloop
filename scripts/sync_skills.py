#!/usr/bin/env python3
"""Refresh packaged skills; optionally install live links into a local skill directory."""
import argparse
from pathlib import Path
import shutil
import sys

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / 'src'))
from devloop.skills import NAMES


def sync(repository, local=None):
    repository = Path(repository).resolve()
    canonical = repository / 'skills'
    packaged = repository / 'src/devloop/skill_assets'
    links = []
    if local is not None:
        local = Path(local).expanduser().absolute()
        # Explicit development links; regular DevLoop workspace installs remain
        # copies and retain their existing symlink/conflict rejection behavior.
        if local.is_symlink() or any(p.is_symlink() for p in local.parents):
            raise ValueError('Local skill directory must not traverse symlinks')
        for name in NAMES:
            source, target = canonical / name, local / name
            if target.is_symlink():
                if target.resolve() != source.resolve():
                    raise ValueError(f'Existing link points elsewhere: {target}')
            elif target.exists():
                raise ValueError(f'Existing local skill preserved: {target}')
            links.append((source, target))
    # Preflight all sources/destinations before any writes.
    copies = []
    for name in NAMES:
        source = canonical / name
        if source.is_symlink() or not (source / 'SKILL.md').is_file():
            raise ValueError(f'Invalid canonical skill: {source}')
        for entry in source.rglob('*'):
            if entry.is_symlink():
                raise ValueError(f'Canonical skill contains a symlink: {entry}')
            if entry.is_file():
                target = packaged / name / entry.relative_to(source)
                for parent in (target, *target.parents):
                    if parent == repository:
                        break
                    if parent.is_symlink():
                        raise ValueError(f'Packaged destination contains a symlink: {parent}')
                if target.exists() and not target.is_file():
                    raise ValueError(f'Invalid packaged destination: {target}')
                copies.append((entry, target))
        expected = {p.relative_to(source) for p in source.rglob('*') if p.is_file()}
        destination = packaged / name
        if destination.exists():
            extras = {p.relative_to(destination) for p in destination.rglob('*') if p.is_file()} - expected
            if extras:
                raise ValueError(f'Stale packaged files require explicit reconciliation: {name}: {sorted(map(str, extras))}')
    for source, target in copies:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or source.read_bytes() != target.read_bytes():
            shutil.copyfile(source, target)
    for source, target in links:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_symlink():
            target.symlink_to(source, target_is_directory=True)
    return len(copies), len(links)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--link-local', type=Path, metavar='SKILLS_DIR',
                        help='Install live development links; refuse existing directories or unrelated links')
    args = parser.parse_args()
    try:
        count, links = sync(REPOSITORY, args.link_local)
    except (OSError, ValueError) as exc:
        parser.exit(2, f'sync-skills: {exc}\n')
    print(f'Synchronized {count} packaged files; verified {links} live skill links')


if __name__ == '__main__':
    main()
