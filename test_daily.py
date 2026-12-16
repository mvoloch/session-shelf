import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import cleanup
import daily
import discovery
import jobs
import workspace


class DailyTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(Path, 'home', return_value=root))
        self.enterContext(patch.object(discovery, 'STATE', root/'discovery'))
        self.jobs = jobs.Jobs(root/'jobs')
        self.enterContext(patch('operations.Jobs', return_value=self.jobs))
        self.w = workspace.Workspace()
        self.group = next(k for k, v in cleanup.RULES.items() if v[1]=='log')
        self.folder = root/cleanup.RULES[self.group][0]
        self.folder.mkdir(parents=True)
        self.old = self.make(1)
        self.state = self.load()
        self.assertTrue(self.old.exists())
        self.assertFalse((self.w.base/'daily-care').exists())

    def make(self, n):
        path = self.folder/f'main{n}.log'
        path.write_bytes(b'example')
        stamp = time.time()-8*86400
        os.utime(path, (stamp, stamp))
        return path

    def load(self):
        return self.w.call('load', {})['value']

    def save(self, mode='save', **kwargs):
        args = dict(version=self.state['version'], revision=self.state['daily']['revision'],
                    group=self.group, chats=False, mode=mode)
        result = self.w.call('daily', {**args, **kwargs})
        self.assertTrue(result['ok'], result.get('error'))
        self.state = result['value']
        return self.state['daily']

    def test_daily_restore(self):
        new = self.folder/'main3.log'
        new.write_bytes(b'recent')
        self.assertEqual(self.save()['last']['files'], 1)
        self.assertFalse(self.old.exists())
        self.assertEqual(new.read_bytes(), b'recent')
        other = self.make(2)
        self.state = self.load()
        self.assertTrue(other.exists())
        self.save('off')
        cleanup.run(Path.home(), self.w.care, 'restore', self.group)
        self.assertEqual(self.old.read_bytes(), b'example')
        self.assertNotIn(self.group, self.load()['daily']['groups'])

    def test_pause_and_next_day(self):
        self.jobs.set(paused=True)
        self.assertTrue(self.save()['paused'])
        self.assertTrue(self.old.exists())
        self.jobs.set(paused=False)
        self.state = self.load()
        self.assertFalse(self.old.exists())
        self.make(1)
        with patch('daily.date') as clock:
            from datetime import date
            clock.today.return_value = date(2099,12,1)
            self.load()
        self.assertFalse(self.old.exists())

    def test_expiry_blocks(self):
        self.w.care.mkdir(parents=True)
        cleanup.write_json(self.w.care/'retention.json', {'expire_after_days':7})
        self.assertFalse(daily.groups(self.w))
        self.assertTrue(self.old.exists())

    def test_large_batch(self):
        for n in range(2,102):
            self.make(n)
        self.assertIsInstance(self.save()['last']['files'], str)
        self.assertEqual(len(list(self.folder.iterdir())), 101)

    def test_unavailable_scope(self):
        for bad in [dict(group='unknown'), dict(chats=True), dict(revision='stale')]:
            w = self.w
            result = w.call('daily', dict(dict(version=w.version, mode='save', group=self.group,
                                              chats=False, revision=None), **bad))
            self.assertFalse(result['ok'])
            self.assertTrue(self.old.exists())
