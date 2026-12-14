from pathlib import Path
import os, time, unittest, tempfile
import cleanup as c

class Care(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.home=Path(t.name)
        self.box=self.home/"box"
        self.box.mkdir()
        self.group=next(iter(c.RULES))
        self.logs=self.home/c.RULES[self.group][0]/"2026/01/01"
        self.logs.mkdir(parents=True)
        self.file=self.logs/("codex-desktop-"+"a"*36+"-10-t0.log")
        self.file.write_bytes(b"sample"*1000)
        self.now=time.time()
        self.old=self.now-10*c.DAY
        os.utime(self.file,(self.old,self.old))

    def picks(self,protected=()):
        return c.scan(self.home,protected,self.now)[1]

    def test_exclusions(self):
        for n in (".env","a.sqlite","lost.jsonl","auth.json","file.log","temp.png","state.duckdb"):
            f=self.logs/n
            f.write_bytes(b"x")
            os.utime(f,(self.old,self.old))
        self.assertEqual(len(self.picks()),1)
        self.assertFalse(self.picks([self.group]))
        os.utime(self.file,None)
        self.assertFalse(self.picks())

    def test_git_never_eligible(self):
        (self.logs/".git").write_text("gitdir: ../example")
        self.assertFalse(self.picks())

    def test_hardlink(self):
        os.link(self.file,self.home/"other")
        self.assertFalse(self.picks())

    def test_escape(self):
        for rel in ("../notes.txt","C:/outside","/etc/passwd","2026/01/01/state.sqlite"):
            with self.assertRaises(ValueError):c.source(self.home,self.group,rel)

    @unittest.skipUnless(os.name=="nt","Windows")
    def test_restore(self):
        raw=self.file.read_bytes()
        c.hold(self.home,self.box,self.picks()[0],self.now)
        self.assertFalse(self.file.exists())
        z=next(self.box.iterdir())
        self.assertEqual(c.expire(self.home,z,self.now+6*c.DAY,[]),0)
        self.file.write_bytes(b"new")
        with self.assertRaises(FileExistsError):c.restore(self.home,z)
        self.assertEqual(self.file.read_bytes(),b"new")
        self.file.unlink()
        c.restore(self.home,z)
        self.assertEqual(raw,self.file.read_bytes())

    @unittest.skipUnless(os.name=="nt","Windows")
    def test_expire(self):
        c.hold(self.home,self.box,self.picks()[0],self.now)
        z=next(self.box.iterdir())
        self.assertFalse(c.expire(self.home,z,self.now+8*c.DAY,[self.group]))
        self.assertTrue(c.expire(self.home,z,self.now+8*c.DAY,[]))
        self.assertFalse(z.exists())

    @unittest.skipUnless(os.name=="nt","Windows")
    def test_lock_and_change(self):
        pick=self.picks()[0]
        with self.file.open("rb"):
            with self.assertRaises(OSError):c.hold(self.home,self.box,pick,self.now)
        self.file.write_bytes(b"new")
        with self.assertRaises(ValueError):c.hold(self.home,self.box,pick,self.now)
        self.assertTrue(self.file.exists())
