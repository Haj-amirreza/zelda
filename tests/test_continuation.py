"""Continuation must detect drift and incomplete saves without rewriting work."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from scripts.resume import CURRENT, REGISTRY, SNAPSHOT, check_saved, sync_resume, validate_registry


class ContinuationChecks(unittest.TestCase):
    def fixture(self, root):
        (root / 'docs/continuation').mkdir(parents=True)
        (root / 'docs/continuation/runbook.md').write_text('Read existing evidence before building.\n')
        (root / 'src').mkdir()
        (root / 'src/engine.py').write_text('preserved_source = True\n')
        task = {'id':'R01', 'title':'Recover source', 'status':'ready',
                'runbook':'docs/continuation/runbook.md', 'depends_on':[], 'read_first':[],
                'inputs':['saved evidence'], 'outputs':['recoverable source'],
                'validation':['compare actual hashes'], 'evidence':[],
                'last_detail':'Source missing; prior output retained.',
                'next_action':'Inspect saved history before reconstructing.',
                'reviewed_at_utc':'2026-10-27T00:00:00+00:00'}
        registry = {'format':'ootfa-continuation-v1', 'active_task':'R01', 'gates':{}, 'tasks':[task]}
        (root / REGISTRY).write_text(json.dumps(registry))
        state = {'updated_at_utc':'2026-10-27T00:00:00+00:00', 'translation_coverage':{'draft':2114,'completed':0,'missing':0}}
        return registry, state

    def test_fresh_check_is_read_only_and_needs_no_private_rom(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry, state = self.fixture(root)
            sync_resume(root, state)
            before = {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            self.assertEqual(check_saved(root, registry, state), [])
            after = {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            self.assertEqual(before, after)
            self.assertEqual(state['execution_plan']['next_task'], 'R01')
            self.assertEqual(state['next_step'], registry['tasks'][0]['next_action'])

    def test_changed_added_and_deleted_source_are_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry, state = self.fixture(root)
            sync_resume(root, state)
            (root / 'src/engine.py').unlink()
            (root / 'src/new_engine.py').write_text('new_source = True\n')
            errors = '\n'.join(check_saved(root, registry, state))
            self.assertIn('src/engine.py', errors)
            self.assertIn('src/new_engine.py', errors)

    def test_tampered_current_and_partial_save_are_detected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry, state = self.fixture(root)
            sync_resume(root, state)
            (root / CURRENT).write_text('Incorrect continuation')
            state['updated_at_utc'] = 'later checkpoint not saved completely'
            errors = '\n'.join(check_saved(root, registry, state))
            self.assertIn('Generated current instructions', errors)
            self.assertIn('different checkpoints', errors)

    def test_wrong_active_action_and_dependency_cycle_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry, state = self.fixture(root)
            sync_resume(root, state)
            state['next_step'] = 'Repeat already-completed work'
            self.assertTrue(any('next_step' in x for x in check_saved(root, registry, state)))
            other = deepcopy(registry['tasks'][0])
            other['id'] = 'R02'
            other['depends_on'] = ['R01']
            registry['tasks'][0]['depends_on'] = ['R02']
            registry['tasks'].append(other)
            self.assertTrue(any('cycle' in x for x in validate_registry(root, registry)))

    def test_invalid_registry_does_not_publish_a_new_summary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry, state = self.fixture(root)
            registry['tasks'][0]['status'] = 'completed'
            (root / REGISTRY).write_text(json.dumps(registry))
            with self.assertRaises(ValueError):
                sync_resume(root, state)
            self.assertFalse((root / CURRENT).exists())
            self.assertFalse((root / SNAPSHOT).exists())

    def test_state_edits_and_malformed_snapshot_cannot_look_fresh(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry, state = self.fixture(root)
            sync_resume(root, state)
            state['translation_coverage']['completed'] = 2114
            self.assertTrue(any('Project state changed' in x for x in check_saved(root, registry, state)))
            saved = json.loads((root / SNAPSHOT).read_text())
            saved['format'] = 'unrelated-format'
            (root / SNAPSHOT).write_text(json.dumps(saved))
            self.assertTrue(any('snapshot format' in x for x in check_saved(root, registry, state)))

    def test_malformed_cards_return_errors_without_touching_saved_work(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry, state = self.fixture(root)
            registry['tasks'][0]['depends_on'] = None
            self.assertTrue(any('depends_on' in x for x in validate_registry(root, registry)))
            self.assertTrue(validate_registry(root, ['wrong shape']))
            self.assertFalse((root / CURRENT).exists())


if __name__ == '__main__':
    unittest.main()
