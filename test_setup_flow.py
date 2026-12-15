import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import discovery
import jobs
import setup_flow
from test_discovery import report


class SetupFlowTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.discovery_root = self.root / 'discovery'
        self.jobs_root = self.root / 'jobs'
        self.jobs = jobs.Jobs(self.jobs_root)
        for target, value in [('discovery.STATE', self.discovery_root), ('jobs.ROOT', self.jobs_root)]:
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.saved_report = report()
        discovery.save_report(self.saved_report, self.discovery_root)
        self.choices = {'a' * 32: dict(captured=100, volumes=['drive'], sources=['source'])}
        self.preferences = dict(projectRoot='', backupDestinations=[], coordinator='review',
                                interval='daily', hour=9, retentionDays=7,
                                automation=['assess', 'backup', 'archive', 'quarantine'], indexText=True)

    def test_save_and_reset_preserve_reports_and_jobs(self):
        self.assertIsNone(setup_flow.load()['preferences'])
        self.assertFalse(self.jobs_root.exists())
        self.jobs.set(peers={'b' * 32: 'peer-alias'})
        before = (self.jobs_root / 'jobs.sqlite').read_bytes()
        saved = setup_flow.save(self.choices, self.preferences)
        self.assertEqual(saved, setup_flow.load())
        self.assertEqual(saved['paired'], ['b' * 32])
        self.assertEqual(saved['preferences'], self.preferences)
        self.assertEqual(saved['inventory']['plan']['mode'], 'report-only')
        self.assertEqual(saved['inventory']['plan']['devices'], self.choices)
        discovery.configure({}, self.discovery_root)
        self.assertEqual(setup_flow.load()['preferences'], self.preferences)
        reset = setup_flow.reset()
        self.assertEqual(reset['inventory']['plan']['devices'], {})
        self.assertEqual(reset['inventory']['reports'], [self.saved_report])
        self.assertIsNone(reset['preferences'])
        self.assertEqual(reset['paired'], ['b' * 32])
        self.assertEqual((self.jobs_root / 'jobs.sqlite').read_bytes(), before)

    def test_invalid_or_stale_choices_leave_both_settings_intact(self):
        setup_flow.save(self.choices, self.preferences)
        path = self.discovery_root / 'plan.json'
        before = path.read_bytes()
        discovery.save_report(report(timestamp=200), self.discovery_root)
        for choices in (self.choices, {'b' * 32: {}}, {'a' * 32: None}):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                setup_flow.save(choices, dict(self.preferences, hour=12))
        self.assertEqual(path.read_bytes(), before)

    def test_invalid_preferences(self):
        invalid = (dict(hour=True), dict(hour=24), dict(retentionDays=6), dict(indexText=1),
                   dict(backupDestinations=['', '', '']), dict(automation=['delete']),
                   dict(automation=['backup', 'backup']), dict(coordinator='remote'),
                   dict(interval='hourly'), dict(extra='x'))
        for change in invalid:
            with self.subTest(change=change), self.assertRaises(ValueError):
                setup_flow.save(self.choices, dict(self.preferences, **change))
        self.assertIsNone(setup_flow.load()['preferences'])

    def test_local_directories_are_checked_and_may_become_disconnected(self):
        project = self.root / 'project'
        nested = project / 'nested'
        nested.mkdir(parents=True)
        backup = self.root / 'backup'
        backup.mkdir()
        preferences = dict(self.preferences, projectRoot=str(project), backupDestinations=[str(backup)])
        self.assertEqual(setup_flow.save(self.choices, preferences)['preferences'], preferences)
        backup.rmdir()
        self.assertEqual(setup_flow.load()['preferences'], preferences)
        for dest in (str(project), str(nested), str(backup), 'relative', '//unreachable/share'):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                setup_flow.save(self.choices, dict(preferences, backupDestinations=[dest]))

    def test_network_paths_rejected_before_directory_probe(self):
        with patch.object(Path, 'lstat') as probe, self.assertRaises(ValueError):
            setup_flow._directory('//unreachable/share')
        probe.assert_not_called()
        if os.name == 'nt':
            with patch('setup_flow._windows_local', return_value=False), patch.object(Path, 'lstat') as probe:
                with self.assertRaises(ValueError):
                    setup_flow._directory('Z:/remote/path')
            probe.assert_not_called()

    def test_redirected_directory_rejected(self):
        real = self.root / 'real'
        real.mkdir()
        link = self.root / 'link'
        try:
            link.symlink_to(real, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f'Directory symlinks unavailable: {exc}')
        with self.assertRaises(ValueError):
            setup_flow.save(self.choices, dict(self.preferences, projectRoot=str(link)))
