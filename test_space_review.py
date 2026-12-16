from pathlib import Path
from unittest.mock import patch
import os
import tempfile
import time
import unittest

import assessment
import space_review
import workspace


class SpaceTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def put(self, name, content=b'a'*8192, days=90):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        t = time.time()-days*86400
        os.utime(path, (t,t))
        return path

    def test_review_and_compare(self):
        for name in ('a','b','c'):
            self.put(name)
        self.put('other',b'b'*8192)
        self.put('old.part',b'z'*32768)
        self.put('recent.tmp',b'r'*8192,days=2)
        self.put('private.db')
        self.put('.env')
        self.put('VMs/a')
        self.put('OneDrive/a')
        self.put('disk.vhdx')
        self.put('package/package.json')
        self.put('package/package-lock.json')
        self.put('package/node_modules/lib/file')
        self.put('unknown/node_modules/lib/copy')
        before = {p:p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        with patch('assessment._fingerprint',side_effect=AssertionError):
            self.assertEqual(space_review.scan(self.root)['potential'],0)
        r = space_review.scan(self.root,True)
        self.assertEqual(r['potential'],2*assessment._allocated(self.root/'a',(self.root/'a').stat()))
        self.assertEqual(sorted(x['kind'] for x in r['items']),['copies','loose','packages','quiet'])
        self.assertEqual(len(next(i['paths'] for i in r['items'] if i['kind']=='copies')),3)
        self.assertEqual(before,{p:p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_git_metadata_only(self):
        for name in ('a','b'):
            self.put(name+'/.git/config',b'[remote "origin"]\nurl=https://private@example.org/team/app.git\n')
            self.put(name+'/file',days=2)
        self.put('tree/.git',b'gitdir: ../../ignored')
        with patch('repo_inspect._git',side_effect=AssertionError):
            r = space_review.scan(self.root,True)
        self.assertEqual([x['kind'] for x in r['items']],['related'])
        self.assertNotIn('private',str(r))
        self.assertEqual(r['potential'],0)

    def test_hard_links_and_partial(self):
        source = self.put('item')
        os.link(source,self.root/'copy')
        self.put('other')
        self.assertEqual(space_review.scan(self.root,True)['potential'],0)
        self.assertTrue(space_review.scan(self.root,max_files=1)['capped'])

    def test_changed_files_and_nested_project(self):
        self.put('app/sub/a')
        self.put('app/sub/b')
        with patch('assessment._fingerprint',side_effect=OSError):
            r=space_review.scan(self.root,True)
            self.assertEqual(r['changed'],2)
            self.assertEqual(r['potential'],0)
        self.put('app/pyproject.toml')
        self.assertEqual(space_review.scan(self.root/'app/sub',True)['compared'],0)

    def test_no_renderer_paths(self):
        self.put('old.tmp')
        w = workspace.Workspace()
        with patch.object(w,'choose',return_value=[self.root]):
            r = w._dispatch('space-scan',dict(version=w.version))
        with patch('os.startfile',create=True) as show:
            for key in ('invalid',r['ticket']):
                good = key == r['ticket']
                result = w.call('space-show',dict(version=w.version,ticket=key,row=0,index=0,path='other'))
                self.assertEqual(result['ok'],good)
            show.assert_called_once_with(str(self.root),'explore')
