"""Encrypted local restic snapshots for explicitly selected transcripts."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

TAG = 'session-shelf-v1'


class Vault:
    def __init__(self, executable, root, password):
        self.exe = Path(executable)
        self.root = Path(root)
        if not self.exe.is_absolute() or not self.exe.is_file():
            raise ValueError('Selecione o executável oficial do restic.')
        if (not self.root.is_absolute() or self.root.drive.startswith('\\\\')
                or self.root.resolve() != self.root or not self.root.is_dir()):
            raise ValueError('Use uma pasta local sem redirecionamento.')
        if not password:
            raise ValueError('Senha vazia.')
        self.password = password

    def run(self, *args, payload=None):
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith('RESTIC_')}
        env['RESTIC_PASSWORD'] = self.password
        proc = subprocess.run([self.exe, '--no-cache', '--repo', str(self.root), *args],
                              input=payload, capture_output=True, env=env,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if proc.returncode:
            raise RuntimeError('Falha no restic. Verifique o cofre, o espaço e a senha.')
        return proc.stdout

    def entries(self):
        data = json.loads(self.run('snapshots', '--json', '--tag', TAG))
        return sorted([(x['time'], x['id']) for x in data
                       if TAG in x.get('tags', []) and re.fullmatch('[0-9a-f]{64}', x['id'])],
                      reverse=True)

    def save(self, path):
        path = Path(path)
        if (not path.is_file() or path.resolve() != path or path.suffix.lower() != '.jsonl'
                or path.is_relative_to(self.root)):
            raise ValueError('Escolha um JSONL regular fora do cofre.')
        data = path.read_bytes()
        if not data:
            raise ValueError('Arquivo vazio.')
        if not any(self.root.iterdir()):
            self.run('init')
        name = hashlib.sha256(data).hexdigest() + '.jsonl'
        log = self.run('backup', '--json', '--tag', TAG, '--stdin', '--stdin-filename',
                       name, payload=data)
        summary, = [row for row in map(json.loads, log.splitlines())
                    if row.get('message_type') == 'summary']
        sid = summary['snapshot_id']
        if self.read(sid) != data or path.read_bytes() != data:
            raise ValueError('O original mudou ou a recuperação divergiu.')
        return sid

    def read(self, sid):
        if not re.fullmatch('[0-9a-f]{64}', sid):
            raise ValueError('ID inválido.')
        items = [row for row in map(json.loads,self.run('ls','--json',sid).splitlines())
                 if row.get('type') == 'file']
        item, = items
        match = re.fullmatch('/([0-9a-f]{64})[.]jsonl', item['path'])
        if not match:
            raise ValueError('Formato de arquivo desconhecido.')
        data = self.run('dump',sid,item['path'])
        if hashlib.sha256(data).hexdigest() != match[1]:
            raise ValueError('Conteúdo divergente.')
        return data

    def restore(self, sid, parent):
        parent = Path(parent)
        if (not parent.is_absolute() or not parent.is_dir() or parent.resolve()!=parent
                or parent.is_relative_to(self.root) or parent.drive.startswith('\\\\')):
            raise ValueError('Escolha um destino local fora do cofre.')
        data = self.read(sid)
        folder = Path(tempfile.mkdtemp(prefix='session-shelf-',dir=parent))
        path = folder / 'session.jsonl'
        with path.open('xb') as f:
            f.write(data)
        if path.read_bytes()!=data:
            raise IOError('Falha na releitura.')
        return path
