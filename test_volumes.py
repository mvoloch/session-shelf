from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

import volumes


class VolumeDiscoveryTests(unittest.TestCase):
    def test_linux_lists_safe_types_and_groups_aliases(self):
        inventory = r"""10 1 8:1 / / rw - ext4 /dev/sda1 rw
11 10 8:1 /data /mnt/Work\040Area rw - ext4 /dev/sda1 rw
12 10 8:2 / /mnt/data rw - ext4 /dev/sda2 rw
13 10 8:17 / /run/media/Backup rw - ntfs3 /dev/sdb1 rw
14 10 0:40 / /srv/Share rw - nfs user@host:/share rw
15 10 0:41 / /proc rw - proc proc rw
16 10 0:42 / /proc/sys/fs/binfmt_misc rw - autofs systemd-1 rw
17 16 0:43 / /proc/sys/fs/binfmt_misc rw - binfmt_misc binfmt_misc rw
18 10 7:1 / /snap/app/1 ro - squashfs /dev/loop1 ro
19 10 0:44 / /var/lib/docker/overlay2/merged rw - overlay overlay rw
20 10 0:45 / /run/user/1000/doc rw - fuse.portal portal rw"""
        usage = Mock(return_value=shutil._ntuple_diskusage(100, 20, 80))
        disk = {'8:1': 'sda', '8:2': 'sda', '8:17': 'sdb'}.get

        rows, issues = volumes._linux_rows(inventory, lambda _: 'removable', usage, disk)
        by_mount = {row['mount']: row for row in rows}

        self.assertEqual(issues, [])
        self.assertEqual(set(by_mount), {'/', '/mnt/data', '/run/media/Backup', '/srv/Share'})
        self.assertEqual(by_mount['/']['aliases'], ['/mnt/Work Area'])
        self.assertEqual(by_mount['/']['status'], 'measured')
        self.assertEqual(by_mount['/mnt/data']['kind'], 'fixed')
        self.assertEqual(by_mount['/run/media/Backup']['kind'], 'removable')
        self.assertEqual(by_mount['/srv/Share']['kind'], 'network')
        self.assertEqual(by_mount['/srv/Share']['status'], 'listed')
        self.assertNotIn('host', str(rows))
        self.assertEqual([call.args[0] for call in usage.call_args_list], ['/', '/mnt/data'])

    def test_linux_reports_malformed_and_failed_capacity(self):
        inventory = 'broken mount record\n10 1 8:1 / /fixed rw - ext4 /dev/sda1 rw'
        usage = Mock(side_effect=PermissionError('private path'))
        rows, issues = volumes._linux_rows(inventory, lambda _: 'fixed', usage)

        self.assertEqual(rows[0]['status'], 'unavailable')
        self.assertIsNone(rows[0]['total'])
        self.assertIsNone(rows[0]['free'])
        self.assertEqual(issues, [
            'Could not parse Linux mount entry 1.',
            'Capacity unavailable for /fixed.',
        ])

    def test_linux_reports_disk_without_mounted_filesystem(self):
        with TemporaryDirectory() as folder:
            sys_block = Path(folder)
            for disk_name, device in [('sda', '8:0'), ('nvme0n1', '259:0')]:
                disk = sys_block / disk_name
                (disk / 'holders').mkdir(parents=True)
                (disk / 'dev').write_text(device)
                (disk / 'size').write_text('512')
            partition = sys_block / 'sda' / 'sda1'
            (partition / 'holders').mkdir(parents=True)
            (partition / 'dev').write_text('8:1')
            (partition / 'partition').write_text('1')

            issues = volumes._linux_unmounted_issues('10 1 8:1 / / rw - ext4 /dev/sda1 rw', sys_block)

        self.assertEqual(issues, ['No mounted filesystem detected for Linux disk nvme0n1.'])

    def test_windows_guid_identity_survives_letter_changes(self):
        guid = '\\\\?\\Volume{1}\\'
        usage = Mock(return_value=shutil._ntuple_diskusage(100, 20, 80))
        rows, issues = volumes._windows_rows(
            [(guid, ['C:\\', 'C:\\mounted\\'], 3), ('second-guid', ['G:\\'], 6)],
            [('C:\\', 3), ('G:\\', 3), ('R:\\', 2), ('Z:\\', 4)],
            usage,
        )
        moved, _ = volumes._windows_rows([(guid, ['D:\\'], 3)], [], usage)

        self.assertEqual(issues, [])
        self.assertEqual(rows[0]['id'], moved[0]['id'])
        self.assertEqual(rows[0]['aliases'], ['C:\\mounted\\'])
        self.assertEqual(rows[0]['total'], 100)
        self.assertEqual(rows[0]['free'], 80)
        self.assertEqual([row['kind'] for row in rows], ['fixed', 'virtual', 'removable', 'network'])
        self.assertEqual([call.args[0] for call in usage.call_args_list], ['C:\\', 'D:\\'])

    def test_discover_returns_exact_public_shape(self):
        rows, issues = volumes.discover()
        self.assertTrue(all(isinstance(issue, str) for issue in issues))
        for row in rows:
            self.assertEqual(set(row), {'id', 'mount', 'kind', 'total', 'free', 'status', 'aliases'})
            self.assertRegex(row['id'], r'^[0-9a-f]{64}$')
            self.assertNotIn(row['mount'], row['aliases'])


if __name__ == '__main__':
    unittest.main()
