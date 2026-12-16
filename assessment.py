"""Read-only storage assessment. All findings are advisory."""
import hashlib
import os
import re
import stat
import time
from collections import defaultdict
from pathlib import Path

_FINDING_LIMIT = 500
_HASH_BYTE_LIMIT = 64 * 1024 * 1024
_HASH_FILE_LIMIT = 512
_HASH_GROUP_LIMIT = 100
_HASH_PATH_LIMIT = 50
_EXCLUDED_FOLDERS = {
    '.aws', '.ssh', '.gnupg', '.azure', '.kube', 'vm_bundles', 'vmware', 'virtual machines', 'virtualbox vms', 'wsl',
    'docker', 'hyper-v', 'virtual hard disks', 'virtualbox', '.vagrant.d',
    'vms', 'mobile documents', 'icloud drive', 'google drive', 'dropbox',
}
_VM_SUFFIXES = ('.ova', '.ovf', '.vbox', '.qcow', '.vmem', '.avhd', '.vmrs', '.vmsn', '.vhd', '.vhdx', '.vdi', '.vmdk', '.vmx', '.avhdx', '.qcow2',
                '.vmwarevm', '.pvm', '.utm')
_ARCHIVE_SUFFIXES = ('.zip', '.7z', '.rar', '.tar', '.tgz', '.gz', '.bz2',
                     '.xz', '.zst', '.bak', '.backup')
_DB_PATTERN = re.compile(r'\.(?:sqlite3?|db|mdb|accdb|ldb|duckdb)(?:-wal|-shm|-journal)?$')
_CLOUD_OR_REDIRECTED = 0x00441400 | 0x00040000


def _blocked(info):
    return (stat.S_ISLNK(info.st_mode)
            or bool(getattr(info, 'st_file_attributes', 0) & _CLOUD_OR_REDIRECTED))


def _excluded(path):
    name = path.name.casefold()
    if (name in _EXCLUDED_FOLDERS or name == 'onedrive'
            or name.startswith('onedrive - ') or name.endswith(_VM_SUFFIXES)):
        return 'Virtual machine or cloud storage is outside the scan boundary.'
    if name == '.git':
        return 'Git history and repository metadata are protected.'
    return None


def _mounts():
    """Read kernel mount metadata to detect same-device bind mounts on Linux."""
    if not os.path.exists('/proc/self/mountinfo'):
        return {}
    mounts = {}
    with open('/proc/self/mountinfo', 'rb') as stream:
        for line in stream:
            before, after = line.split(b' - ', 1)
            location = re.sub(rb'\\([0-7]{3})',
                              lambda match: bytes([int(match[1], 8)]),
                              before.split()[4])
            filesystem = after.split()[0]
            mounts[os.fsdecode(location)] = filesystem
    return mounts


def _root_info(path, mounts):
    if not path.is_absolute() or '..' in path.parts or path.drive.startswith('\\\\'):
        return None, 'Select an absolute local folder without parent references.'
    if os.name == 'nt' and not _fixed_drive(str(path.anchor)):
        return None, 'The selected drive is outside the fixed local drive boundary.'
    for part in (*reversed(path.parents), path):
        reason = _excluded(part)
        if reason:
            return None, reason
        filesystem = mounts.get(os.fspath(part), b'')
        if (filesystem.startswith((b'fuse', b'nfs', b'cifs', b'smb', b'9p'))
                or filesystem in {b'davfs', b'autofs', b'ceph', b'glusterfs'}):
            return None, 'Network, virtual or provider-mounted storage is excluded.'
        info = part.lstat()
        if _blocked(info):
            return None, 'A link, junction or offline placeholder is protected.'
    if not stat.S_ISDIR(info.st_mode):
        return None, 'The selected path is not a directory.'
    return info, None


if os.name == 'nt':
    import ctypes
    from ctypes import wintypes
    from functools import lru_cache

    class _StandardInfo(ctypes.Structure):
        _fields_ = [('allocation', ctypes.c_longlong), ('size', ctypes.c_longlong),
                    ('links', wintypes.DWORD), ('delete_pending', ctypes.c_ubyte),
                    ('directory', ctypes.c_ubyte)]

    class _CompressionInfo(ctypes.Structure):
        _fields_ = [('size', ctypes.c_longlong), ('format', wintypes.WORD),
                    ('shifts_and_reserved', ctypes.c_ubyte * 6)]

    class _AttributeInfo(ctypes.Structure):
        _fields_ = [('attributes', wintypes.DWORD), ('tag', wintypes.DWORD)]

    @lru_cache(maxsize=1)
    def _windows():
        api = ctypes.WinDLL('kernel32', use_last_error=True)
        api.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
        api.GetDriveTypeW.restype = wintypes.UINT
        api.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.HANDLE]
        api.CreateFileW.restype = wintypes.HANDLE
        api.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                     wintypes.LPVOID, wintypes.DWORD]
        api.GetFileInformationByHandleEx.restype = wintypes.BOOL
        api.CloseHandle.argtypes = [wintypes.HANDLE]
        return api

    @lru_cache(maxsize=64)
    def _fixed_drive(anchor):
        api = _windows()
        if api.GetDriveTypeW(anchor) != 3:
            return False
        label = ctypes.create_unicode_buffer(261)
        api.GetVolumeInformationW.argtypes = [
            wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD, wintypes.LPVOID,
            wintypes.LPVOID, wintypes.LPVOID, wintypes.LPWSTR, wintypes.DWORD,
        ]
        if not api.GetVolumeInformationW(anchor, label, len(label), None, None, None, None, 0):
            raise ctypes.WinError(ctypes.get_last_error())
        return label.value.casefold() not in {'google drive', 'google drive file stream'}

    def _windows_info(handle, kind, info):
        if not _windows().GetFileInformationByHandleEx(
                handle, kind, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        return info

    def _windows_open(path, access):
        api = _windows()
        # OPEN_EXISTING, OPEN_REPARSE_POINT and OPEN_NO_RECALL.
        native_path = '\\\\?\\' + os.fspath(path)
        handle = api.CreateFileW(native_path, access, 7, None, 3, 0x00300000, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            attributes = _windows_info(handle, 9, _AttributeInfo()).attributes
            if attributes & (_CLOUD_OR_REDIRECTED | 0x10):
                raise OSError('File became a protected path.')
            return handle
        except BaseException:
            api.CloseHandle(handle)
            raise


def _allocated(path, info):
    if os.name == 'nt':
        handle = _windows_open(path, 0)
        try:
            if getattr(info, 'st_file_attributes', 0) & 0xA00:
                return _windows_info(handle, 8, _CompressionInfo()).size
            return _windows_info(handle, 1, _StandardInfo()).allocation
        finally:
            _windows().CloseHandle(handle)
    blocks = getattr(info, 'st_blocks', None)
    return blocks * 512 if blocks is not None else None


def _identity(info):
    return (info.st_dev, info.st_ino) if info.st_ino else None


def _signature(info):
    # Windows exposes creation time in st_ctime via lstat on some Python
    # versions and change time via fstat. Compare portable fields there.
    change = info.st_ctime_ns if os.name != 'nt' else None
    return (_identity(info), info.st_mode, info.st_size, info.st_mtime_ns, change)


def _protection(path):
    name = path.name.casefold()
    if _DB_PATTERN.search(name) or name in {'current', 'lock', 'locked'}:
        return 'Database or lock metadata may be in use.'
    if name.endswith(_ARCHIVE_SUFFIXES):
        return 'Archive or backup may be needed for recovery.'
    if name in ('credentials.json','auth.json','token.json','tokens.json','secrets.json','.npmrc','.git-credentials','cookies') or name.startswith(('.env', 'id_rsa', 'id_ed25519')) or name.endswith(('.key', '.pem', '.pfx')):
        return 'The name indicates possible credentials or key material.'
    return None


def _review(path, info, now):
    name = path.name.casefold()
    if name.endswith(('.orphan', '.partial', '.crdownload', '.part', '.tmp', '.dmp')):
        return 'The name suggests an orphan, partial download or dump. Confirm its owner and dependencies.'
    if now - info.st_mtime >= 60 * 86400 and re.search(
            r'(?:^|[ ._-])(?:copy|cópia|old|orig)(?:$|[ ._-])|\(\d+\)$',
            path.stem.casefold()):
        return 'The name and modification date suggest an old copy. Confirm whether it contains unique work.'
    return None


def _fingerprint(path, expected, mounts):
    parent, _ = _root_info(path.parent, mounts)
    current = path.lstat()
    if parent is None or _blocked(current) or _signature(current) != expected:
        raise OSError('File changed before content verification.')
    if os.name == 'nt':
        import msvcrt
        handle = _windows_open(path, 0x80000000)
        try:
            fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
        except BaseException:
            _windows().CloseHandle(handle)
            raise
    else:
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if _signature(os.fstat(stream.fileno())) != expected:
            raise OSError('File changed before content verification.')
        digest = hashlib.sha256()
        remaining = current.st_size
        while remaining:
            data = stream.read(min(remaining, 1024 * 1024))
            if not data:
                raise OSError('File shrank during content verification.')
            digest.update(data)
            remaining -= len(data)
        if (_signature(os.fstat(stream.fileno())) != expected
                or _signature(path.lstat()) != expected):
            raise OSError('File changed during content verification.')
    return digest.hexdigest()


def scan(roots: list[Path], *, max_files=200000, hash_duplicates=False, observer=None) -> dict:
    """Measure regular files under local roots.

    Counts logical bytes per observed file name and allocated bytes once per
    known file identity. Unknown counts files whose allocation could not be
    attributed. Skipped counts policy boundaries, each of uncertain size.
    Complete refers to observed coverage, with exclusions and limits reported.
    Directory metadata allocation and shared extents are outside these totals.
    """
    if isinstance(max_files, bool) or not isinstance(max_files, int) or max_files < 1:
        raise ValueError('max_files must be a positive integer.')
    result = dict(files=0, logical=0, allocated=0, unknown=0, skipped=0, errors=0,
                  complete=False, groups=[], findings=[], duplicates=[],
                  decision_counts={'Protected': 0, 'Review': 0}, findings_omitted=0, limit_reached=False, hash_files=0,
                  hash_bytes=0, hash_limited=False, hash_errors=0,
                  duplicate_groups_omitted=0, duplicate_paths_omitted=0)
    try:
        mounts = _mounts()
    except (OSError, IndexError, ValueError):
        result['errors'] += 1
        return result
    directories = set()
    files = set()
    candidates = defaultdict(list)
    now = time.time()
    entries_seen = 0
    entries_limit = max(1024, max_files * 4)

    def finding(path, decision, reason, size=0):
        counts = result['decision_counts']
        counts[decision] += 1
        samples = result['findings']
        row = dict(path=str(path), decision=decision, reason=reason, bytes=size)
        if len(samples) < _FINDING_LIMIT:
            samples.append(row)
        else:
            result['findings_omitted'] += 1
            if counts[decision] == 1 and len(samples) > 1:
                samples[-1] = row

    for root in sorted(set(map(Path, roots)), key=lambda item: (len(item.parts), str(item))):
        try:
            root_info, reason = _root_info(root, mounts)
        except OSError:
            result['errors'] += 1
            finding(root, 'Protected', 'The selected folder could not be read.')
            continue
        if reason:
            result['skipped'] += 1
            finding(root, 'Protected', reason)
            continue
        if _identity(root_info) in directories:
            continue
        group = dict(path=str(root), files=0, logical=0, allocated=0)
        result['groups'].append(group)
        pending = [(root, _identity(root_info))]
        while pending and not result['limit_reached']:
            folder, expected_dir = pending.pop()
            try:
                info = folder.lstat()
                if (_blocked(info) or not stat.S_ISDIR(info.st_mode)
                        or info.st_dev != root_info.st_dev or _identity(info) != expected_dir):
                    result['skipped'] += 1
                    finding(folder, 'Protected', 'Folder identity or boundary changed during the scan.')
                    continue
                if expected_dir is not None:
                    if expected_dir in directories:
                        continue
                    directories.add(expected_dir)
                if observer is not None:
                    observer.folder(folder)
                with os.scandir(folder) as entries:
                    for entry in entries:
                        if entries_seen >= entries_limit:
                            result['limit_reached'] = True
                            break
                        entries_seen += 1
                        path = Path(entry.path)
                        reason = _excluded(path)
                        if entry.path in mounts:
                            reason = 'A mount boundary is outside this root.'
                        if reason:
                            result['skipped'] += 1
                            finding(path, 'Protected', reason)
                            if path.name.casefold() == '.git':
                                finding(folder, 'Review', 'Git metadata identifies a checkout. Confirm remote, local changes and unpublished work before classifying a clone.')
                            continue
                        try:
                            info = path.lstat() if os.name == 'nt' else entry.stat(follow_symlinks=False)
                        except OSError:
                            result['errors'] += 1
                            finding(path, 'Protected', 'Entry metadata could not be read.')
                            continue
                        if _blocked(info) or info.st_dev != root_info.st_dev:
                            result['skipped'] += 1
                            finding(path, 'Protected', 'A link, mount, junction or offline placeholder is protected.')
                            continue
                        identity = _identity(info)
                        if stat.S_ISDIR(info.st_mode):
                            pending.append((path, identity))
                            continue
                        if not stat.S_ISREG(info.st_mode):
                            result['skipped'] += 1
                            finding(path, 'Protected', 'Special filesystem entries are outside this assessment.')
                            continue
                        if result['files'] >= max_files:
                            result['limit_reached'] = True
                            break
                        for totals in (result, group):
                            totals['files'] += 1
                            totals['logical'] += info.st_size
                        unique = identity is not None and identity not in files
                        if unique or identity is None:
                            try:
                                allocation = _allocated(path, info) if identity is not None or info.st_nlink == 1 else None
                            except OSError:
                                allocation = None
                                result['errors'] += 1
                            if allocation is None:
                                result['unknown'] += 1
                            else:
                                if unique:
                                    files.add(identity)
                                for totals in (result, group):
                                    totals['allocated'] += allocation
                        protection = _protection(path)
                        if observer is not None:
                            observer.file(path, info, allocation if unique else None, protection)
                        if protection:
                            finding(path, 'Protected', protection, info.st_size)
                        else:
                            reason = _review(path, info, now)
                            if reason:
                                finding(path, 'Review', reason, info.st_size)
                            if (hash_duplicates and unique and identity in files
                                    and info.st_nlink == 1 and info.st_size):
                                candidates[info.st_size].append((path, _signature(info)))
            except OSError:
                result['errors'] += 1
                finding(folder, 'Protected', 'Folder contents could not be read.')
        if result['limit_reached']:
            break

    for size, paths in sorted(candidates.items()):
        if len(paths) < 2:
            continue
        matches = defaultdict(list)
        for path, signature in paths:
            if (result['hash_files'] >= _HASH_FILE_LIMIT
                    or size > _HASH_BYTE_LIMIT - result['hash_bytes']):
                result['hash_limited'] = True
                break
            result['hash_files'] += 1
            result['hash_bytes'] += size
            try:
                digest = _fingerprint(path, signature, mounts)
            except OSError:
                result['hash_errors'] += 1
                continue
            matches[digest].append(str(path))
        for matching_paths in matches.values():
            if len(matching_paths) >= 2:
                if len(result['duplicates']) >= _HASH_GROUP_LIMIT:
                    result['duplicate_groups_omitted'] += 1
                    continue
                result['duplicate_paths_omitted'] += max(0, len(matching_paths) - _HASH_PATH_LIMIT)
                result['duplicates'].append(dict(paths=sorted(matching_paths)[:_HASH_PATH_LIMIT],
                                                 bytes=size))
    result['complete'] = not any(result[key] for key in
                                 ('unknown', 'skipped', 'errors', 'limit_reached', 'hash_errors', 'hash_limited'))
    return result
