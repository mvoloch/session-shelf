import copy
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import discovery as d
import volumes


def report(ident='a', timestamp=100):
    return dict(schema=1, captured=timestamp, device=dict(id=ident*32,name='Demo',system='Linux'),
                sources=[dict(id='source', tool='Tool', profile='Private', path='/private',
                              status='detected',capability='inventory')],
                volumes=[dict(id='drive',mount='/mnt',aliases=[],kind='fixed',
                              status='measured',total=100,free=60)],issues=[])


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()/'private'
        self.scope = {'a'*32:dict(captured=100,volumes=['drive'],sources=['source'])}

    def test_two_machines_same_names(self):
        for name in 'aba':
            d.save_report(report(name),self.root)
        self.assertEqual(len(d.inventory(self.root)['reports']),2)
        d.configure(self.scope,self.root)
        saved = d.inventory(self.root)['plan']
        self.assertEqual(saved['devices'],self.scope)
        self.assertEqual(saved['mode'],'report-only')
        self.assertNotIn('/private',json.dumps(saved))

    def test_stale_and_older(self):
        d.save_report(report(timestamp=200),self.root)
        with self.assertRaises(ValueError): d.save_report(report(),self.root)
        with self.assertRaises(ValueError): d.configure(self.scope,self.root)
        self.assertEqual(d.inventory(self.root)['plan']['devices'],{})

    def test_no_unavailable_selection(self):
        r = report()
        r['sources'][0]['status']='unavailable'
        d.save_report(r,self.root)
        with self.assertRaises(ValueError): d.configure(self.scope,self.root)
        self.scope['a'*32]['sources']=['not-real']
        with self.assertRaises(ValueError): d.configure(self.scope,self.root)

    def test_duplicate_and_corrupt_report(self):
        r=report()
        r['volumes'].append(copy.copy(r['volumes'][0]))
        with self.assertRaises(ValueError): d.save_report(r,self.root)
        d.save_report(report(),self.root)
        (self.root/('a'*32+'.json')).write_bytes(b'not json')
        self.assertTrue(d.inventory(self.root)['errors'])

    def test_no_ssh_argument_injection(self):
        with patch('discovery.subprocess.run') as run:
            for bad in ['-option','a b','host;other','']:
                with self.assertRaises(ValueError):d.remote(bad)
            run.assert_not_called()

    def test_offline_peer_keeps_last_snapshot(self):
        d.save_report(report(),self.root)
        with patch('discovery.subprocess.run',side_effect=subprocess.TimeoutExpired('ssh',45)):
            with self.assertRaises(subprocess.TimeoutExpired):d.remote('offline')
        self.assertEqual(d.inventory(self.root)['reports'],[report()])

    def test_renumbered_volume(self):
        def fixture(number):
            rows,_=volumes._linux_rows(f'30 1 {number} / /mnt rw - ext4 /dev/demo rw',
                                       lambda device:'removable',None,uuids={number:'same'})
            return rows[0]['id']
        self.assertEqual(fixture('8:1'),fixture('8:17'))

    def test_sources_error_does_not_erase_volume(self):
        with patch('discovery.sources.discover',side_effect=PermissionError()), \
             patch('discovery.volumes.discover',return_value=(report()['volumes'],[])):
            r=d.inspect()
        self.assertEqual(len(r['volumes']),1)
        self.assertEqual(r['sources'],[])
        self.assertTrue(r['issues'])
