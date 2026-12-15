import tempfile
import unittest
from pathlib import Path
from projects import CATEGORIES, create, inspect


class Policy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in CATEGORIES:
            (self.root / name).mkdir()

    def test_new(self):
        p = create(self.root, [], 'Personal', 'alpha-1')
        self.assertTrue((p / 'README.md').exists())
        self.assertFalse(inspect(self.root, [])['issues'])
        with self.assertRaises(FileExistsError):
            create(self.root, [], 'Lab', 'alpha1')

    def test_legacy(self):
        p = self.root / 'My_Project'
        p.mkdir()
        self.assertTrue(inspect(self.root, [])['issues'])
        with self.assertRaises(FileExistsError):
            create(self.root, [], 'Personal', 'my-project')
        self.assertEqual(list(p.iterdir()), [])

    def test_invalid(self):
        for cat, name in [('Archive','abc'), ('..','abc'), ('Personal','con'),
                          ('Personal','../bad'), ('Personal','a'*49), ('Personal','a:b')]:
            with self.assertRaises(ValueError):
                create(self.root, [], cat, name)

    def test_external_name(self):
        row = dict(path=str(self.root.parent), kind='principal', name='abc')
        with self.assertRaises(FileExistsError):
            create(self.root, [row], 'Infrastructure', 'abc')

    def test_migration(self):
        p = self.root / 'Infrastructure' / 'demo'
        p.mkdir()
        row = dict(path=str(p), kind='principal', name='demo',
                   category='Infrastructure', previousPath=str(self.root / 'demo'))
        self.assertEqual(inspect(self.root, [row]), dict(projects=[row], issues=[]))
        (self.root / 'demo').mkdir()
        self.assertEqual(len(inspect(self.root, [row])['issues']), 1)

    def test_alias_cannot_hide_copy(self):
        p = self.root / 'Personal' / 'demo'
        p.mkdir()
        old = self.root / 'demo'
        row = dict(path=str(p), name='demo', kind='principal', category='Personal',
                   previousPath=str(old), compatibility='junction')
        self.assertTrue(inspect(self.root, [row])['issues'])
        old.mkdir()
        self.assertEqual(len(inspect(self.root, [row])['issues']), 2)

    def test_registered_archive(self):
        p = self.root / 'Archive' / 'evidence'
        p.mkdir()
        entry = dict(path=str(p), name='evidence', category='Archive', kind='material')
        self.assertEqual(inspect(self.root, [entry]), dict(projects=[entry], issues=[]))
        self.assertTrue(inspect(self.root, [])['issues'])
        with self.assertRaises(FileExistsError):
            create(self.root, [entry], 'Personal', 'evidence')

    def test_category_link(self):
        p = self.root / 'Personal'
        p.rmdir()
        try:
            p.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest('Symlink permission needed')
        with self.assertRaises(ValueError):
            create(self.root, [], 'Personal', 'abc')
        self.assertFalse((self.root / 'abc').exists())
