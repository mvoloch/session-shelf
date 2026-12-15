"""Encrypted folder snapshots with a checked, isolated Restic recovery."""
from contextlib import nullcontext
from datetime import datetime
import hashlib
import json
import ntpath
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import socket
import stat
import subprocess
import tempfile


TAG = 'session-shelf-folder-v1'
PENDING = 'session-shelf-folder-pending-v1'
SNAPSHOT = re.compile(r'[0-9a-f]{64}')
VM_SUFFIXES = {'.avhd', '.avhdx', '.ova', '.ovf', '.qcow', '.qcow2', '.vbox',
               '.vdi', '.vhd', '.vhdx', '.vmdk', '.vmem', '.vmrs', '.vmsn',
               '.vmx', '.vmwarevm', '.pvm', '.utm', '.vbox-extpack'}
CREDENTIAL_SUFFIXES = {'.kdbx', '.key', '.p12', '.pem', '.pfx', '.ppk'}
CREDENTIAL_NAMES = {
    '.aws', '.azure', '.docker', '.git-credentials', '.gnupg', '.kube',
    '.netrc', '.npmrc', '.pypirc', '.ssh', 'auth.json', 'credentials',
    'cookies', 'credentials.json', 'credential.json', 'gcloud', 'id_dsa', 'id_ecdsa',
    'id_ed25519', 'id_rsa', 'keyring', 'keyrings', 'login data', 'logins.json',
    'secrets', 'secrets.json', 'secrets.toml', 'secrets.yaml', 'secrets.yml',
    'token.json', 'tokens.json', 'wallet.dat',
}
SQLITE_SUFFIXES = {'.db', '.db3', '.sqlite', '.sqlite3', '.s3db'}
# Offline and recall flags may occur on files and directories.
PLACEHOLDER_ATTRIBUTES = 0x1000 | 0x40000 | 0x400000
REPARSE_ATTRIBUTE = 0x400


def _local_folder(path, role):
    path = Path(path)
    if (not path.is_absolute() or str(path).startswith(('\\\\', '//'))
            or path.resolve() != path or not path.is_dir()):
        raise ValueError(f'Choose an existing local {role} folder without redirection.')
    if os.name == 'nt':
        from ctypes import windll
        if windll.kernel32.GetDriveTypeW(path.anchor) in (0, 1, 4):
            raise ValueError(f'Choose an available local {role} drive.')
    for part in (path, *path.parents):
        attributes = getattr(part.lstat(), 'st_file_attributes', 0)
        if attributes & (PLACEHOLDER_ATTRIBUTES | REPARSE_ATTRIBUTE):
            raise ValueError(f'The {role} folder crosses a link, mount or cloud placeholder.')
    return path


def _overlap(first, second):
    return first.is_relative_to(second) or second.is_relative_to(first)


def _valid_component(component):
    reserved = (ntpath.isreserved(component) if hasattr(ntpath, 'isreserved')
                else PureWindowsPath(component).is_reserved())
    return (component not in ('', '.', '..') and component == component.rstrip(' .')
            and not reserved
            and not any(char in '<>:"/\\|?*' or ord(char) < 32 for char in component))


def _virtual_machine(path):
    return path.suffix.casefold() in VM_SUFFIXES or path.name.casefold() in {
        'virtual machines', 'virtualbox vms', 'hyper-v', '.vagrant', '.vmware',
    }


def _cloud_folder(path):
    name = path.name.casefold()
    if name in {'onedrive', 'dropbox', 'icloud drive', 'iclouddrive', 'google drive'}:
        return True
    if name.startswith('onedrive - '):
        return True
    for key in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'):
        configured = Path(os.environ.get(key, ''))
        if configured.is_absolute() and path == configured:
            return True
    return False


def _possible_sqlite(path):
    return (path.suffix.casefold() in SQLITE_SUFFIXES
            or path.name.casefold().endswith(('-wal', '-shm', '-journal')))


def _credential(path):
    name = path.name.casefold()
    return (name == '.env' or name.startswith(('.env.', '.envrc', 'credentials.', 'secrets.'))
            or name in CREDENTIAL_NAMES or path.suffix.casefold() in CREDENTIAL_SUFFIXES)


def _exclusion(path, info, device):
    attributes = getattr(info, 'st_file_attributes', 0)
    if attributes & PLACEHOLDER_ATTRIBUTES:
        return 'Cloud or offline placeholder'
    if stat.S_ISLNK(info.st_mode) or attributes & REPARSE_ATTRIBUTE or info.st_dev != device:
        return 'Link, mount or reparse point'
    if _virtual_machine(path):
        return 'Virtual machine data'
    if stat.S_ISDIR(info.st_mode) and _cloud_folder(path):
        return 'Known cloud storage folder'
    if _credential(path):
        return 'Potential credential or secret'
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        return 'Unsupported filesystem object'
    if not _valid_component(path.name):
        return 'Name cannot be safely restored on Windows'
    return None


def _signature(info):
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _file_record(path, info, destination=None, *, guard_sqlite):
    if guard_sqlite and _possible_sqlite(path):
        raise ValueError(f'Backup blocked by a possible SQLite database or sidecar: {path.name}')
    digest = hashlib.sha256()
    size = 0
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    with os.fdopen(os.open(path, flags), 'rb') as source:
        # Handle and path stats can report different creation/change times on Windows.
        if _signature(os.fstat(source.fileno()))[:-1] != _signature(info)[:-1]:
            raise RuntimeError(f'A file changed during backup or verification: {path.name}')
        first = source.read(1024 * 1024)
        if guard_sqlite and first.startswith(b'SQLite format 3\x00'):
            raise ValueError(f'Backup blocked by a SQLite database: {path.name}')
        with destination.open('xb') if destination is not None else nullcontext() as target:
            block = first
            while block:
                digest.update(block)
                size += len(block)
                if target is not None:
                    target.write(block)
                block = source.read(1024 * 1024)
        if size != info.st_size or _signature(path.lstat()) != _signature(info):
            raise RuntimeError(f'A file changed during backup or verification: {path.name}')
    if destination is not None:
        os.utime(destination, ns=(info.st_atime_ns, info.st_mtime_ns))
    return {'bytes': size, 'sha256': digest.hexdigest(), 'mtime_ns': info.st_mtime_ns}


def _inventory(root, destination=None, *, source):
    _local_folder(root, 'inventory root')
    files, directories, skipped = {}, {}, []
    device = root.lstat().st_dev

    def walk(directory):
        initial = directory.lstat()
        if _exclusion(directory, initial, device):
            raise RuntimeError(f'A directory changed during scanning: {directory.name}')
        if source and _possible_sqlite(directory):
            raise ValueError(f'Backup blocked by a possible SQLite database or sidecar: {directory.name}')
        names = set()
        for path in sorted(directory.iterdir(), key=lambda item: item.name):
            relative = path.relative_to(root)
            key = relative.as_posix()
            info = path.lstat()
            reason = _exclusion(path, info, device)
            if reason:
                if not source:
                    raise ValueError(f'Unexpected restored object: {key}')
                skipped.append({'path': key, 'reason': reason})
                continue
            folded = path.name.casefold()
            if folded in names:
                raise ValueError(f'Names differ only by case in {directory.name}.')
            names.add(folded)
            target = destination / relative if destination is not None else None
            if stat.S_ISDIR(info.st_mode):
                if target is not None:
                    target.mkdir()
                walk(path)
            else:
                files[key] = _file_record(path, info, target, guard_sqlite=source)
        if _signature(directory.lstat()) != _signature(initial):
            raise RuntimeError(f'A directory changed during scanning: {directory.name}')
        directories[directory.relative_to(root).as_posix()] = initial.st_mtime_ns
        if destination is not None:
            os.utime(destination / directory.relative_to(root),
                     ns=(initial.st_atime_ns, initial.st_mtime_ns))

    walk(root)
    return {'files': files, 'directories': directories, 'skipped': skipped}


class Protection:
    def __init__(self, exe: Path, repo: Path, password: str):
        self.exe = Path(exe)
        if not self.exe.is_absolute() or not self.exe.is_file():
            raise ValueError('Select a Restic executable by absolute path.')
        self.repo = _local_folder(repo, 'repository')
        if not isinstance(password, str) or not password:
            raise ValueError('Enter a Restic repository password.')
        self._password = password

    def _run(self, *args, cwd=None):
        _local_folder(self.repo, 'repository')
        env = {key: value for key, value in os.environ.items()
               if not key.upper().startswith('RESTIC_')}
        env['RESTIC_PASSWORD'] = self._password
        proc = subprocess.run(
            [str(self.exe), '--no-cache', '--retry-lock', '5s', '--repo', str(self.repo), *args],
            stdin=subprocess.DEVNULL, capture_output=True, check=False, env=env, cwd=cwd,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        if proc.returncode:
            detail = {3: 'Some files could not be read.', 10: 'Repository missing.',
                      11: 'Repository locked.', 12: 'Incorrect repository password.'}
            message = detail.get(proc.returncode, 'Check access, free space and repository health.')
            raise RuntimeError(f'Restic {args[0]} failed (exit {proc.returncode}). {message}')
        return proc.stdout

    def _snapshots(self):
        if not any(self.repo.iterdir()):
            return []
        return [
            row for row in json.loads(self._run('snapshots', '--json', '--tag', TAG))
            if TAG in row.get('tags', []) and SNAPSHOT.fullmatch(row['id'])
        ]

    def entries(self):
        entries = [{'snapshot': row['id'], 'time': row['time'], 'verified': True}
                   for row in self._snapshots()]
        return sorted(entries, key=lambda row: datetime.fromisoformat(row['time']), reverse=True)

    def save(self, source: Path):
        source = _local_folder(source, 'source')
        ancestry = (source, *source.parents)
        if any(_virtual_machine(part) or _cloud_folder(part) for part in ancestry):
            raise ValueError('Choose a source outside virtual machine and known cloud storage folders.')
        if any(map(_credential, ancestry)):
            raise ValueError('Choose a source outside folders associated with potential credentials.')
        scratch = _local_folder(Path(tempfile.gettempdir()).resolve(), 'temporary')
        if (_overlap(source, self.repo) or scratch.is_relative_to(source)
                or scratch.is_relative_to(self.repo)):
            raise ValueError('Choose separate source, repository and temporary workspace folders.')
        reason = _exclusion(source, source.lstat(), source.stat().st_dev)
        if reason:
            raise ValueError(f'The source folder is excluded: {reason}.')
        with tempfile.TemporaryDirectory(prefix='shelf-backup-', dir=scratch) as job:
            job = Path(job)
            bundle = job / 'bundle'
            tree = bundle / 'tree'
            tree.mkdir(parents=True)
            inventory = _inventory(source, tree, source=True)
            manifest = {
                'version': 1, 'source': str(source), 'device': socket.gethostname(),
                'created': datetime.now().astimezone().isoformat(), **inventory,
            }
            (bundle / 'manifest.json').write_text(
                json.dumps(manifest, ensure_ascii=True), encoding='utf-8',
            )
            if inventory != _inventory(source, source=True):
                raise RuntimeError('The source changed during capture. Retry when it is idle.')
            if not any(self.repo.iterdir()):
                self._run('init')
            log = self._run('backup', '--force', '--json', '--tag', PENDING, 'bundle', cwd=job)
            summary, = [row for row in map(json.loads, log.splitlines())
                        if row.get('message_type') == 'summary']
            pending = summary['snapshot_id']
            shutil.rmtree(bundle)
            target = job / 'verification'
            target.mkdir()
            recovered = self._recover(pending, target)
            if recovered != manifest:
                raise RuntimeError('The restored manifest differs from the captured manifest.')
            self._run('tag', '--set', TAG, pending)
            final, = [row['id'] for row in self._snapshots() if row.get('original') == pending]
            return self._result(final, manifest)

    def _recover(self, snapshot, target):
        if not SNAPSHOT.fullmatch(snapshot):
            raise ValueError('Enter a full Restic snapshot ID.')
        nodes = {}
        for row in map(json.loads, self._run('ls', '--json', snapshot).splitlines()):
            if row.get('message_type') == 'snapshot' or row.get('struct_type') == 'snapshot':
                continue
            name = row['path']
            kind = row['type']
            if (kind not in ('dir', 'file') or not name.startswith('/bundle')
                    or not all(map(_valid_component, name[1:].split('/')))
                    or name.casefold() in nodes):
                raise ValueError('Snapshot contains an unsafe or ambiguous entry.')
            nodes[name.casefold()] = kind
        fixed = {'/bundle': 'dir', '/bundle/tree': 'dir', '/bundle/manifest.json': 'file'}
        if (any(nodes.get(name) != kind for name, kind in fixed.items())
                or any(name not in fixed and not name.startswith('/bundle/tree/') for name in nodes)):
            raise ValueError('Unknown folder snapshot layout.')
        self._run('restore', '--verify', '--overwrite', 'never', '--target', str(target), snapshot)
        bundle = target / 'bundle'
        manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
        if manifest.get('version') != 1 or not isinstance(manifest.get('skipped'), list):
            raise ValueError('Unknown folder manifest format.')
        actual = _inventory(bundle / 'tree', source=False)
        expected_files = manifest['files']
        # Restic converts timestamps to the target filesystem precision.
        if (actual['directories'].keys() != manifest['directories'].keys()
                or actual['files'].keys() != expected_files.keys()
                or any(entry['sha256'] != expected_files[name]['sha256']
                       or entry['bytes'] != expected_files[name]['bytes']
                       for name, entry in actual['files'].items())):
            raise RuntimeError('The restored tree differs from the folder manifest.')
        return manifest

    def restore(self, snapshot: str, parent: Path):
        if not isinstance(snapshot, str) or not SNAPSHOT.fullmatch(snapshot):
            raise ValueError('Enter a full Restic snapshot ID.')
        parent = _local_folder(parent, 'restore parent')
        if parent.is_relative_to(self.repo):
            raise ValueError('Choose a restore destination outside the repository.')
        if not any(row['id'] == snapshot for row in self._snapshots()):
            raise ValueError('Choose a verified folder snapshot from this repository.')
        target = Path(tempfile.mkdtemp(prefix='shelf-restore-', dir=parent))
        try:
            manifest = self._recover(snapshot, target)
        except BaseException:
            shutil.rmtree(target)
            raise
        return {**self._result(snapshot, manifest), 'path': str(target / 'bundle' / 'tree')}

    def _result(self, snapshot, manifest):
        files = manifest['files']
        return {
            'snapshot': snapshot, 'source': manifest['source'], 'repository': str(self.repo),
            'files': len(files), 'bytes': sum(entry['bytes'] for entry in files.values()),
            'skipped': manifest['skipped'], 'verified': True, 'complete': not manifest['skipped'],
        }
