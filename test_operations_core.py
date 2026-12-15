from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import batches
import jobs
import survey


LOCAL = 'a' * 32
PEER = 'b' * 32
OTHER = 'c' * 32


class OperationsTestCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()


class JobTests(OperationsTestCase):
    def setUp(self):
        super().setUp()
        self.jobs = jobs.Jobs(self.root)
        self.inventory = {'plan': {'devices': {LOCAL: {}, PEER: {}}}}
        self.report = {'files': 1, 'errors': 0, 'skipped': 0, 'unknown': 0, 'complete': True}

    def test_paused_and_disabled_jobs_never_inspect_devices(self):
        with patch.object(jobs.discovery, 'inventory') as inventory:
            self.assertEqual(self.jobs.run(), 'not due')
            self.jobs.set(paused=True)
            self.assertEqual(self.jobs.run(manual=True), 'paused')
            inventory.assert_not_called()
        self.assertEqual(self.jobs.history(), [])

    def test_offline_peer_is_partial_and_local_work_is_journaled(self):
        self.jobs.set(peers={PEER: 'trusted-peer'})
        with (patch.object(jobs.discovery, 'inventory', return_value=self.inventory),
              patch.object(jobs.survey, 'run_selected',
                           side_effect=[self.report, TimeoutError('fixture offline')]) as scan):
            self.assertEqual(self.jobs.run(manual=True), 'partial')
        self.assertEqual([call.args for call in scan.call_args_list],
                         [(LOCAL, None), (PEER, 'trusted-peer')])
        event, = jobs.Jobs(self.root).history()
        self.assertEqual(event['status'], 'partial')
        local, peer = event['detail']['devices']
        self.assertEqual(local['id'], LOCAL)
        self.assertTrue(local['complete'])
        self.assertEqual(peer, {'id': PEER, 'error': 'TimeoutError'})

    def test_pause_during_job_stops_next_device(self):
        def pause_after_first(ident, alias):
            self.assertEqual(ident, LOCAL)
            self.jobs.set(paused=True)
            return self.report

        with (patch.object(jobs.discovery, 'inventory', return_value=self.inventory),
              patch.object(jobs.survey, 'run_selected', side_effect=pause_after_first) as scan):
            self.assertEqual(self.jobs.run(manual=True), 'partial')
            scan.assert_called_once_with(LOCAL, None)
        self.assertTrue(self.jobs.settings()['paused'])

    def test_overlapping_same_kind_is_rejected(self):
        with self.jobs.record('Manual assessment'):
            peer = jobs.Jobs(self.root)
            with self.assertRaisesRegex(RuntimeError, 'in progress'):
                with peer.record('Manual assessment'):
                    self.fail('Second job entered the protected section')
        event, = self.jobs.history()
        self.assertEqual(event['status'], 'success')


class SurveyTests(OperationsTestCase):
    def setUp(self):
        super().setUp()
        self.selected = self.root / 'selected'
        self.report = {
            'device': {'id': PEER}, 'captured': 100, 'issues': [],
            'sources': [
                {'id': 'selected', 'status': 'available', 'tool': 'Codex', 'path': str(self.selected)},
                {'id': 'unselected', 'status': 'available', 'tool': 'Codex', 'path': str(self.root/'other')},
                {'id': 'cloud', 'status': 'available', 'tool': 'Cloud sync', 'path': str(self.root/'cloud')},
            ],
            'volumes': [
                {'id': 'fixed', 'mount': str(self.root/'fixed'), 'kind': 'fixed', 'status': 'measured'},
                {'id': 'removable', 'mount': str(self.root/'usb'), 'kind': 'removable', 'status': 'measured'},
                {'id': 'network', 'mount': r'\\server\share', 'kind': 'fixed', 'status': 'measured'},
            ],
        }
        self.scope = {'captured': 100, 'sources': ['selected', 'cloud'],
                      'volumes': ['fixed', 'removable', 'network']}

    def test_explicit_scope_excludes_cloud_removable_and_network(self):
        roots, excluded = survey.roots_for(self.report, self.scope)
        self.assertEqual(roots, [self.selected])
        self.assertEqual(set(excluded), {r['mount'] for r in self.report['volumes']}
                         | {str(self.root/'cloud')})
        roots, excluded = survey.roots_for(self.report, self.scope, include_volumes=True)
        self.assertEqual(roots, [self.root/'fixed', self.selected])
        self.assertNotIn(str(self.root/'fixed'), excluded)

    def test_stale_report_and_missing_or_wrong_peer_alias_refuse_scan(self):
        state = {'local': LOCAL, 'plan': {'devices': {PEER: self.scope}},
                 'reports': [{**self.report, 'captured': 101}]}
        with (patch.object(survey.discovery, 'inventory', return_value=state),
              patch.object(survey, 'remote') as remote,
              patch.object(survey, 'measure') as measure,
              patch.object(survey, 'remember') as remember):
            with self.assertRaisesRegex(ValueError, 'Discovery plan'):
                survey.run_selected(PEER, 'trusted-peer')
            state['reports'] = [self.report]
            with self.assertRaisesRegex(ValueError, 'trusted peer alias'):
                survey.run_selected(PEER)
            with self.assertRaisesRegex(ValueError, 'Discovery plan'):
                survey.run_selected(OTHER, 'trusted-peer')
        for operation in (remote, measure, remember):
            operation.assert_not_called()

    def test_missing_source_or_mismatched_host_prevents_walk(self):
        with (patch.object(survey.discovery, 'inspect', return_value=self.report),
              patch.object(survey.assessment, 'scan') as scan):
            with self.assertRaisesRegex(ValueError, 'Unexpected host'):
                survey.measure(LOCAL, self.scope)
            with self.assertRaisesRegex(ValueError, 'Device scope changed'):
                survey.measure(PEER, {**self.scope, 'sources': ['missing']})
        scan.assert_not_called()

    def test_mismatched_report_does_not_replace_saved_peer_report(self):
        result = {'device': {'id': PEER}, 'captured': 100, 'files': 2, 'logical': 100,
                  'allocated': 200, 'unknown': 0, 'errors': 0, 'skipped': 0,
                  'groups': [], 'findings': [], 'duplicates': []}
        survey.remember(result, PEER, self.root)
        with self.assertRaisesRegex(ValueError, 'Device mismatch'):
            survey.remember({**result, 'device': {'id': OTHER}}, PEER, self.root)
        self.assertEqual(survey.history(self.root), [result])


class BatchTests(OperationsTestCase):
    NOW = 2_000_000_000
    AGE = 168 * 3600

    def row(self, uid=0, **fields):
        return {'uid': uid, 'id': 'same-id', 'source': 'Codex', 'kind': 'session',
                'title': 'Synthetic Project', 'project': 'Unassigned',
                'date': '2026-01-01T09:00:00-03:00', 'last_activity': self.NOW-self.AGE-1,
                **fields}

    def prepare(self, ledger, rows, profiles):
        ledger.overlay(rows, profiles)
        with patch.object(batches.time, 'time', return_value=self.NOW):
            return ledger.propose(rows, [{'name': 'Synthetic Project'}])

    def test_proposal_blocks_unsafe_shelving_and_ambiguous_identity(self):
        ledger = batches.Ledger(self.root, demo=True)
        rows = [self.row(), self.row(1), self.row(2, pinned=True),
                self.row(3, last_activity=self.NOW-self.AGE)]
        proposal = self.prepare(ledger, rows, ['alpha', 'alpha', 'beta', 'gamma'])
        self.assertEqual(proposal['archive'], [])
        self.assertEqual({offer['uid'] for offer in proposal['suggestions']}, {2, 3})
        with self.assertRaisesRegex(ValueError, 'Unavailable choice'):
            ledger.apply('shelve', [0], rows)
        self.assertFalse(ledger.path.exists())

    def test_undo_persists_without_crossing_profiles(self):
        ledger = batches.Ledger(self.root)
        rows = [self.row(), self.row(1)]
        self.prepare(ledger, rows, ['alpha', 'beta'])
        ledger.apply('assign', [0], rows)
        reread = batches.Ledger(self.root)
        rows = [self.row(), self.row(1)]
        batch = self.prepare(reread, rows, ['alpha', 'beta'])['undo']
        self.assertEqual([row['project'] for row in rows], ['Synthetic Project', 'Unassigned'])
        with self.assertRaisesRegex(ValueError, 'No matching batch'):
            reread.revert('invalid-undo')
        reread.revert(batch)
        rows = [self.row(), self.row(1)]
        self.assertIsNone(self.prepare(reread, rows, ['alpha', 'beta'])['undo'])
        self.assertEqual([row['project'] for row in rows], ['Unassigned', 'Unassigned'])

    def test_stale_apply_and_stale_undo_refuse_later_changes(self):
        active = batches.Ledger(self.root)
        stale = batches.Ledger(self.root)
        self.prepare(active, [self.row()], ['alpha'])
        self.prepare(stale, [self.row()], ['alpha'])
        active.apply('assign', [0], [self.row()])
        with self.assertRaisesRegex(ValueError, 'Refresh the workspace'):
            stale.apply('shelve', [0], [self.row()])

        batch = self.prepare(stale, [self.row()], ['alpha'])['undo']
        self.prepare(active, [self.row()], ['alpha'])
        active.apply('shelve', [0], [self.row()])
        with self.assertRaisesRegex(ValueError, 'A later change exists'):
            stale.revert(batch)
        rows = [self.row()]
        self.prepare(active, rows, ['alpha'])
        self.assertTrue(rows[0]['shelved'])


if __name__ == '__main__':
    unittest.main()
