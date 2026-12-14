"""Local project policy. No network, repository edits or automatic migration."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import tempfile

CATEGORIES = ('Corporativo', 'Pessoal', 'Infraestrutura', 'Laboratorio', 'Arquivo')


def plain(path):
    s = path.lstat()
    return stat.S_ISDIR(s.st_mode) and not getattr(s, 'st_file_attributes', 0) & 1024


def valid(name):
    return bool(re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', name) and len(name) <= 48
                and not re.fullmatch('con|prn|aux|nul|com[0-9]|lpt[0-9]', name))


def key(name):
    return re.sub(r'[-_. ]+', '', name.casefold())


def inspect(root, registry):
    if not root.is_absolute() or not plain(root):
        raise ValueError('Use a raiz local absoluta, sem link')
    rows = list(registry)
    issues = []
    known = {Path(r['path']) for r in rows}
    aliases = set()
    for row in rows:
        if row.get('compatibility') != 'junction':
            continue
        old, new = Path(row['previousPath']), Path(row['path'])
        try:
            ok = (old.parent == root and new.parent.parent == root
                  and old.name == new.name and old.is_junction()
                  and plain(new) and old.resolve(strict=True) == new)
        except (OSError, RuntimeError):
            ok = False
        if ok:
            aliases.add(old)
        else:
            issues.append(f'Verificar redirecionamento: {old}')
    for path in known:
        if not path.exists():
            issues.append(f'Ausente: {path}')
    for p in root.iterdir():
        if p.name not in CATEGORIES and p not in known and p not in aliases and (p.is_dir() or p.is_symlink()):
            issues.append(f'Fora das categorias: {p}')
    for category in CATEGORIES:
        folder = root / category
        if not plain(folder):
            raise ValueError(f'Categoria com link ou inválida: {folder}')
        for p in folder.iterdir():
            if p.suffix.lower() == '.lnk' and p.is_file():
                continue
            if not valid(p.name) or not plain(p):
                issues.append(f'Revisar: {p}')
                continue
            if p in known:
                continue
            if category == 'Arquivo':
                issues.append(f'Revisar: {p}')
                continue
            rows.append(dict(category=category, path=str(p), name=p.name, kind='novo'))
            if not (p / 'README.md').is_file():
                issues.append(f'Sem README: {p}')
    seen = {}
    for row in rows:
        if row['kind'] in ('principal', 'novo'):
            k = key(row['name'])
            if k in seen:
                issues.append(f"Mesmo nome: {seen[k]} e {row['path']}")
            seen[k] = row['path']
    return dict(projects=rows, issues=sorted(issues))


def create(root, registry, category, name):
    if category not in CATEGORIES[:-1] or not valid(name):
        raise ValueError('Categoria ou nome inválido')
    with (root / '.project-create.lock').open('x') as lock:
        try:
            result = inspect(root, registry)
            names = [r['name'] for r in result['projects']]
            names.extend(p.name for p in root.iterdir())
            for cat in CATEGORIES:
                names.extend(p.stem if p.suffix.lower() == '.lnk' else p.name
                             for p in (root / cat).iterdir())
            if key(name) in map(key, names):
                raise FileExistsError(f'Nome já usado: {name}')
            dest = root / category / name
            dest.mkdir()
            with (dest / 'README.md').open('x', encoding='utf8') as f:
                f.write(f'# {name}\n\n## Objetivo\n\n## Como executar\n\n## Próximo passo\n')
            return dest
        finally:
            lock.close()
            (root / '.project-create.lock').unlink()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('config', type=Path)
    parser.add_argument('action', choices=['audit', 'new'])
    parser.add_argument('category', nargs='?')
    parser.add_argument('name', nargs='?')
    a = parser.parse_args()
    cfg = json.loads(a.config.read_bytes())
    root, registry = Path(cfg['root']), cfg['legacy']
    if a.action == 'new':
        if not a.name or not plain(root):
            parser.error('Verifique a raiz, categoria e nome')
        print(create(root, registry, a.category, a.name))
    report = inspect(root, registry)
    with tempfile.NamedTemporaryFile(dir=a.config.parent, delete=False, mode='w',
                                     encoding='utf8') as out:
        json.dump(report, out, indent=2, ensure_ascii=False)
    os.replace(out.name, a.config.with_name('catalog.json'))
    for issue in report['issues']:
        print(issue)


if __name__ == '__main__':
    main()
