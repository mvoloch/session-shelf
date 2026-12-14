from datetime import datetime
from pathlib import Path
import tempfile
import unittest
import growth
import resume_view


class GrowthTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder=Path(d.name)
        self.path=self.folder/'first'
        self.path.write_bytes(b'abc')

    def sample(self):
        return growth.sample([self.folder],floor=2)

    def test_delta_not_total(self):
        a=self.sample()
        self.path.write_bytes(b'abc12345')
        b=self.sample()
        self.assertEqual(growth.compare(a,b,'files')[0][3],5)
        self.assertEqual(growth.compare(b,a,'groups')[0][3],-5)

    def test_rename_not_growth(self):
        a=self.sample()
        self.path.rename(self.folder/'renamed')
        b=self.sample()
        self.assertEqual(len(growth.compare(a,b,'files')),2)
        self.assertFalse(growth.compare(a,b,'groups'))
        self.assertTrue(all(r[3] is None for r in growth.compare(a,b,'files')))

    def test_skip_virtual(self):
        (self.folder/'disk.vhdx').write_bytes(b'xyz')
        self.assertEqual(self.sample()['stats']['excluded'],1)

    def test_threshold(self):
        a=self.sample()
        self.path.write_bytes(b'x')
        self.assertIsNone(growth.compare(a,self.sample(),'files')[0][3])

    def test_overlap_refused(self):
        with self.assertRaises(ValueError):growth.sample([self.folder,self.folder])

    def test_rotate(self):
        a=self.sample()
        for n in range(3):growth.record(self.folder,dict(a,end=n),slots=2)
        files=list(self.folder.glob('*.gz'))
        self.assertEqual(len(files),2)
        self.assertIn(2,[growth.load(f)['end'] for f in files])


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,5,11).timestamp()
        self.rows=[dict(source='A',id='1',title='Raiz',date='2026-05-01',project='Demo'),
                   dict(source='A',id='2',title='Filha',date='2026-05-11',project='Demo',parent='1')]

    def test_parent_outside_window(self):
        results=resume_view.organize(self.rows,'raiz',now=self.now)
        self.assertEqual(results[0][2],'Raiz › Filha')
        self.assertEqual(results[0][1],'Recente')
        self.assertEqual(len(results),1)

    def test_running_first(self):
        self.rows[0]['running']=True
        self.assertEqual(resume_view.organize(self.rows,mode=1,now=self.now)[0][0],0)

    def test_other_profile(self):
        self.rows[0]['source']='B'
        self.assertFalse(resume_view.organize(self.rows,mode=2))

    def test_ambiguous(self):
        self.rows.append(self.rows[0])
        self.assertFalse(resume_view.organize(self.rows,mode=2))

    def test_cycle(self):
        self.rows[0]['parent']='2'
        self.assertFalse(resume_view.organize(self.rows,mode=2))

    def test_compact_keeps_active(self):
        rows=self.rows+[dict(self.rows[1],id='3',running=True),dict(self.rows[1],id='4',running=True)]
        items=resume_view.organize(rows,now=self.now)
        self.assertEqual([x[0] for x in resume_view.compact(items,rows)],[2,3])
