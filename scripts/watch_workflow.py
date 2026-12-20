#!/usr/bin/env python3
"""Poll an explicitly configured checkout; validate before syncing changes.

Run under a user-managed service. This script does not install or start one.
"""
import argparse
import fcntl
import os
import tempfile
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', required=True)
    parser.add_argument('--interval', type=float, default=5)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    if args.interval < 1:
        parser.error('interval must be at least one second')
    registry = Path(args.registry).resolve(strict=True)
    registry_bytes = registry.read_bytes()
    registry_hash = hashlib.sha256(registry_bytes).hexdigest()
    data = json.loads(registry_bytes)
    source = Path(data['source'])
    checkout = source.parent.parent
    script = checkout / 'scripts' / 'sync_workflow.py'
    if source != checkout / 'workflow' / 'AGENTS.md' or not script.is_file():
        parser.error('source must be workflow/AGENTS.md in the designated checkout')
    seen = None
    while True:
        try:
            current = hashlib.sha256(source.read_bytes()).hexdigest()
            if hashlib.sha256(registry.read_bytes()).hexdigest() != registry_hash:
                print('registry changed; restart watcher after review', file=sys.stderr, flush=True)
                return 1
            check = subprocess.run([sys.executable, str(script), '--registry', str(registry), '--check', '--expected-registry-hash', registry_hash], stdout=subprocess.DEVNULL, check=False)
            if check.returncode == 2:
                return 1
            if seen is None and check.returncode == 0:
                seen = current
            if current != seen or check.returncode == 1:
                # Debounce and retry failures on later iterations.
                time.sleep(args.interval)
                if hashlib.sha256(source.read_bytes()).hexdigest() != current:
                    if args.once:
                        return 1
                    continue
                lock_name = 'devloop-validation-' + hashlib.sha256(str(checkout).encode()).hexdigest() + '.lock'
                lock_path = Path(tempfile.gettempdir()) / lock_name
                lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
                try:
                    fcntl.flock(lock_fd, fcntl.LOCK_EX)
                    if hashlib.sha256(source.read_bytes()).hexdigest() != current:
                        if args.once:
                            return 1
                        continue
                    result = subprocess.run(['make', 'validate', f'PYTHON={sys.executable}'], cwd=checkout, check=False)
                finally:
                    os.close(lock_fd)
                if result.returncode == 0:
                    result = subprocess.run([sys.executable, str(script), '--registry', str(registry), '--apply', '--expected-hash', current, '--expected-registry-hash', registry_hash], check=False)
                if result.returncode == 0:
                    seen = current
                else:
                    print('validation or synchronization failed; will retry', file=sys.stderr, flush=True)
                    if args.once:
                        return 1
            if args.once:
                return 0
        except OSError as exc:
            print(f'workflow watcher: {exc}', file=sys.stderr, flush=True)
            if args.once:
                return 1
        time.sleep(args.interval)

if __name__ == '__main__':
    sys.exit(main())
