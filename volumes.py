"""Discover mounted storage using system metadata and fixed-volume capacity probes."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import sys
import stat


_WINDOWS_KINDS = {2: 'removable', 3: 'fixed', 4: 'network', 5: 'removable', 6: 'virtual'}
_PSEUDO_FILESYSTEMS = {
    'autofs', 'binfmt_misc', 'bpf', 'cgroup', 'cgroup2', 'configfs', 'debugfs',
    'devpts', 'devtmpfs', 'efivarfs', 'fuse.portal', 'fusectl', 'hugetlbfs', 'mqueue', 'nsfs',
    'proc', 'pstore', 'ramfs', 'rootfs', 'rpc_pipefs', 'securityfs', 'selinuxfs',
    'smackfs', 'sysfs', 'tmpfs', 'tracefs',
}
_NETWORK_FILESYSTEMS = {
    '9p', 'afs', 'ceph', 'cifs', 'davfs', 'fuse.ceph', 'fuse.davfs',
    'fuse.glusterfs', 'fuse.rclone', 'fuse.sshfs', 'glusterfs', 'ncpfs',
    'nfs', 'nfs4', 'smb3', 'smbfs', 'virtiofs',
}
_MOUNT_ESCAPE = re.compile(r'\\(040|011|012|134)')


def _unescape_mount(value):
    return _MOUNT_ESCAPE.sub(lambda match: chr(int(match[1], 8)), value)


def _record(platform, identity, mounts, kind, *, available=True):
    mount, *aliases = sorted(
        set(mounts), key=lambda path: (len(path), path.casefold(), path),
    )
    identifier = hashlib.sha256(f'{platform}\0{identity}'.encode('utf-8', 'surrogateescape'))
    return {
        'id': identifier.hexdigest(), 'mount': mount, 'kind': kind,
        'total': None, 'free': None, 'status': 'listed' if available else 'unavailable',
        'aliases': aliases,
    }


def _measure(row, issues, usage):
    if row['kind'] != 'fixed' or row['status'] != 'listed':
        return
    for path in [row['mount'], *row['aliases']]:
        try:
            capacity = usage(path)
        except OSError:
            continue
        row.update(total=capacity.total, free=capacity.free, status='measured')
        return
    row['status'] = 'unavailable'
    issues.append(f"Capacity unavailable for {row['mount']}.")


def _linux_block_kind(device, sys_root=Path('/sys')):
    try:
        block = (sys_root / 'dev' / 'block' / device).resolve(strict=True)
    except (OSError, RuntimeError):
        return 'unknown'
    for node in (block, *block.parents):
        if (node / 'subsystem').is_symlink() and (node / 'subsystem').readlink().name == 'usb':
            return 'removable'
        removable = node / 'removable'
        if removable.is_file() and removable.read_text().strip() == '1':
            return 'removable'
        if node == sys_root:
            break
    if 'virtual' in block.parts:
        return 'virtual'
    return 'fixed'


def _linux_disk(device, sys_root=Path('/sys')):
    try:
        block = (sys_root / 'dev' / 'block' / device).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    return block.parent if (block / 'partition').is_file() else block


def _linux_uuid_map(folder=Path('/dev/disk/by-uuid')):
    """Use OS-maintained UUID links without opening any block device."""
    mapping = {}
    try:
        for entry in folder.iterdir():
            try:
                item = entry.stat()
            except OSError:
                continue
            if stat.S_ISBLK(item.st_mode):
                mapping[f'{os.major(item.st_rdev)}:{os.minor(item.st_rdev)}'] = entry.name
    except OSError:
        pass
    return mapping


def _linux_rows(mountinfo, block_kind, usage, block_disk=lambda device: None, uuids=None):
    groups = {}
    issues = []
    mounts = {}
    for number, line in enumerate(mountinfo.split('\n'), 1):
        if not line:
            continue
        fields = line.split()
        try:
            separator = fields.index('-', 6)
            device, mount = fields[2], _unescape_mount(fields[4])
            fs, source, _ = fields[separator + 1:]
            if not re.fullmatch(r'\d+:\d+', device) or not mount.startswith('/'):
                raise ValueError
        except (IndexError, ValueError):
            issues.append(f'Could not parse Linux mount entry {number}.')
            continue
        # A stacked mount must not be measured via a path shared with another entry.
        mounts.setdefault(mount, []).append((device, fs, _unescape_mount(source)))

    root_entries = mounts.get('/', [])
    root_disk = block_disk(root_entries[0][0]) if len(set(root_entries)) == 1 else None
    kinds = {}
    for mount, entries in mounts.items():
        if all(fs in _PSEUDO_FILESYSTEMS for _, fs, _ in entries):
            continue
        if len(set(entries)) > 1:
            issues.append(f'Multiple filesystems share mount path {mount}.')
            continue
        device, fs, source = entries[0]
        if fs in _PSEUDO_FILESYSTEMS:
            continue
        if (fs == 'squashfs' and mount.startswith('/snap/')) or (fs == 'overlay' and mount != '/'):
            continue
        if fs in _NETWORK_FILESYSTEMS:
            kind, identity = 'network', f'{fs}\0{source}'
        elif fs == 'overlay':
            kind, identity = 'virtual', f'{fs}\0{device}'
        else:
            if device not in kinds:
                try:
                    kinds[device] = block_kind(device)
                except OSError:
                    kinds[device] = 'unknown'
            kind = kinds[device]
            if kind == 'removable' and root_disk is not None and block_disk(device) == root_disk:
                # Treat the running system disk and its partitions as fixed.
                kind = 'fixed'
            # Btrfs assigns anonymous device numbers to different subvolumes.
            backing = source if fs == 'btrfs' and source.startswith('/dev/') else device
            identity = f'{fs}\0{backing}'
            if uuids is not None and device in uuids:
                identity = 'uuid:' + uuids[device]
            elif uuids is not None and kind in ('fixed','removable'):
                issues.append(f'No persistent volume ID at {mount}. Recheck after restarting.')
        groups.setdefault((identity, kind), []).append(mount)

    rows = []
    for (identity, kind), paths in groups.items():
        row = _record('linux', identity, paths, kind)
        _measure(row, issues, usage)
        rows.append(row)
    return rows, issues


def _linux_unmounted_issues(mountinfo, sys_block=Path('/sys/block')):
    mounted = {fields[2] for line in mountinfo.split('\n') if len(fields := line.split()) >= 3}
    issues = []
    try:
        disks = sorted(sys_block.iterdir())
    except OSError:
        return ['Linux block devices could not be listed.']
    for entry in disks:
        try:
            disk = entry.resolve(strict=True)
            if 'virtual' in disk.parts or (disk / 'size').read_text().strip() == '0':
                continue
            partitions = [node for node in disk.iterdir() if (node / 'partition').is_file()]
            devices = [disk, *partitions]
            if any((node / 'dev').read_text().strip() in mounted for node in devices):
                continue
            if any(list((node / 'holders').iterdir()) for node in devices):
                continue
        except (OSError, RuntimeError):
            issues.append(f'Linux could not determine mount coverage for disk {entry.name}.')
            continue
        issues.append(f'No mounted filesystem detected for Linux disk {entry.name}.')
    return issues


def _windows_rows(volumes, drives, usage):
    rows = []
    issues = []
    seen = set()
    for name, paths, drive_type in volumes:
        seen.update(path.casefold() for path in paths)
        kind = _WINDOWS_KINDS.get(drive_type, 'unknown')
        row = _record('windows', name.casefold(), paths or [name], kind, available=drive_type != 1)
        _measure(row, issues, usage)
        rows.append(row)
    for path, drive_type in drives:
        if path.casefold() in seen:
            continue
        kind = _WINDOWS_KINDS.get(drive_type, 'unknown')
        row = _record('windows-drive', path.casefold(), [path], kind, available=drive_type != 1)
        _measure(row, issues, usage)
        rows.append(row)
    return rows, issues


def _windows_metadata():
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.FindFirstVolumeW.argtypes = (wintypes.LPWSTR, wintypes.DWORD)
    kernel.FindFirstVolumeW.restype = wintypes.HANDLE
    kernel.FindNextVolumeW.argtypes = (wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD)
    kernel.FindNextVolumeW.restype = wintypes.BOOL
    kernel.FindVolumeClose.argtypes = (wintypes.HANDLE,)
    kernel.FindVolumeClose.restype = wintypes.BOOL
    kernel.GetDriveTypeW.argtypes = (wintypes.LPCWSTR,)
    kernel.GetDriveTypeW.restype = wintypes.UINT
    kernel.GetLogicalDrives.restype = wintypes.DWORD
    kernel.GetVolumeInformationW.argtypes = (
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
        wintypes.LPWSTR, wintypes.DWORD,
    )
    kernel.GetVolumeInformationW.restype = wintypes.BOOL
    kernel.GetVolumePathNamesForVolumeNameW.argtypes = (
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
    )
    kernel.GetVolumePathNamesForVolumeNameW.restype = wintypes.BOOL

    def google_drive(path):
        label = ctypes.create_unicode_buffer(256)
        return (
            kernel.GetVolumeInformationW(path, label, len(label), None, None, None, None, 0)
            and label.value.casefold() in {'google drive', 'google drive file stream'}
        )

    volumes, drives, issues = [], [], []
    name_buffer = ctypes.create_unicode_buffer(1024)
    handle = kernel.FindFirstVolumeW(name_buffer, len(name_buffer))
    if handle == ctypes.c_void_p(-1).value:
        issues.append('Windows volume enumeration could not start.')
    else:
        try:
            while True:
                name = name_buffer.value
                paths_buffer = ctypes.create_unicode_buffer(256)
                needed = wintypes.DWORD()
                while not kernel.GetVolumePathNamesForVolumeNameW(
                    name, paths_buffer, len(paths_buffer), ctypes.byref(needed),
                ):
                    if ctypes.get_last_error() != 234 or needed.value <= len(paths_buffer):
                        issues.append('Windows could not list mount paths for a volume.')
                        paths_buffer = None
                        break
                    paths_buffer = ctypes.create_unicode_buffer(needed.value)
                paths = paths_buffer[:].rstrip('\0').split('\0') if paths_buffer else []
                paths = [path for path in paths if path]
                drive_type = kernel.GetDriveTypeW(name)
                if drive_type == 3 and any(google_drive(path) for path in paths if len(path) == 3):
                    drive_type = 6
                volumes.append((name, paths, drive_type))
                if not kernel.FindNextVolumeW(handle, name_buffer, len(name_buffer)):
                    if ctypes.get_last_error() != 18:
                        issues.append('Windows volume enumeration ended early.')
                    break
        finally:
            kernel.FindVolumeClose(handle)

    mask = kernel.GetLogicalDrives()
    if not mask:
        issues.append('Windows drive letters could not be listed.')
    volume_paths = {path.casefold() for _, paths, _ in volumes for path in paths}
    for index in range(26):
        if mask & (1 << index):
            letter = f'{chr(ord("A") + index)}:\\'
            drive_type = kernel.GetDriveTypeW(letter)
            if drive_type == 3 and letter.casefold() not in volume_paths:
                drive_type = 6 if google_drive(letter) else 0
                if drive_type == 0:
                    issues.append(f'Windows could not identify the volume at {letter}.')
            drives.append((letter, drive_type))
    return volumes, drives, issues


def discover():
    """Return volume records and issues for discovery on the current host."""
    if sys.platform == 'win32':
        volumes, drives, issues = _windows_metadata()
        rows, row_issues = _windows_rows(volumes, drives, shutil.disk_usage)
        issues.extend(row_issues)
    elif sys.platform.startswith('linux'):
        try:
            mountinfo = Path('/proc/self/mountinfo').read_text(encoding='utf-8', errors='surrogateescape')
        except OSError:
            return [], ['Linux mount information could not be read.']
        rows, issues = _linux_rows(mountinfo, _linux_block_kind, shutil.disk_usage, _linux_disk, _linux_uuid_map())
        issues.extend(_linux_unmounted_issues(mountinfo))
    else:
        return [], ['Volume discovery is unavailable on this operating system.']
    rows.sort(key=lambda row: (row['mount'].casefold(), row['mount'], row['id']))
    return rows, issues
