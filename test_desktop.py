import os
import tempfile
import time
import unittest
from pathlib import Path

from desktop import filtered
from review import scan


class DesktopTests(unittest.TestCase):
    def check_rejected(self, events, name='demo.jsonl'):
        import json
        from native import preview
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/name
            path.write_text('\n'.join(json.dumps(e) for e in events), encoding='utf8')
            with self.assertRaises(ValueError):
                preview(path)

    def test_mixed_after_title(self):
        self.check_rejected([dict(type='user',sessionId='a',message=dict(content='Hello')),
                             dict(type='assistant',sessionId='b')])

    def test_mismatched_filename(self):
        self.check_rejected([dict(type='user',sessionId='a',message=dict(content='Hello'))],
                            '11111111-1111-1111-1111-111111111111.jsonl')

    def test_metadata_only(self):
        self.check_rejected([dict(type='session_meta',payload=dict(id='demo'))])

    def test_codex_concatenated(self):
        self.check_rejected([dict(type='session_meta',payload=dict(id='demo')),
                             dict(type='response_item',payload=dict(role='user',content='Hello')),
                             dict(type='session_meta',payload=dict(id='other'))])

    def test_latest_matching_per_project(self):
        rows = [dict(id=str(i), date=f'2026-02-0{i}', project=p, title=t, source='Demo')
                for i, p, t in [(1,'A','Café'), (2,'a','Café'), (3,'A','Other'), (4,'B','Cafe')]]
        self.assertEqual([r['id'] for r in filtered(rows,'demo cafe',True)], ['4','2'])
        self.assertEqual(len(filtered(rows,'',False)),4)

    def test_review_does_not_change_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            now=time.time()
            for name in ['old.bak','new.bak','.git/old.log','Virtual Machines/x.bak','disk (1).vmdk']:
                f=root/name
                f.parent.mkdir(exist_ok=True)
                f.write_bytes(b'demo')
                age=now-(1 if name=='new.bak' else 8)*86400
                os.utime(f,(age,age))
            self.assertEqual(scan(root,now)['review'],[(str(root/'old.bak'),'bak',4,8)])
            self.assertEqual((root/'old.bak').read_bytes(),b'demo')
            self.assertEqual(scan(root/'.git',now)['review'],[])

    def test_relative_path_refused(self):
        with self.assertRaises(ValueError):
            scan(Path('.'))
