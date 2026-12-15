from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import connectors
import discovery
import quick22
import setup_flow


class QuickConnectionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / 'discovery'
        self.device = dict(id='a' * 32, name='local', system='Windows', fallback=False)
        self.codex = dict(id='codex', tool='Codex', profile='Default',
                          path=str(self.root / 'sessions'), capability='transcripts', status='detected')
        self.t3 = dict(self.codex, id='t3', tool='T3', capability='inventory')
        self.cursor = dict(self.codex, id='cursor', tool='Cursor', capability='inventory')
        self.offline = dict(self.codex, id='offline', status='unavailable')
        self.rows = [self.codex, self.t3, self.cursor, self.offline]
        self.probe = self.start_patch('sources.discover', return_value=(self.rows, ['unavailable']))
        self.start_patch('volumes.discover', return_value=([], []))
        self.start_patch('discovery.STATE', self.root)
        self.start_patch('discovery.device', return_value=self.device)
        self.start_patch('jobs.ROOT', self.root.parent / 'jobs')

    def start_patch(self, target, *args, **kwargs):
        patcher = patch(target, *args, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_options_only_offer_supported_detected_profiles_without_writing(self):
        result = quick22.options()
        self.assertEqual(result['issues'], 1)
        self.assertEqual([row['id'] for row in result['profiles']], ['codex', 't3'])
        self.assertEqual(set(result['profiles'][0]), {'id', 'tool', 'profile', 'path'})
        self.assertFalse(self.root.exists())

    def test_saved_choices_are_trusted_without_authorizing_other_profiles(self):
        quick22.save(['codex'])
        self.assertEqual(connectors.trusted(['codex']), [self.codex])
        with self.assertRaises(PermissionError):
            connectors.trusted(['t3'])
        preferences = setup_flow.load()['preferences']
        self.assertEqual(preferences['interval'], 'manual')
        self.assertEqual(preferences['automation'], [])
        self.assertFalse((self.root.parent / 'jobs').exists())

    def test_duplicate_and_unsupported_choices_do_not_write(self):
        for selection in ([], ['codex', 'codex'], [['codex']]):
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                quick22.save(selection)
        for selection in (['cursor'], ['offline']):
            with self.subTest(selection=selection), self.assertRaises(PermissionError):
                quick22.save(selection)
        self.assertFalse(self.root.exists())

    def test_source_disappearance_between_options_and_consent_is_rejected(self):
        self.assertEqual(quick22.options()['profiles'][0]['id'], 'codex')
        self.probe.return_value = ([self.t3], [])
        with self.assertRaises(PermissionError):
            quick22.save(['codex'])
        self.assertFalse(self.root.exists())

    def test_existing_plan_is_preserved_byte_for_byte(self):
        quick22.save(['codex'])
        before = {path.name: path.read_bytes() for path in self.root.iterdir()}
        with self.assertRaises(PermissionError):
            quick22.save(['t3'])
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.root.iterdir()})

    def test_existing_report_drift_refuses_consent_without_overwriting(self):
        old = discovery.inspect()
        discovery.save_report(old, self.root)
        path = self.root / (self.device['id'] + '.json')
        before = path.read_bytes()
        self.probe.return_value = ([dict(self.codex, path='changed')], [])
        with self.assertRaises(PermissionError):
            quick22.save(['codex'])
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.root / 'plan.json').exists())


if __name__ == '__main__':
    unittest.main()
