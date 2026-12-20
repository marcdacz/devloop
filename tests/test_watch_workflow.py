import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class WatchTests(unittest.TestCase):
    def test_watcher_validates_then_updates_and_stops_on_failure(self):
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as temp:
            root = Path(temp)
            (root / 'workflow').mkdir()
            (root / 'scripts').mkdir()
            source = root / 'workflow' / 'AGENTS.md'
            source.write_text('first\n')
            shutil.copy(ROOT / 'scripts/sync_workflow.py', root / 'scripts/sync_workflow.py')
            target = root / 'target'
            target.write_text('personal\n')
            registry = root / 'registry.json'
            registry.write_text(json.dumps({'source': str(source), 'state': str(root / 'state'), 'targets': [{'path': str(target), 'discovery': 'fixture'}]}))
            sync = [sys.executable, str(root / 'scripts/sync_workflow.py'), '--registry', str(registry)]
            self.assertEqual(subprocess.run(sync + ['--apply', '--install'], capture_output=True).returncode, 0)
            (root / 'Makefile').write_text(f'validate:\n\t@test "$(PYTHON)" = "{sys.executable}"\n')
            watch = [sys.executable, str(ROOT / 'scripts/watch_workflow.py'), '--registry', str(registry), '--once', '--interval', '1']
            (root / 'Makefile').write_text('validate:\n\t@false\n')
            self.assertEqual(subprocess.run(watch, capture_output=True).returncode, 0)
            (root / 'Makefile').write_text(f'validate:\n\t@test "$(PYTHON)" = "{sys.executable}"\n')
            source.write_text('second\n')
            self.assertEqual(subprocess.run(watch, capture_output=True).returncode, 0)
            self.assertIn('second', target.read_text())
            (root / 'Makefile').write_text('validate:\n\t@false\n')
            source.write_text('third\n')
            self.assertEqual(subprocess.run(watch, capture_output=True).returncode, 1)
            self.assertNotIn('third', target.read_text())

    def test_watchers_serialize_validation(self):
        with tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve()) as temp:
            root = Path(temp)
            (root / 'workflow').mkdir()
            (root / 'scripts').mkdir()
            source = root / 'workflow' / 'AGENTS.md'
            source.write_text('first\n')
            shutil.copy(ROOT / 'scripts/sync_workflow.py', root / 'scripts/sync_workflow.py')
            registries = []
            for number in range(2):
                target = root / f'target{number}'
                target.write_text('personal\n')
                registry = root / f'registry{number}'
                registry.write_text(json.dumps({'source': str(source), 'state': str(root / f'state{number}'), 'targets': [{'path': str(target), 'discovery': 'fixture'}]}))
                subprocess.run([sys.executable, str(root / 'scripts/sync_workflow.py'), '--registry', str(registry), '--apply', '--install'], check=True, capture_output=True)
                registries.append(registry)
            (root / 'Makefile').write_text('validate:\n\t@mkdir active && sleep 1 && rmdir active\n')
            source.write_text('second\n')
            processes = [subprocess.Popen([sys.executable, str(ROOT / 'scripts/watch_workflow.py'), '--registry', str(registry), '--once', '--interval', '1'], stdout=subprocess.PIPE, stderr=subprocess.PIPE) for registry in registries]
            for process in processes:
                stdout, stderr = process.communicate(timeout=15)
                self.assertEqual(process.returncode, 0, (stdout, stderr))
            self.assertTrue(all('second' in (root / f'target{number}').read_text() for number in range(2)))

if __name__ == '__main__':
    unittest.main()
