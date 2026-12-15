"""Synthetic previews and Windows quarantine integration fixtures."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import cleanup
import maintenance


@unittest.skipUnless(os.name == 'nt', 'Windows quarantine lock')
class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name).resolve()
        self.base = self.home / 'disk-care'
        self.group = next(name for name, rule in cleanup.RULES.items() if rule[1] == 'log')
        self.folder = self.home / cleanup.RULES[self.group][0]
        self.folder.mkdir(parents=True)
        self.now = time.time()
        self.old = self.now - 10 * cleanup.DAY

    def put(self, number, data=b'sample', *, old=True):
        path = self.folder / f'main{number}.log'
        path.write_bytes(data)
        if old:
            os.utime(path, (self.old, self.old))
        return path

    def test_preview_is_read_only_and_sample_is_bounded(self):
        for number in range(1, 24):
            self.put(number)
        plan = maintenance.preview(self.home, self.base, self.group)
        self.assertEqual(plan['files'], 23)
        self.assertEqual(plan['bytes'], 23 * len(b'sample'))
        self.assertEqual(len(plan['paths']), 20)
        self.assertEqual(sorted(plan['paths']), plan['paths'])
        self.assertFalse(self.base.exists())

    def test_only_unchanged_previewed_items_enter_quarantine(self):
        unchanged = self.put(1)
        changed = self.put(2)
        replaced = self.put(3)
        eligible_later = self.put(4, old=False)
        preview = maintenance.preview(self.home, self.base, self.group)
        self.assertEqual(preview['files'], 3)
        # Restore the exact original modification time after a same-size rewrite.
        old_ns = changed.stat().st_mtime_ns
        changed.write_bytes(b'change')
        os.utime(changed, ns=(old_ns, old_ns))
        replaced.rename(self.home / 'prior-file')
        replaced = self.put(3)
        os.utime(eligible_later, (self.old, self.old))
        newcomer = self.put(5)
        report = maintenance.apply(self.home, self.base, self.group, preview['token'])
        self.assertEqual(report['stats']['count'], 1)
        self.assertEqual(report['stats']['skipped'], 2)
        self.assertEqual(report['delta'], report['free'] - report['initial'])
        self.assertFalse(unchanged.exists())
        for path in changed, replaced, eligible_later, newcomer:
            self.assertTrue(path.is_file(), path)
        archives = list((self.base / 'quarantine').glob('*.zip'))
        self.assertEqual(len(archives), 1)
        self.assertEqual(cleanup.unpack(self.home, archives[0])[1], unchanged)
        self.assertEqual(cleanup.read_json(self.base / 'history.json', []), [report])
        with self.assertRaises(ValueError):
            maintenance.apply(self.home, self.base, self.group, preview['token'])

    def test_identical_change_stamp_cannot_hide_changed_content(self):
        candidate = self.put(1)
        old_ns = candidate.stat().st_mtime_ns
        with patch.object(maintenance, '_change_stamp', return_value=1):
            preview = maintenance.preview(self.home, self.base, self.group)
            candidate.write_bytes(b'change')
            os.utime(candidate, ns=(old_ns, old_ns))
            result = maintenance.apply(self.home, self.base, self.group, preview['token'])
        self.assertEqual(result['stats']['count'], 0)
        self.assertEqual(result['stats']['changed'], 1)
        self.assertEqual(candidate.read_bytes(), b'change')

    def test_handle_guard_rejects_rewrite_after_rescan(self):
        candidate = self.put(1)
        preview = maintenance.preview(self.home, self.base, self.group)
        original_hold = cleanup.hold

        def rewrite_before_open(*args, **kwargs):
            old_ns = candidate.stat().st_mtime_ns
            candidate.write_bytes(b'change')
            os.utime(candidate, ns=(old_ns, old_ns))
            return original_hold(*args, **kwargs)

        with patch.object(cleanup, 'hold', side_effect=rewrite_before_open):
            result = maintenance.apply(self.home, self.base, self.group, preview['token'])
        self.assertEqual(result['stats']['count'], 0)
        self.assertEqual(result['stats']['changed'], 1)
        self.assertEqual(candidate.read_bytes(), b'change')
        self.assertFalse(list((self.base / 'quarantine').glob('*.zip')))

    def test_wrong_scope_and_expired_tokens_make_no_changes(self):
        candidate = self.put(1)
        preview = maintenance.preview(self.home, self.base, self.group)
        with self.assertRaises(ValueError):
            maintenance.apply(self.home, self.base / 'other', self.group, preview['token'])
        with self.assertRaises(ValueError):
            maintenance.apply(self.home, self.base, self.group, 'unissued-token')
        with patch.object(maintenance.time, 'monotonic', return_value=time.monotonic() + 600):
            with self.assertRaises(ValueError):
                maintenance.apply(self.home, self.base, self.group, preview['token'])
        self.assertTrue(candidate.exists())
        self.assertFalse(self.base.exists())

    def test_protecting_group_invalidates_approved_items(self):
        candidate = self.put(1)
        plan = maintenance.preview(self.home, self.base, self.group)
        self.base.mkdir()
        cleanup.write_json(self.base / 'protected.json', [self.group])
        result = maintenance.apply(self.home, self.base, self.group, plan['token'])
        self.assertEqual(result['stats']['count'], 0)
        self.assertEqual(result['stats']['skipped'], 1)
        self.assertTrue(candidate.exists())
        self.assertFalse((self.base / 'quarantine').exists())

    def test_one_time_rule_cannot_be_previewed(self):
        candidate = self.put(1)
        once = 'synthetic_once'
        with patch.dict(cleanup.RULES, {once: cleanup.RULES[self.group]}):
            with self.assertRaises(ValueError):
                maintenance.preview(self.home, self.base, once)
        self.assertTrue(candidate.exists())
        self.assertFalse(self.base.exists())


if __name__ == '__main__':
    unittest.main()
