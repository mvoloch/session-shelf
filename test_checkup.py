import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import checkup
import cleanup


class CheckupTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = self.home / 'care'
        self.rules = {'old': ('logs', 'log', 7), 'one-off': ('other', 'cache_once', 7)}
        self.enterContext(patch.object(cleanup, 'RULES', self.rules))
        self.folder = self.home / 'logs'
        self.folder.mkdir()
        self.old = self.folder / 'main1.log'
        self.old.write_bytes(b'hello')
        old = time.time() - 8 * 86400
        os.utime(self.old, (old, old))

    def test_read_only_and_same_candidates_as_manual_scan(self):
        (self.folder / 'main2.log').write_bytes(b'recent')
        (self.folder / 'user.png').write_bytes(b'untouched')
        with patch.object(cleanup, 'WATCH', {}):
            manual, _ = cleanup.scan(self.home, set(), time.time())
        with patch.object(cleanup, 'hold', side_effect=AssertionError):
            quick = checkup.inspect(self.home, self.base)
        self.assertEqual(quick['rows']['old']['ready'], 5)
        self.assertEqual(quick['rows']['old']['ready'], manual['old']['ready'])
        self.assertFalse(self.base.exists())
        self.assertEqual(self.old.read_bytes(), b'hello')

    def test_exclusions_and_limits(self):
        (self.home / 'other').mkdir()
        (self.home / 'projects').mkdir()
        (self.folder / '.git').mkdir()
        quick = checkup.inspect(self.home, self.base)
        self.assertEqual(set(quick['rows']), {'old'})
        self.assertEqual(quick['rows']['old']['ready'], 0)
        self.assertEqual(quick['stats']['skipped'], 1)
        self.assertTrue(checkup.inspect(self.home, self.base, seconds=0)['limited'])
        self.assertTrue(checkup.inspect(self.home, self.base, max_entries=0)['limited'])

    def test_protected_and_quarantine_metadata(self):
        box = self.base / 'quarantine'
        box.mkdir(parents=True)
        (box / 'stored.zip').write_bytes(b'unverified')
        (self.base / 'protected.json').write_text(json.dumps(['old']))
        with patch('zipfile.ZipFile', side_effect=AssertionError):
            quick = checkup.inspect(self.home, self.base)
        self.assertEqual(quick['rows'], {})
        self.assertEqual(quick['stored'], 10)
        self.assertEqual(quick['archives'], 1)
        (self.base / 'protected.json').write_text('{}')
        with self.assertRaises(ValueError):
            checkup.inspect(self.home, self.base)

    def test_does_not_offer_linked_files(self):
        os.link(self.old, self.home / 'extra')
        self.assertFalse(checkup.inspect(self.home, self.base)['rows']['old']['ready'])
