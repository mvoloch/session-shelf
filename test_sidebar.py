import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing

import sidebar
import connectors
from workspace import Workspace


class SidebarTests(unittest.TestCase):
    def setUp(self):
        self.path=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path,'home',return_value=self.path))
        self.source=dict(id='here',tool='T3',profile='Default',path=str(self.path),status='detected')
        self.row=dict(uid=0,id='a',connector='T3',kind='t3',title='First',source='T3 · Codex',
                      project='Garden',last_activity='2025-01-01T00:00:00Z',date='2025-01-01T00:00:00Z')

    def test_boundary(self):
        exact=1735689600+7*86400
        for change in ({'pending':True},{'copyUids':[2]},{'primaryUid':0},{'dependent':True},
                       {'live':True},{'date':exact},{'last_activity':None},{'last_activity':'unknown'},
                       {'connector':'Codex'},{'star':True},{'pinned':True}):
            row=dict(self.row,**change)
            self.assertFalse(sidebar.project([row],{0},7,True,exact+1)['eligible'])
        self.assertFalse(sidebar.project([self.row],{0},7,True,exact)['eligible'])
        self.assertFalse(sidebar.project([self.row],{0},14,True,exact+1)['eligible'])
        self.assertEqual(sidebar.project([self.row],{0},7,True,exact+1)['eligible'],[0])

    def test_refresh_and_scope(self):
        (self.path/'environment-id').write_text('fixture')
        self.enterContext(patch('connectors.trusted',return_value=[self.source]))
        self.enterContext(patch('connectors.protocol',return_value=False))
        self.enterContext(patch('t3library.bindings',return_value={}))
        self.enterContext(patch('t3library.records',side_effect=lambda folder:[dict(self.row)]))
        w=Workspace()
        def call(action,**args):
            return w._dispatch(action,dict(args,version=w.version))
        self.assertFalse(call('connector-open',ids=['here'],limit=50)['sidebar']['enabled'])
        self.row['running']=True
        self.assertFalse(call('sidebar-set',enabled=True)['rows'][0].get('quiet'))
        self.row['running']=False
        self.assertTrue(call('load')['rows'][0]['quiet'])
        self.assertFalse(sidebar.enabled(w.base,sidebar.scope([dict(self.source,path='other')])))
        self.assertFalse(call('edit',uid=0,field='star',value=True)['rows'][0].get('quiet'))
        self.assertFalse(call('sidebar-set',enabled=False)['sidebar']['enabled'])

    def test_active_bindings(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript("""
            CREATE TABLE orchestration_v2_projection_threads(thread_id,archived_at,deleted_at);
            CREATE TABLE orchestration_v2_projection_provider_threads(thread_id,payload_json);
            CREATE TABLE orchestration_v2_projection_runs(thread_id,completed_at);
            INSERT INTO orchestration_v2_projection_threads VALUES ('t',NULL,NULL),('r',1,NULL),('unrelated',1,NULL);
            INSERT INTO orchestration_v2_projection_runs VALUES ('r',NULL);
            """)
            data=json.dumps(dict(nativeThreadRef=dict(nativeId='different')))
            db.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES ('t',?)",(data,))
            self.assertEqual(sidebar.active_ids(db),{'t','r','different'})

    def test_log_omits_ids(self):
        log=self.path/'log'
        log.write_text(json.dumps(dict(app='a',id='secret',action='planned')))
        self.assertEqual(sidebar.summary(log),dict(unresolved=1))
        log.write_text('broken')
        self.assertTrue(sidebar.summary(log)['unavailable'])
