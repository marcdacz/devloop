#!/usr/bin/env python3
"""Synchronize an explicitly registered workflow into managed file blocks.

Registry JSON: {"source": "/absolute/AGENTS.md", "targets": [{"path":
"/absolute/AGENTS.md", "discovery": "description"}], "state": "/absolute/state.json"}.
No target is inferred. First installation requires --apply --install.
"""
import argparse
import difflib
import hashlib
import fcntl
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import secrets

BEGIN = b'<!-- devloop:workflow begin -->\n'
END = b'<!-- devloop:workflow end -->\n'
PARENTS = {}

class Conflict(Exception):
    pass

def digest(data):
    return hashlib.sha256(data).hexdigest()

def safe_path(value):
    path = Path(value)
    if '..' in path.parts or str(path) != value:
        raise Conflict(f'non-canonical path refused: {path}')
    if not path.is_absolute():
        raise Conflict(f'path must be absolute: {path}')
    for part in (path, *path.parents):
        if part.is_symlink():
            raise Conflict(f'symlink refused: {part}')
    return path

def read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None

def parent_fd(path):
    safe_path(str(path))
    before = path.parent.stat()
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    actual = os.fstat(fd)
    identity = (actual.st_dev, actual.st_ino)
    if (before.st_dev, before.st_ino) != identity or PARENTS.get(path.parent) != identity:
        os.close(fd)
        raise Conflict(f'parent changed: {path}')
    return fd

def read_at(fd, name):
    try:
        file_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(file_fd, 'rb') as stream:
        return stream.read()

def atomic(path, data, expected, restored_mode=None):
    fd = parent_fd(path)
    name = '.devloop-' + secrets.token_hex(16)
    try:
        if read_at(fd, path.name) != expected:
            raise Conflict(f'concurrent change: {path}')
        try:
            existing = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            mode = stat.S_IMODE(existing.st_mode)
        except FileNotFoundError:
            mode = 0o600
        if restored_mode is not None:
            mode = restored_mode
        file_fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=fd)
        with os.fdopen(file_fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        if read_at(fd, path.name) != expected:
            raise Conflict(f'concurrent change: {path}')
        os.replace(name, path.name, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(name, dir_fd=fd)
        except FileNotFoundError:
            pass
        os.close(fd)

def remove(path, expected):
    fd = parent_fd(path)
    try:
        if read_at(fd, path.name) != expected:
            raise Conflict(f'concurrent change: {path}')
        os.unlink(path.name, dir_fd=fd)
        os.fsync(fd)
    finally:
        os.close(fd)

def block(data):
    if BEGIN in data or END in data:
        raise Conflict('source contains managed marker')
    return BEGIN + data.rstrip(b'\n') + b'\n' + END

def replace(old, content, install):
    data = old or b''
    if data.count(BEGIN) != data.count(END) or data.count(BEGIN) > 1:
        raise Conflict('invalid or duplicate managed markers')
    if BEGIN not in data:
        if not install:
            raise Conflict('target is not installed; use --install')
        return data + (b'\n' if data and not data.endswith(b'\n') else b'') + content
    start = data.index(BEGIN)
    end = data.index(END)
    if end < start:
        raise Conflict('reversed managed markers')
    return data[:start] + content + data[end + len(END):]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    for name in ('check', 'dry-run', 'apply', 'verify', 'rollback', 'recover'):
        group.add_argument('--' + name, action='store_true')
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--expected-registry-hash', help='refuse changed registry')
    parser.add_argument('--expected-hash', help='refuse a source different from this validated SHA-256')
    args = parser.parse_args()
    try:
        registry_path = safe_path(args.registry)
        registry_lock = registry_path.open('rb')
        fcntl.flock(registry_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        registry_bytes = registry_lock.read()
        if args.expected_registry_hash and digest(registry_bytes) != args.expected_registry_hash:
            raise Conflict('registry changed since validation')
        registry = json.loads(registry_bytes)
        source = safe_path(registry['source'])
        state_path = safe_path(registry['state'])
        source_bytes = source.read_bytes()
        if args.expected_hash and digest(source_bytes) != args.expected_hash:
            raise Conflict('source changed since validation')
        content = block(source_bytes)
        old_state_bytes = read(state_path)
        state = json.loads(old_state_bytes) if old_state_bytes else {}
        targets = registry['targets']
        if len(targets) != 1:
            raise Conflict('exactly one target per registry is required for safe recovery')
        paths = [safe_path(t['path']) for t in targets]
        if len(set(paths)) != len(paths) or source in paths or state_path in paths or registry_path in paths or state_path == registry_path or source == state_path:
            raise Conflict('overlapping registry paths')
        existing = [p for p in (registry_path, source, state_path, *paths) if p.exists()]
        identities = [(p.stat().st_dev, p.stat().st_ino) for p in existing]
        if len(identities) != len(set(identities)):
            raise Conflict('registry paths alias the same file')
        for path in (state_path, *paths):
            safe_path(str(path.parent))
            info = path.parent.stat()
            PARENTS[path.parent] = (info.st_dev, info.st_ino)
        pending = state.get('__pending__')
        if pending:
            if not args.recover:
                raise Conflict('unfinished transaction; use --recover')
            pending_path = safe_path(pending['path'])
            if len(registry['targets']) != 1 or pending_path != safe_path(registry['targets'][0]['path']):
                raise Conflict('pending target does not match registry')
            before = None if pending['before'] is None else bytes.fromhex(pending['before'])
            after = None if pending['after'] is None else bytes.fromhex(pending['after'])
            current = read(pending_path)
            if current != before and current != after:
                raise Conflict('recovery conflict: target has changed')
            if current is not None:
                current_mode = stat.S_IMODE(pending_path.stat().st_mode)
                allowed_modes = set()
                if current == before:
                    allowed_modes.add(pending['before_mode'])
                if current == after:
                    allowed_modes.add(pending['after_mode'])
                if current_mode not in allowed_modes:
                    raise Conflict('recovery conflict: target mode changed')
            # Restore the original target and ownership state; never discard edits.
            if current != before:
                if before is None:
                    remove(pending_path, current)
                else:
                    atomic(pending_path, before, current, pending.get('before_mode'))
            state.pop('__pending__')
            atomic(state_path, (json.dumps(state, indent=2) + '\n').encode(), old_state_bytes)
            print('recovered interrupted transaction')
            return 0
        if args.recover:
            print('no pending transaction')
            return 0
        changes = []
        print(f'source sha256 {digest(source_bytes)}')
        for target, path in zip(targets, paths):
            if not target.get('discovery'):
                raise Conflict(f'missing discovery description: {path}')
            before = read(path)
            entry = state.get(str(path))
            if entry and before is not None and stat.S_IMODE(path.stat().st_mode) != entry.get('installed_mode'):
                raise Conflict(f'owned target mode changed: {path}')
            if entry and before is None:
                raise Conflict(f'owned target missing: {path}')
            if args.rollback:
                if not entry or before is None or digest(before) != entry['installed_hash']:
                    raise Conflict(f'rollback conflict: {path}')
                after = None if entry.get('previous_missing') else bytes.fromhex(entry['previous_hex'])
            else:
                after = replace(before, content, args.install or args.check or args.dry_run or args.verify)
                if entry and before is not None and digest(before) != entry['installed_hash']:
                    # Unmanaged text may change, but managed content must remain the last installed block.
                    previous_block = bytes.fromhex(entry['block_hex'])
                    if previous_block not in before:
                        raise Conflict(f'managed block changed: {path}')
                if before is not None and not entry and BEGIN in before:
                    raise Conflict(f'unowned managed block: {path}')
            changes.append((path, before, after))
            print(f'{path}: {"current" if before == after else "drift"} (discovery: {target["discovery"]})')
            if args.dry_run:
                print(''.join(difflib.unified_diff((before or b'').decode().splitlines(True), after.decode().splitlines(True), fromfile=str(path), tofile=str(path))))
        if args.check or args.verify:
            if any(before != after for _, before, after in changes):
                return 1
            if args.verify:
                print('Bytes verified; discovery description is not a live harness proof.')
        if args.apply or args.rollback:
            path, before, after = changes[0]
            if before != after:
                pending_state = dict(state)
                pending_state['__pending__'] = {
                    'path': str(path),
                    'before': None if before is None else before.hex(),
                    'after': None if after is None else after.hex(),
                    'before_mode': stat.S_IMODE(path.stat().st_mode) if before is not None else None,
                    'after_mode': (state[str(path)].get('previous_mode') if args.rollback else (stat.S_IMODE(path.stat().st_mode) if before is not None else 0o600)) if after is not None else None,
                }
                pending_bytes = (json.dumps(pending_state, indent=2) + '\n').encode()
                atomic(state_path, pending_bytes, old_state_bytes)
                if after is None:
                    remove(path, before)
                else:
                    restored_mode = state[str(path)].get('previous_mode') if args.rollback else None
                    atomic(path, after, before, restored_mode)
                if args.rollback:
                    previous = state[str(path)].get('previous_entry')
                    if previous is None:
                        state.pop(str(path), None)
                    else:
                        state[str(path)] = previous
                else:
                    prior_entry = state.get(str(path))
                    state[str(path)] = {'installed_mode': stat.S_IMODE(path.stat().st_mode), 'previous_entry': prior_entry, 'previous_mode': pending_state['__pending__']['before_mode'], 'installed_hash': digest(after), 'previous_hex': (before or b'').hex(), 'previous_missing': before is None, 'block_hex': content.hex()}
                atomic(state_path, (json.dumps(state, indent=2) + '\n').encode(), pending_bytes)
        return 0
    except (Conflict, OSError, ValueError, KeyError, TypeError) as exc:
        print(f'workflow sync: {exc}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    sys.exit(main())
