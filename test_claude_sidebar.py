import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import claude_sidebar as adapter


class ClaudeSidebarTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.base = Path(sandbox.name).resolve()
        self.root = self.base / 'profile'
        self.folder = self.root / 'claude-code-sessions'
        self.folder.mkdir(parents=True)
        self.card = self.folder / 'local_aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee.json'
        self.ident = '11111111-2222-3333-4444-555555555555'
        self.backup = self.base / 'backup.json'
        self.now = time.time()
        self.old = int(self.now - 10 * 86400)
        mock = patch.object(adapter, '_app_closed', return_value=True)
        self.app_closed = mock.start()
        self.addCleanup(mock.stop)

    def write(self, path=None, **extra):
        path = path or self.card
        payload = dict(sessionId=path.stem, cliSessionId=self.ident, lastActivityAt=self.old * 1000,
                       status='idle', isArchived=False, title='Test card', nested={'isArchived': False})
        payload.update(extra)
        raw = (json.dumps(payload, indent=2) + '\n').encode()
        path.write_bytes(raw)
        os.utime(path, (self.old, self.old))
        return raw

    def scan(self, blocked=None):
        return adapter.scan(self.root, 7, blocked if blocked is not None else set())

    def change(self, row, archive=True, blocked=None):
        adapter.change(self.root, row, archive, 7, blocked if blocked is not None else set(), self.backup)

    def test_archive_and_undo_exact_bytes(self):
        raw = self.write()
        row, = self.scan()
        self.assertEqual(row['id'], self.ident)
        self.assertEqual(row['activity'], self.old)
        self.change(json.loads(json.dumps(row)))
        self.assertEqual(self.backup.read_bytes(), raw)
        self.assertEqual(self.card.read_bytes(), raw.replace(b'"isArchived": false', b'"isArchived": true', 1))
        self.assertEqual(self.scan(), [])
        self.change(row, archive=False)
        self.assertEqual(self.card.read_bytes(), raw)
        self.assertEqual(self.card.stat().st_mtime, self.old)

    def test_app_open_before_and_at_replacement(self):
        raw = self.write()
        row, = self.scan()
        self.app_closed.return_value = False
        with self.assertRaises(PermissionError):
            self.change(row)
        self.assertFalse(self.backup.exists())
        self.app_closed.side_effect = [True, False]
        with self.assertRaises(PermissionError):
            self.change(row)
        self.assertEqual(self.backup.read_bytes(), raw)
        self.assertEqual(self.card.read_bytes(), raw)

    def test_protection_and_timestamps(self):
        for extra in (dict(updatedAt=int(self.now * 1000)), dict(isPinned=True), dict(scheduledTaskId='task'),
                      dict(cwd='C:\\workspace\\.worktrees\\test'), dict(status='running'),
                      dict(nested={'createdAt': 'invalid'}), dict(pendingApprovalCount=1)):
            with self.subTest(extra=extra):
                self.write(**extra)
                self.assertEqual(self.scan(), [])
        self.write(lastActivityAt=(self.old - 86400) * 1000)
        os.utime(self.card, (self.now, self.now))
        self.assertEqual(self.scan(), [])
        self.write()
        self.assertEqual(self.scan({self.ident}), [])
        with self.assertRaises(ValueError):
            adapter.scan(self.root, 6, set())

    def test_duplicate_cli_and_local_ids(self):
        self.write()
        nested = self.folder / 'nested'
        nested.mkdir()
        duplicate_cli = nested / 'local_baaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee.json'
        self.write(duplicate_cli, isArchived=True)
        self.assertEqual(self.scan(), [])
        duplicate_cli.unlink()
        self.write(nested / self.card.name, cliSessionId='99999999-2222-3333-4444-555555555555')
        self.assertEqual(self.scan(), [])

    def test_stale_proof_and_modified_archived_card(self):
        self.write()
        row, = self.scan()
        changed = self.write(title='Changed after review')
        with self.assertRaises(ValueError):
            self.change(row)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.card.read_bytes(), changed)
        new_row, = self.scan()
        self.change(new_row)
        edited = self.card.read_bytes() + b' '
        self.card.write_bytes(edited)
        with self.assertRaises(ValueError):
            self.change(new_row, archive=False)
        self.assertEqual(self.card.read_bytes(), edited)

    def test_backup_collision_and_corrupt_backup(self):
        original = self.write()
        row, = self.scan()
        self.backup.write_bytes(b'existing backup')
        with self.assertRaises(OSError):
            self.change(row)
        self.assertEqual(self.backup.read_bytes(), b'existing backup')
        self.assertEqual(self.card.read_bytes(), original)
        self.backup.unlink()
        self.change(row)
        archived = self.card.read_bytes()
        self.backup.write_bytes(b'corrupted')
        with self.assertRaises(ValueError):
            self.change(row, archive=False)
        self.assertEqual(self.card.read_bytes(), archived)

    def test_dynamic_protection_at_replacement(self):
        raw = self.write()
        row, = self.scan()
        ident = self.ident

        class LateBlock(set):
            checks = 0

            def __contains__(self, value):
                self.checks += 1
                return self.checks >= 5 and value == ident

        with self.assertRaises(ValueError):
            self.change(row, blocked=LateBlock())
        self.assertEqual(self.card.read_bytes(), raw)

    def test_missing_archive_field_and_utf8_bom(self):
        original = self.write().replace(b'  "isArchived": false,\n', b'', 1)
        original = b'\xef\xbb\xbf' + original
        self.card.write_bytes(original)
        os.utime(self.card, (self.old, self.old))
        row, = self.scan()
        self.change(row)
        self.assertEqual(self.card.read_bytes(), original.replace(b'{', b'{"isArchived":true,', 1))
        self.change(row, archive=False)
        self.assertEqual(self.card.read_bytes(), original)

    def test_malformed_card_blocks_uniqueness_check(self):
        self.write()
        row, = self.scan()
        other = self.folder / "local_incomplete.json"
        other.write_bytes(b'{"cliSessionId":')
        with self.assertRaises(ValueError):
            self.change(row)
        self.assertFalse(self.backup.exists())

    def test_hardlinked_card_is_ineligible(self):
        self.write()
        try:
            os.link(self.card, self.base / 'other.json')
        except OSError:
            self.skipTest('hard links unavailable')
        with self.assertRaises(ValueError):
            self.scan()


if __name__ == '__main__':
    unittest.main()
