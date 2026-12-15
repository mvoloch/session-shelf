import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import connectors
import shell_app
import tour
from test_chat_export import conversation
from test_t3library import ENV, NATIVE


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path,'home',return_value=self.root))
        (self.root/'environment-id').write_text(ENV)
        self.exe=self.root/'T3 Code.exe'
        self.exe.write_bytes(b'test')
        self.enterContext(patch('connectors.protocol',return_value=str(self.exe)))
        self.profiles={k:dict(id=k,status='detected',profile='Default',path=str(self.root),
                              tool=name,capability='transcripts') for k,name in [('a','T3'),('b','Codex')]}
        self.scope=self.enterContext(patch('connectors.scope',return_value=(self.profiles,True)))
        self.enterContext(patch('discovery.inspect',return_value=dict(sources=list(self.profiles.values()))))
        self.enterContext(patch('t3library.bindings',return_value={NATIVE:{('codex','thread','strong')}}))
        self.enterContext(patch('t3library.records',side_effect=lambda folder:[dict(
            source='T3 · Codex',title='Test',date='',kind='t3',id='thread',provider='codex',project='A')]))
        self.link=connectors.connections.link(ENV,'thread')
        self.enterContext(patch('t3library.target',return_value=self.link))
        self.bridge=shell_app.Bridge(None)
        self.version=self.bridge.call('load',{})['value']['version']

    def call(self,action,**kw):
        result=self.bridge.call(action,dict(version=self.version,**kw))
        if result['ok'] and isinstance(result['value'],dict):
            self.version=result['value'].get('version',self.version)
        return result

    def test_t3_only_once(self):
        self.assertTrue(self.call('connector-open',ids=['a'],limit=50)['value']['connected'])
        token=self.call('connector-preview',uid=0)['value']['token']
        with patch('connectors.subprocess.Popen') as start:
            self.assertTrue(self.call('launch',uid=0,token=token)['ok'])
            self.assertFalse(self.call('launch',uid=0,token=token)['ok'])
            start.assert_called_once_with([str(self.exe),self.link],shell=False)
        self.assertTrue(self.call('connector-close')['value']['demo'])
        self.assertFalse(self.call('connector-preview',uid=0)['ok'])

    def test_replaced_executable(self):
        lib=connectors.Library().load(['a'],50)
        token=lib.prepare(0)['token']
        self.exe.write_bytes(b'new')
        with patch('connectors.subprocess.Popen') as start,self.assertRaises(PermissionError):
            lib.launch(0,token)
        start.assert_not_called()

    def test_no_cli_for_t3_reference(self):
        file=self.root/'rollout.jsonl'
        file.write_text(json.dumps(dict(type='session_meta',payload=dict(
            id=NATIVE,source='cli',originator='codex-tui')))+'\n'+json.dumps(dict(
            type='response_item',payload=dict(role='user',content='Hello'))))
        lib=connectors.Library().load(['a','b'],50)
        self.assertEqual(len(lib.rows),2)
        state=self.call('connector-open',ids=['a','b'],limit=50)['value']
        self.assertEqual(state['rows'][0]['copyUids'],[1])
        self.assertEqual(state['rows'][1]['primaryUid'],0)
        self.assertTrue(state['rows'][1]['mirror'])
        self.assertFalse(state['rows'][1]['launch'])
        self.assertTrue(state['rows'][0]['launch'])
        self.assertIn('Hello',self.call('read',uid=1)['value'])
        self.assertIn('Hello',lib.read(1))
        with patch('t3library.read',return_value='Unrelated'):
            self.assertEqual(lib.search('HELLO')['matches'],[1])
        self.assertFalse(lib.rows[1]['launch'])
        with self.assertRaises(PermissionError):
            lib.prepare(1)
        file.write_text('{}')
        with self.assertRaises(ValueError):
            lib.read(1)

    def test_scope_revoked_and_tour(self):
        lib=connectors.Library().load(['a'],50)
        self.scope.return_value=(self.profiles,False)
        with self.assertRaises(PermissionError):
            lib.prepare(0)
        self.assertFalse(self.call('connector-open',ids=['b'],limit=50)['ok'])
        self.assertFalse(tour.Tour().call('connector-list',{})['ok'])

    def test_export(self):
        path=self.root/'conversations.json'
        path.write_text(json.dumps([conversation()]))
        with patch.object(self.bridge._service,'choose',return_value=[path]):
            row=self.call('connector-export')['value']['rows'][0]
        self.assertFalse(row['launch'])
        self.assertEqual(self.call('full',query='Question')['value']['matches'],[0])
        self.assertEqual(self.call('full',query='Old branch')['value']['matches'],[])
        self.assertIn('Answer',self.call('read',uid=0)['value'])
        self.assertFalse(self.call('connector-preview',uid=0)['ok'])
