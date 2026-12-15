import unittest
from unittest.mock import patch
from tour import Tour


class TourTest(unittest.TestCase):
    def test_in_memory(self):
        with patch('workspace.disk_info', side_effect=AssertionError), \
             patch('workspace.cleanup.read_json', side_effect=AssertionError):
            bridge = Tour()
            data = bridge.call('load', {})['value']
            self.assertTrue(data['tour'])
            self.assertEqual(len(data['rows']), 10)
            self.assertEqual(sum('release' in r['title'].lower() for r in data['rows']), 3)
            args = dict(uid=0, version=data['version'])
            self.assertIn('rollout plan', bridge.call('read', args)['value'])
            self.assertIn(7, [i for i, why in bridge.call('related', args)['value']])
            for command in ('import', 'cleanup', 'launch', 'scope', 'discover', 'ops-run',
                            'ops-save', 'ops-batch', 'project', 'ops-settings'):
                self.assertFalse(bridge.call(command, args)['ok'])
            changed = bridge.call('edit', dict(args, field='star', value=True))['value']
            self.assertTrue(changed['rows'][0]['star'])
            self.assertFalse(Tour().call('load', {})['value']['rows'][0].get('star'))
