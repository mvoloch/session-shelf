"""Store the assistant's planning preferences in the report-only discovery plan."""
from contextlib import closing
from itertools import combinations
import json
import os
from pathlib import Path
import re
import sqlite3
import stat

import discovery
import jobs


SCHEMA = 1
KEYS = {
    'projectRoot', 'backupDestinations', 'coordinator', 'interval', 'hour',
    'retentionDays', 'automation', 'indexText',
}
AUTOMATION = {'assess', 'backup', 'archive', 'quarantine'}
LOCAL_LINUX_FILESYSTEMS = {
    'btrfs', 'exfat', 'ext2', 'ext3', 'ext4', 'f2fs', 'ntfs3', 'overlay',
    'ramfs', 'tmpfs', 'vfat', 'xfs', 'zfs',
}


def _windows_local(anchor):
    import ctypes

    kernel = ctypes.windll.kernel32
    if kernel.GetDriveTypeW(ctypes.c_wchar_p(anchor)) not in (2, 3):
        return False
    target = ctypes.create_unicode_buffer(4096)
    drive = ctypes.c_wchar_p(anchor[:2])
    if not kernel.QueryDosDeviceW(drive, target, len(target)):
        return False
    return re.fullmatch(r'\\Device\\HarddiskVolume\d+', target.value, re.IGNORECASE) is not None


def _linux_local(path):
    # Read kernel mount metadata before probing the requested directory.
    mountinfo = Path('/proc/self/mountinfo').read_text(encoding='utf-8', errors='surrogateescape')
    local = False
    for line in mountinfo.splitlines():
        mount, filesystem = line.split(' - ', 1)
        mountpoint = Path(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), mount.split()[4]))
        if path.is_relative_to(mountpoint):
            if filesystem.split()[0] not in LOCAL_LINUX_FILESYSTEMS:
                return False
            local = True
    return local


def _directory(value):
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Choose an absolute local directory')
    try:
        if os.name == 'nt':
            reserved = getattr(os.path, 'isreserved', lambda part: Path(part).is_reserved())
            if (not re.fullmatch(r'[a-zA-Z]:\\', path.anchor)
                    or any(part.endswith((' ', '.')) or ':' in part or reserved(part)
                           for part in path.parts[1:])
                    or not _windows_local(path.anchor)):
                raise ValueError('Choose a directory on a local Windows drive')
        elif value.startswith('//') or not _linux_local(path):
            raise ValueError('Choose a directory on a local filesystem')
        for component in (*reversed(path.parents), path):
            entry = component.lstat()
            if (not stat.S_ISDIR(entry.st_mode)
                    or getattr(entry, 'st_file_attributes', 0) & 0x441400):
                raise ValueError('Choose a directory without links or redirects')
        return path.resolve(strict=True)
    except OSError as exc:
        raise ValueError('Choose an existing accessible directory') from exc


def _valid_path(value):
    return type(value) is str and len(value) <= 4096 and not any(ord(c) < 32 for c in value)


def _preferences(value, *, check_paths=False):
    if type(value) is not dict or value.keys() != KEYS:
        raise ValueError('Invalid setup preferences')
    backups = value['backupDestinations']
    automation = value['automation']
    if (not _valid_path(value['projectRoot']) or type(backups) is not list
            or len(backups) > 2 or not all(map(_valid_path, backups))):
        raise ValueError('Invalid directory preferences')
    if (value['coordinator'] not in ('local', 'review') or value['interval'] not in ('manual', 'daily')
            or type(value['hour']) is not int or not 0 <= value['hour'] <= 23
            or type(value['retentionDays']) is not int or value['retentionDays'] < 7
            or type(value['indexText']) is not bool):
        raise ValueError('Invalid coordination or retention preferences')
    if (type(automation) is not list or any(type(item) is not str for item in automation)
            or len(automation) != len(set(automation)) or not set(automation) <= AUTOMATION):
        raise ValueError('Invalid automation preferences')
    if check_paths:
        paths = [_directory(path) for path in (value['projectRoot'], *backups) if path]
        if any(a.is_relative_to(b) or b.is_relative_to(a) for a, b in combinations(paths, 2)):
            raise ValueError('Project and backup directories must not overlap')
    return value


def _paired():
    path = discovery.safe(jobs.ROOT / 'jobs.sqlite')
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        row = db.execute("SELECT value FROM settings WHERE name = 'peers'").fetchone()
    if row is None:
        return []
    peers = json.loads(row[0])
    if type(peers) is not dict or any(not discovery.ID.fullmatch(ident) for ident in peers):
        raise ValueError('Invalid paired device settings')
    return list(peers)


def _result(inventory, paired):
    saved = inventory['plan'].get('setup')
    preferences = None
    if saved is not None:
        if type(saved) is not dict or type(saved.get('schema')) is not int or saved['schema'] != SCHEMA:
            raise ValueError('Unsupported setup preferences')
        preferences = _preferences(saved.get('preferences'))
    return dict(inventory=inventory, preferences=preferences, paired=paired)


def load():
    return _result(discovery.inventory(discovery.STATE), _paired())


def save(choices, preferences):
    setup = dict(schema=SCHEMA, preferences=_preferences(preferences, check_paths=True))
    paired = _paired()
    return _result(discovery.configure(choices, discovery.STATE, setup=setup), paired)


def reset():
    paired = _paired()
    return _result(discovery.configure({}, discovery.STATE, setup=None), paired)
