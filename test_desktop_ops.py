"""Desktop integration boundaries using a fictional home and private job database."""
from datetime import datetime, timezone
from pathlib import Path
import os
import tempfile
import time
import unittest
from unittest.mock import patch

import cleanup
from jobs import Jobs
from operations import capacity
from workspace import Workspace


class DesktopOps(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path,'home',return_value=self.root))
        self.jobs=Jobs(self.root/'jobs')
        self.enterContext(patch('operations.Jobs',return_value=self.jobs))
        self.w=Workspace()
        self.w.demo=False
        self.w.records=[dict(id='a',project='Unassigned',source='Demo',date='2024-01-01',
                             last_activity=datetime.fromtimestamp(time.time()-700000,timezone.utc).isoformat(),
                             title='Fictional work')]
        self.w.input_paths=[self.root/'example']
        self.state=self.w._state()

    def call(self,action,**args):
        return self.w._dispatch(action,dict(version=self.w.version,**args))

    def test_archive_undo_and_reactivation(self):
        self.assertEqual(self.state['batch']['archive'],[0])
        after=self.call('ops-batch',ids=[0],mode='shelve')
        self.assertTrue(after['rows'][0]['shelved'])
        self.assertNotIn('shelved',self.w.records[0])
        for flag in ('live','ambiguous','dependency','pending','pinned','running'):
            self.w.records[0][flag]=True
            self.assertFalse(self.w._state()['rows'][0].get('shelved'))
            del self.w.records[0][flag]
        self.assertFalse(self.call('ops-undo',token=after['batch']['undo'])['rows'][0].get('shelved'))

    def test_paused_and_stale(self):
        self.jobs.set(paused=True)
        with self.assertRaises(RuntimeError):self.call('ops-batch',ids=[0],mode='shelve')
        with self.assertRaises(RuntimeError):self.w._dispatch('ops-folder',{'version':'stale'})

    def test_destination_warnings(self):
        a,b=self.root/'source',self.root/'destination'
        a.mkdir()
        b.mkdir()
        report=dict(logical=10**18,complete=False)
        self.assertEqual(len(capacity(a,b,report)['warnings']),3)
        with self.assertRaises(ValueError):capacity(a,a,report)

    def test_partial_coverage_is_visible_without_hourly_repetition(self):
        self.jobs.set(enabled=True,hour=0)
        with patch('jobs.discovery.inventory',return_value=dict(plan=dict(devices={'id':{}}))), \
             patch('jobs.survey.run_selected',return_value=dict(files=4,errors=0,skipped=1,complete=False,unknown=0)) as run:
            self.assertEqual(self.jobs.run(),'partial')
            self.assertEqual(self.jobs.run(),'already complete')
            self.assertEqual(run.call_count,1)

    @unittest.skipUnless(os.name=='nt','Windows only')
    def test_quarantine_confirmation_replay_and_restore(self):
        group=next(k for k,v in cleanup.RULES.items() if v[1]=='log')
        path=self.root/cleanup.RULES[group][0]/'main23.log'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'fictional data')
        old=time.time()-20*86400
        os.utime(path,(old,old))
        preview=self.call('cleanup',op='clean',group=group)
        self.assertEqual(preview['files'],1)
        self.assertTrue(path.exists())
        self.assertEqual(self.call('cleanup',op='clean',group=group,token=preview['token'])['stats']['count'],1)
        self.assertFalse(path.exists())
        with self.assertRaises(ValueError):self.call('cleanup',op='clean',group=group,token=preview['token'])
        self.call('cleanup',op='restore',group=group)
        self.assertEqual(path.read_bytes(),b'fictional data')
