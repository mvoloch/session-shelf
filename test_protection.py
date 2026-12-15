import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from protection import Protection


RESTIC = Path(os.environ.get('SHELF_RESTIC', ''))


@unittest.skipUnless(RESTIC.is_file(), 'Set SHELF_RESTIC to the Restic executable.')
class ProtectionTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory).resolve()
        self.source = self.root / 'source'
        self.source.mkdir()
        self.repository = self.root / 'repository'
        self.repository.mkdir()
        self.recovery = self.root / 'recovery'
        self.recovery.mkdir()
        self.vault = Protection(RESTIC.resolve(), self.repository, 'Synthetic test password')

    def test_independent_repositories_and_no_overwrite(self):
        (self.source / 'nested').mkdir()
        (self.source / 'nested' / 'café.txt').write_bytes(b'test\n')
        (self.source / 'empty').mkdir()
        (self.source / 'zero').touch()
        (self.recovery / 'existing.txt').write_bytes(b'preserve')
        second = self.root / 'second repository'
        second.mkdir()
        other = Protection(RESTIC.resolve(), second, 'Different synthetic password')
        a = self.vault.save(self.source)
        b = other.save(self.source)
        self.assertNotEqual(a['snapshot'], b['snapshot'])
        self.assertEqual(self.vault.entries()[0]['snapshot'], a['snapshot'])
        self.assertEqual(other.entries()[0]['snapshot'], b['snapshot'])
        self.assertTrue(a['verified'])
        self.assertTrue(a['complete'])
        self.assertEqual((a['files'], a['bytes']), (2, 5))
        (self.source / 'nested' / 'café.txt').unlink()
        for vault, saved in ((self.vault, a), (other, b)):
            recovered = vault.restore(saved['snapshot'], self.recovery)
            path = Path(recovered['path'])
            self.assertEqual((path / 'nested' / 'café.txt').read_bytes(), b'test\n')
            self.assertTrue((path / 'empty').is_dir())
            self.assertEqual((path / 'zero').read_bytes(), b'')
        self.assertEqual((self.recovery / 'existing.txt').read_bytes(), b'preserve')
        self.assertEqual(len(list(self.recovery.iterdir())), 3)
        wrong_key = Protection(RESTIC.resolve(), second, 'Wrong synthetic password')
        with self.assertRaisesRegex(RuntimeError, 'password'):
            wrong_key.entries()

    def test_exclusions_are_reported_and_partial(self):
        (self.source / 'disk.vhdx').write_bytes(b'synthetic VM')
        (self.source / '.env').write_bytes(b'synthetic credential')
        (self.source / 'valid.txt').write_bytes(b'fixture')
        try:
            (self.source / 'link').symlink_to(self.root, target_is_directory=True)
        except OSError:
            link = False
        else:
            link = True
        saved = self.vault.save(self.source)
        self.assertTrue(saved['verified'])
        self.assertFalse(saved['complete'])
        excluded_names = {entry['path'] for entry in saved['skipped']}
        self.assertEqual(excluded_names, {'.env', 'disk.vhdx'} | ({'link'} if link else set()))
        recovered = self.vault.restore(saved['snapshot'], self.recovery)
        self.assertEqual(recovered['skipped'], saved['skipped'])
        self.assertEqual([p.name for p in Path(recovered['path']).iterdir()], ['valid.txt'])

    def test_blocks_sqlite_with_unexpected_extension(self):
        database = sqlite3.connect(self.source / 'data.bin')
        try:
            database.execute('create table fixture (id integer)')
            database.commit()
        finally:
            database.close()
        with self.assertRaisesRegex(ValueError, 'SQLite'):
            self.vault.save(self.source)
        self.assertEqual(list(self.repository.iterdir()), [])

    def test_failed_verification_does_not_publish(self):
        (self.source / 'valid.txt').write_bytes(b'fixture')
        with patch.object(self.vault, '_recover', side_effect=RuntimeError('fixture failure')):
            with self.assertRaisesRegex(RuntimeError, 'fixture failure'):
                self.vault.save(self.source)
        self.assertEqual(self.vault.entries(), [])
        saved = self.vault.save(self.source)
        with patch.object(self.vault, '_recover', side_effect=RuntimeError('fixture failure')):
            with self.assertRaisesRegex(RuntimeError, 'fixture failure'):
                self.vault.restore(saved['snapshot'], self.recovery)
        self.assertEqual(list(self.recovery.iterdir()), [])

    def test_repo_inside_selected_source_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.vault.save(self.root)

    def test_blocks_sqlite_sidecar_before_traversing_it(self):
        sidecar = self.source / 'data-wal'
        sidecar.mkdir()
        with patch.object(Path, 'iterdir', autospec=True, side_effect=Path.iterdir) as scan:
            with self.assertRaisesRegex(ValueError, 'SQLite'):
                self.vault.save(self.source)
        self.assertNotIn(sidecar, [call.args[0] for call in scan.call_args_list])
        self.assertEqual(list(self.repository.iterdir()), [])

    def test_nested_virtual_machine_and_cloud_sources_are_rejected(self):
        for name in ('machine.vmwarevm', 'OneDrive - Synthetic', 'Dropbox'):
            with self.subTest(name=name):
                path = self.source / name / 'nested'
                path.mkdir(parents=True)
                with self.assertRaisesRegex(ValueError, 'virtual machine and known cloud'):
                    self.vault.save(path)


if __name__ == '__main__':
    unittest.main()
