"""Synthetic fixtures for the read-only assessment."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import assessment


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def put(self, relative, content=b'test'):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_overlap_and_hardlinks(self):
        original = self.put('one/original')
        alias = self.root / 'two'
        try:
            os.link(original, alias)
        except OSError as exc:
            self.skipTest(str(exc))
        report = assessment.scan([original.parent, self.root, self.root])
        self.assertTrue(report['complete'])
        self.assertEqual(report['files'], 2)
        self.assertEqual(report['logical'], 8)
        self.assertEqual(report['allocated'], assessment._allocated(original, original.stat()))
        self.assertEqual(len(report['groups']), 1)
        json.dumps(report)

    def test_sparse_file_allocation_is_less_than_its_logical_size(self):
        sparse = self.root / 'sparse'
        with sparse.open('wb') as stream:
            if os.name == 'nt':
                import ctypes
                import msvcrt
                from ctypes import wintypes

                enable_sparse = ctypes.WinDLL('kernel32', use_last_error=True).DeviceIoControl
                enable_sparse.argtypes = [
                    wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                    wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                    wintypes.LPVOID,
                ]
                enable_sparse.restype = wintypes.BOOL
                returned = wintypes.DWORD()
                if not enable_sparse(msvcrt.get_osfhandle(stream.fileno()), 0x900C4,
                                     None, 0, None, 0, ctypes.byref(returned), None):
                    self.skipTest('Fixture filesystem does not support creating sparse files.')
            stream.seek(8 * 1024 * 1024)
            stream.write(b'x')
        report = assessment.scan([self.root])
        self.assertTrue(report['complete'])
        self.assertEqual(report['logical'], 8 * 1024 * 1024 + 1)
        self.assertLess(report['allocated'], report['logical'])

    def test_policy_boundaries_and_review(self):
        self.put('VirtualBox VMs/private.any')
        self.put('OneDrive - Work/private.any')
        self.put('disk.qcow2')
        self.put('project/.git/config')
        self.put('project/data.sqlite-wal')
        self.put('project/snapshot.tar.gz')
        self.put('project/download.partial')
        old = self.put('project/document copy.txt')
        os.utime(old, (1, 1))
        report = assessment.scan([self.root])
        self.assertEqual(report['files'], 4)
        self.assertEqual(report['skipped'], 4)
        self.assertFalse(report['complete'])
        decisions = {Path(row['path']).name: row['decision'] for row in report['findings']}
        self.assertEqual(decisions['data.sqlite-wal'], 'Protected')
        self.assertEqual(decisions['snapshot.tar.gz'], 'Protected')
        self.assertEqual(decisions['download.partial'], 'Review')
        self.assertEqual(decisions['document copy.txt'], 'Review')
        self.assertEqual(decisions['project'], 'Review')

    def test_mount_and_link_are_not_traversed(self):
        mount = self.put('mount/child').parent
        elsewhere = self.put('elsewhere/child').parent
        link = self.root / 'link'
        try:
            link.symlink_to(elsewhere, target_is_directory=True)
        except OSError:
            link = None
        with patch.object(assessment, '_mounts', return_value={str(mount): b'tmpfs'}):
            report = assessment.scan([self.root])
        self.assertEqual(report['files'], 1)
        self.assertEqual(report['skipped'], 1 + int(link is not None))

    def test_explicit_mount_is_included_as_its_own_root(self):
        mount = self.put('mount/child').parent
        self.put('local')
        with patch.object(assessment, '_mounts', return_value={str(mount): b'tmpfs'}):
            report = assessment.scan([self.root, mount])
        self.assertEqual(report['files'], 2)
        self.assertEqual([group['files'] for group in report['groups']], [1, 1])
        self.assertEqual(report['skipped'], 1)

    def test_finding_samples_include_both_decisions_and_count_omissions(self):
        self.put('one.db')
        self.put('two.db')
        self.put('d/possible.orphan')
        with patch.object(assessment, '_FINDING_LIMIT', 2):
            report = assessment.scan([self.root])
        self.assertEqual(report['decision_counts'], {'Protected': 2, 'Review': 1})
        self.assertEqual(report['findings_omitted'], 1)
        self.assertEqual({row['decision'] for row in report['findings']}, {'Protected', 'Review'})

    def test_duplicate_hash_requires_opt_in_and_excludes_protected_files(self):
        first = self.put('first')
        second = self.put('second')
        self.put('different', b'else')
        self.put('protected.zip')
        with patch.object(assessment, '_fingerprint', side_effect=AssertionError):
            self.assertFalse(assessment.scan([self.root])['duplicates'])
        report = assessment.scan([self.root], hash_duplicates=True)
        self.assertEqual(report['hash_errors'], 0)
        self.assertEqual(report['hash_files'], 3)
        self.assertEqual(report['duplicates'], [{
            'paths': sorted([str(first), str(second)]), 'bytes': 4,
        }])

    def test_hash_budget(self):
        self.put('first')
        self.put('second')
        with patch.object(assessment, '_HASH_BYTE_LIMIT', 4):
            report = assessment.scan([self.root], hash_duplicates=True)
        self.assertTrue(report['hash_limited'])
        self.assertEqual(report['hash_bytes'], 4)
        self.assertFalse(report['duplicates'])

    def test_file_and_output_limits(self):
        for index in range(4):
            self.put(f'{index}.db')
        with patch.object(assessment, '_FINDING_LIMIT', 1):
            report = assessment.scan([self.root], max_files=3)
        self.assertEqual(report['files'], 3)
        self.assertEqual(len(report['findings']), 1)
        self.assertEqual(report['findings_omitted'], 2)
        self.assertTrue(report['limit_reached'])
        self.assertFalse(report['complete'])
        self.assertTrue(assessment.scan([self.root], max_files=4)['complete'])

    def test_unknown_allocation_and_failed_root_are_reported(self):
        self.put('ordinary')
        with patch.object(assessment, '_allocated', return_value=None):
            report = assessment.scan([self.root, self.root.parent / 'missing-assessment-fixture'])
        self.assertEqual(report['files'], 1)
        self.assertEqual(report['unknown'], 1)
        self.assertEqual(report['allocated'], 0)
        self.assertEqual(report['errors'], 1)
        self.assertFalse(report['complete'])


if __name__ == '__main__':
    unittest.main()
