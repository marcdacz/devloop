import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/sync_workflow.py'

class WorkflowSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.source = root / 'source'
        self.target = root / 'target'
        self.state = root / 'state'
        self.registry = root / 'registry'
        self.source.write_text('workflow one\n')
        self.target.write_text('personal rules\n')
        self.target.chmod(0o640)
        self.registry.write_text(json.dumps({'source': str(self.source), 'state': str(self.state), 'targets': [{'path': str(self.target), 'discovery': 'test fixture'}]}))

    def run_sync(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), '--registry', str(self.registry), *args], capture_output=True, text=True)

    def test_apply_idempotent_drift_and_rollback(self):
        self.assertEqual(self.run_sync('--apply').returncode, 2)
        self.assertEqual(self.run_sync('--dry-run').returncode, 0)
        self.assertEqual(self.target.read_text(), 'personal rules\n')
        self.assertEqual(self.run_sync('--apply', '--install').returncode, 0)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o640)
        self.assertEqual(self.run_sync('--verify').returncode, 0)
        self.assertEqual(self.run_sync('--apply').returncode, 0)
        self.source.write_text('workflow two\n')
        self.assertEqual(self.run_sync('--check').returncode, 1)
        self.assertEqual(self.run_sync('--apply').returncode, 0)
        self.assertEqual(self.run_sync('--rollback').returncode, 0)
        self.assertIn('workflow one', self.target.read_text())

    def test_recovery_preserves_unrelated_edits(self):
        before = self.target.read_bytes()
        after = b'partly installed'
        self.state.write_text(json.dumps({'__pending__': {'path': str(self.target), 'before': before.hex(), 'after': after.hex(), 'before_mode': 0o640, 'after_mode': 0o640}}))
        self.target.write_bytes(after)
        self.assertEqual(self.run_sync('--check').returncode, 2)
        self.assertEqual(self.run_sync('--recover').returncode, 0)
        self.assertEqual(self.target.read_bytes(), before)
        self.state.write_text(json.dumps({'__pending__': {'path': str(self.target), 'before': before.hex(), 'after': after.hex(), 'before_mode': 0o640, 'after_mode': 0o640}}))
        self.target.write_text('user edit')
        self.assertEqual(self.run_sync('--recover').returncode, 2)
        self.assertEqual(self.target.read_text(), 'user edit')

    def test_rollback_restores_ownership_and_mode(self):
        self.assertEqual(self.run_sync('--apply', '--install').returncode, 0)
        self.source.write_text('next\n')
        self.assertEqual(self.run_sync('--apply').returncode, 0)
        self.assertEqual(self.run_sync('--rollback').returncode, 0)
        self.assertEqual(self.run_sync('--apply').returncode, 0)
        self.assertEqual(self.run_sync('--rollback').returncode, 0)
        self.assertEqual(self.run_sync('--rollback').returncode, 0)
        self.assertEqual(self.target.read_text(), 'personal rules\n')
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o640)

    def test_missing_owned_target_and_registry_binding(self):
        self.assertEqual(self.run_sync('--apply', '--install').returncode, 0)
        self.target.unlink()
        self.assertEqual(self.run_sync('--apply', '--install').returncode, 2)
        self.assertEqual(self.run_sync('--apply', '--expected-registry-hash', 'bad').returncode, 2)

    def test_recovery_refuses_mode_change(self):
        before = self.target.read_bytes()
        after = b'installed'
        self.state.write_text(json.dumps({'__pending__': {'path': str(self.target), 'before': before.hex(), 'after': after.hex(), 'before_mode': 0o640, 'after_mode': 0o640}}))
        self.target.write_bytes(after)
        self.target.chmod(0o600)
        self.assertEqual(self.run_sync('--recover').returncode, 2)
        self.assertEqual(self.target.read_bytes(), after)

    def test_mode_change_is_conflict(self):
        self.assertEqual(self.run_sync('--apply', '--install').returncode, 0)
        self.target.chmod(0o600)
        self.assertEqual(self.run_sync('--check').returncode, 2)
        self.assertEqual(self.run_sync('--rollback').returncode, 2)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)

    def test_hard_link_alias_refused(self):
        self.target.unlink()
        os.link(self.source, self.target)
        self.assertEqual(self.run_sync('--apply', '--install').returncode, 2)

    def test_conflict_and_symlink(self):
        self.assertEqual(self.run_sync('--apply', '--install').returncode, 0)
        self.target.write_text(self.target.read_text().replace('workflow one', 'user edit'))
        self.assertEqual(self.run_sync('--apply').returncode, 2)
        self.assertEqual(self.run_sync('--rollback').returncode, 2)
        self.target.unlink()
        self.target.symlink_to(self.source)
        self.assertEqual(self.run_sync('--check').returncode, 2)

if __name__ == '__main__':
    unittest.main()
