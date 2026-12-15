"""Verify synthetic Restic recovery in both directions over a trusted SSH peer."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import subprocess
import tempfile
import zipfile

from protection import Protection

_MAX_REPOSITORY = 8 * 1024 * 1024
_PEER_BOOTSTRAP = """
import base64, json, sys, types
request = json.load(sys.stdin)
for name in ('protection', 'lab_restore'):
    module = types.ModuleType(name)
    sys.modules[name] = module
    payload = base64.b64decode(request.pop(name), validate=True)
    exec(compile(payload, '<synthetic lab module>', 'exec'), module.__dict__)
sys.modules['lab_restore']._peer(request)
"""


def _fixture(root):
    root.mkdir()
    (root / 'nested folder').mkdir()
    (root / 'empty folder').mkdir()
    fixture = {
        'notes.txt': b'Synthetic recovery fixture\n' + os.urandom(48).hex().encode(),
        'nested folder/random.bin': os.urandom(96 * 1024),
        'nested folder/empty.txt': b'',
    }
    manifest = {'files': {}, 'directories': ['empty folder', 'nested folder']}
    for relative, data in fixture.items():
        (root / relative).write_bytes(data)
        manifest['files'][relative] = [len(data), hashlib.sha256(data).hexdigest()]
    return manifest


def _restored_tree(root):
    result = {'files': {}, 'directories': []}
    for path in root.rglob('*'):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            raise ValueError('Unexpected link in the restored fixture.')
        if path.is_dir():
            result['directories'].append(relative)
        elif path.is_file():
            with path.open('rb') as stream:
                result['files'][relative] = [path.stat().st_size,
                                            hashlib.file_digest(stream, 'sha256').hexdigest()]
        else:
            raise ValueError('Unexpected object in the restored fixture.')
    result['directories'].sort()
    return result


def _verify(exe, repository, password, snapshot, target, expected):
    restored = Protection(exe, repository, password).restore(snapshot, target)
    if _restored_tree(Path(restored['path'])) != expected or not restored['complete']:
        raise ValueError('Recovered fixture differs from its original file hashes or directory set.')
    return {'files': len(expected['files']),
            'bytes': sum(entry[0] for entry in expected['files'].values()),
            'directories': len(expected['directories']), 'verified': True}


def _archive(repository):
    raw = io.BytesIO()
    total = 0
    with zipfile.ZipFile(raw, 'w') as archive:
        for path in repository.rglob('*'):
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise ValueError('Unexpected repository object.')
            total += path.stat().st_size if path.is_file() else 0
            if total > _MAX_REPOSITORY:
                raise ValueError('The synthetic repository exceeds the transfer budget.')
            archive.write(path, path.relative_to(repository).as_posix())
    return base64.b64encode(raw.getvalue()).decode('ascii')


def _unpack(encoded, repository):
    if len(encoded) > _MAX_REPOSITORY * 2:
        raise ValueError('The synthetic archive exceeds the transfer budget.')
    raw = io.BytesIO(base64.b64decode(encoded, validate=True))
    repository.mkdir()
    with zipfile.ZipFile(raw) as archive:
        items = archive.infolist()
        if sum(entry.file_size for entry in items) > _MAX_REPOSITORY or len(items) > 1024:
            raise ValueError('The synthetic archive exceeds the transfer budget.')
        seen = set()
        for entry in items:
            name = entry.filename.rstrip('/')
            parts = PurePosixPath(name).parts
            if (not parts or not all(re.fullmatch(r'[0-9A-Za-z_-]+', part) for part in parts)
                    or name.casefold() in seen or '/'.join(parts) != name):
                raise ValueError('Unexpected repository archive name.')
            seen.add(name.casefold())
            target = repository.joinpath(*parts)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, target.open('xb') as output:
                    shutil.copyfileobj(source, output)


def _peer(request):
    phase = 'peer transfer'
    try:
        with tempfile.TemporaryDirectory(prefix='shelf-lab-') as temporary:
            root = Path(temporary).resolve()
            password = request['password']
            exe = Path(request['exe'])
            _unpack(request['archive'], root / 'incoming')
            phase = 'peer restore'
            local_to_peer = _verify(exe, root / 'incoming', password,
                                    request['snapshot'], root, request['manifest'])
            phase = 'peer snapshot'
            manifest = _fixture(root / 'source')
            repo = root / 'outgoing'
            repo.mkdir()
            backup = Protection(exe, repo, password).save(root / 'source')
            payload = dict(passed=True, local_to_peer=local_to_peer, manifest=manifest,
                           snapshot=backup['snapshot'], archive=_archive(repo))
    except Exception as error:
        payload = dict(passed=False, phase=phase, error=type(error).__name__)
    print(json.dumps(payload))


def _ssh(peer, request):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', peer):
        raise ValueError('Specify a trusted SSH host alias.')
    source = Path(__file__).resolve()
    for path in (source.with_name('protection.py'), source):
        request[path.stem] = base64.b64encode(path.read_bytes()).decode('ascii')
    remote = 'python3 -B -c ' + shlex.quote(_PEER_BOOTSTRAP)
    process = subprocess.run(
        ['ssh', '-o', 'StrictHostKeyChecking=yes', '-o', 'BatchMode=yes',
         '-o', 'ConnectTimeout=10', '-o', 'UpdateHostKeys=no',
         '-o', 'ClearAllForwardings=yes', '-o', 'ForwardAgent=no',
         '-o', 'RequestTTY=no', peer, remote],
        input=json.dumps(request).encode('ascii'), capture_output=True,
        check=False, timeout=150,
    )
    if process.returncode:
        stderr = process.stderr.lower()
        if b'permission denied' in stderr:
            return {'passed': False, 'phase': 'trusted SSH', 'error': 'Authentication rejected'}
        if b'host key verification failed' in stderr:
            return {'passed': False, 'phase': 'trusted SSH', 'error': 'Host key verification failed'}
        return {'passed': False, 'phase': 'trusted SSH', 'error': f'Exit {process.returncode}'}
    return json.loads(process.stdout)


def run(peer, executable, peer_executable):
    phase = 'local snapshot'
    try:
        password = os.urandom(32).hex()
        with tempfile.TemporaryDirectory(prefix='shelf-lab-') as temporary:
            root = Path(temporary).resolve()
            manifest = _fixture(root / 'source')
            repo = root / 'outgoing'
            repo.mkdir()
            backup = Protection(executable, repo, password).save(root / 'source')
            phase = 'trusted SSH'
            response = _ssh(peer, dict(exe=peer_executable, password=password, manifest=manifest,
                                       snapshot=backup['snapshot'], archive=_archive(repo)))
            if not response['passed']:
                return {key: response[key] for key in ('passed', 'phase', 'error')}
            phase = 'local restore'
            incoming = root / 'incoming'
            _unpack(response['archive'], incoming)
            peer_to_local = _verify(executable, incoming, password, response['snapshot'],
                                    root, response['manifest'])
            return {'passed': True, 'local_to_peer': response['local_to_peer'],
                    'peer_to_local': peer_to_local}
    except Exception as error:
        return {'passed': False, 'phase': phase, 'error': type(error).__name__}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--peer', required=True, help='Trusted SSH alias already in known_hosts.')
    parser.add_argument('--restic', required=True, type=Path, help='Absolute local Restic executable.')
    parser.add_argument('--peer-restic', default='/usr/bin/restic', help='Absolute peer Restic executable.')
    args = parser.parse_args()
    result = run(args.peer, args.restic, args.peer_restic)
    print(json.dumps(result))
    if not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
