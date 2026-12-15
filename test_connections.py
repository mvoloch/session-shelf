import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from connections import link, owner, combine, classify
from workspace import Workspace

class Connections(unittest.TestCase):
    def test_route(self):
        env='11111111-1111-1111-1111-111111111111'
        self.assertEqual(link(env,'foo:bar'),'t3code://threads/'+env+'/foo%3Abar')
        for invalid in ('../','x?prompt=test','x#y'):
            with self.assertRaises(ValueError):link(env,invalid)

    def test_origin_over_import(self):
        refs={('Codex','provider-id'):{'import:codex:provider-id','real'}}
        self.assertEqual(owner(refs,'Codex','provider-id'),'real')
        self.assertIsNone(owner(refs,'Claude','provider-id'))
        rows=[dict(id='real',kind='t3',source='T3 · Codex',project='No project'),
              dict(id='provider-id',source='Codex',project='Garden')]
        combine(rows,refs)
        self.assertTrue(rows[1]['mirror'])
        self.assertEqual(rows[1]['primaryUid'],0)
        self.assertEqual(rows[0]['copyUids'],[1])
        self.assertEqual(rows[0]['project'],'Garden')
        refs['Codex','provider-id'].add('another')
        self.assertIsNone(owner(refs,'Codex','provider-id'))

    def test_duplicate_provider_records_cannot_create_mirror_chains(self):
        rows=[dict(id='import:alpha',kind='t3',source='T3 · Ultra',project='Atlas'),
              dict(id='native',source='Claude · Ultra',project='Atlas',date='2025'),
              dict(id='native',source='Claude · Ultra',project='Atlas',date='2026')]
        combine(rows,{('Claude · Ultra','native'):{'import:alpha'}})
        for r in rows:r['title']='Test'
        classify(rows)
        self.assertFalse(rows[0].get('mirror'))
        self.assertFalse(any(row.get('copyUids') for row in rows))

    def test_provider_change_keeps_cards_separate(self):
        rows=[dict(id='real',kind='t3',source='T3 · Ultra',project='Atlas'),
              dict(id='native',source='Codex',project='Garden')]
        combine(rows,{('Codex','native'):{'real'}})
        self.assertFalse(rows[1].get('mirror'))

    def test_tasks(self):
        rows=[dict(title='You are the planner for a coding session. Investigate',source='Codex',id='1'),
              dict(title='Read only permissions for my team',source='Codex',id='2')]
        classify(rows)
        self.assertTrue(rows[0]['auto'])
        self.assertFalse(rows[1].get('auto'))

    def test_folder_and_saved_labels(self):
        with TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            src=root/'source'
            src.mkdir()
            line='{"type":"user","sessionId":"demo","message":{"content":"Plan garden beds"}}'
            (src/'demo.jsonl').write_text(line)
            for iteration in range(2):
                w=Workspace()
                w.base=root/'state'
                w.care=w.base/'disk-care'
                w.growth=w.base/'growth'
                with patch.object(w,'choose',return_value=[src]):
                    state=w._dispatch('import',dict(version='',native=True,folder=True))
                if iteration==0:
                    w._dispatch('edit',dict(version=w.version,uid=0,field='project',value='Garden'))
                else:
                    self.assertEqual(state['rows'][0]['project'],'Garden')
            self.assertEqual((src/'demo.jsonl').read_text(),line)
