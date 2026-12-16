"""Read-only review of one chosen local tree. No commands from scanned projects."""
from collections import defaultdict
from configparser import Error, RawConfigParser
import hashlib
import os
from pathlib import Path
import stat
import time

import assessment
import repo_inspect

DAY = 86400
LOCKS = {'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml', 'npm-shrinkwrap.json', 'bun.lock'}
MARKERS = {'package.json', 'pyproject.toml', 'cargo.toml', 'go.mod', 'pom.xml'}
SENSITIVE = {'.claude', '.codex', '.gemini', '.t3', '.session-shelf', '.claude-enterprise',
             'sessions', 'archived_sessions', 'quarantine', '.venv', '.ssh'}


def origin(root):
    # Do not follow gitdir pointers, process config includes, invoke Git or return URLs.
    config = root/'.git'/'config'
    try:
        if not repo_inspect._safe_chain(config):
            return None
        meta = config.lstat()
        if not stat.S_ISREG(meta.st_mode) or meta.st_size > 256*1024 or meta.st_nlink != 1:
            return None
        parser = RawConfigParser(strict=False)
        with config.open('rb') as stream:
            data = stream.read(256*1024+1)
            if len(data) != meta.st_size or assessment._signature(os.fstat(stream.fileno())) != assessment._signature(meta):
                return None
        parser.read_string(data.decode('utf8'))
        url = repo_inspect._sanitize_origin(parser.get('remote "origin"', 'url'))
        if url:
            return hashlib.sha256(url.encode()).digest()
    except (OSError, ValueError, LookupError, Error):
        pass
    return None


class Review:
    def __init__(self, root, compare):
        self.root = root
        self.now = time.time()
        self.compare = compare
        self.projects = set()
        self.git = set()
        self.dependencies = set()
        self.locks = set()
        self.sizes = defaultdict(int)
        self.latest = defaultdict(float)
        self.loose = {}
        self.pool = defaultdict(list)
        self.seen = set()
        self.inside_project = False

    def folder(self, path):
        if path == self.root:
            self.inside_project = any(
                parent.name.casefold() == 'node_modules' or
                any(os.path.lexists(parent/name) for name in MARKERS | {'.git'})
                for parent in path.parents)
        if os.path.lexists(path/'.git'):
            self.git.add(path)
            self.projects.add(path)
        if path.name.casefold() == 'node_modules':
            self.dependencies.add(path)

    def file(self, path, info, allocated, protection):
        folder = path.parent
        name = path.name.casefold()
        if name in MARKERS:
            self.projects.add(folder)
        if name in LOCKS:
            self.locks.add(folder)
        self.latest[folder] = max(info.st_mtime, self.latest[folder])
        self.sizes[folder] += allocated or 0
        if not allocated or protection or info.st_nlink != 1:
            return
        if self.now-info.st_mtime >= 60*DAY and assessment._review(path, info, self.now):
            self.loose[path] = allocated
        if self.compare and info.st_size >= 4096 and not self.inside_project:
            self.pool[info.st_size].append((path, assessment._signature(info), allocated))

    def standalone(self, path):
        return not self.inside_project and not any(p in self.projects or p in self.dependencies or
                       p.name.casefold() in SENSITIVE for p in path.parents)

    def compare_files(self, result, add):
        mounts = assessment._mounts()
        used = count = 0
        for size in sorted(self.pool, reverse=True):
            group = self.pool[size]
            if len(group) < 2:
                continue
            group = [item for item in group if self.standalone(item[0])]
            if len(group) < 2:
                continue
            matches = defaultdict(list)
            for path, sig, amount in group:
                if count >= 512 or used+size > 256*1024**2:
                    result['limited'] = True
                    break
                used += size
                count += 1
                try:
                    digest = assessment._fingerprint(path, sig, mounts)
                except OSError:
                    result['changed'] += 1
                    continue
                matches[digest].append((amount, path))
            for items in matches.values():
                if len(items) < 2:
                    continue
                items.sort(reverse=True)
                total = sum(a for a, _ in items[1:])
                result['potential'] += total
                add('copies', total, [p for _, p in items])
                self.seen.update(p for _, p in items)
        result['compared'] = count

    def finish(self, report):
        result = dict(root=str(self.root), files=report['files'], allocated=report['allocated'],
                      skipped=report['skipped'], errors=report['errors'], unknown=report['unknown'],
                      capped=report['limit_reached'], compared=0, changed=0, limited=False,
                      potential=0, compare=self.compare, items=[])
        def add(kind, size, paths):
            result['items'].append(dict(kind=kind, size=size, paths=list(map(str, paths))))
        totals = defaultdict(int)
        dates = defaultdict(float)
        for folder, amount in self.sizes.items():
            for parent in (folder, *folder.parents):
                totals[parent] += amount
                dates[parent] = max(dates[parent], self.latest[folder])
                if parent == self.root:
                    break
        if self.compare:
            self.compare_files(result, add)
        related = defaultdict(list)
        for folder in sorted(self.git):
            if not self.standalone(folder):
                continue
            key = origin(folder)
            if key:
                related[key].append(folder)
        for paths in related.values():
            if len(paths) > 1:
                add('related', sum(totals[p] for p in paths), paths)
        for folder in self.projects:
            if (self.standalone(folder) and totals[folder] and dates[folder] > 0
                    and self.now-dates[folder] >= 60*DAY):
                add('quiet', totals[folder], [folder])
        for folder in self.dependencies:
            if (folder.parent in self.locks and folder.parent in self.projects
                    and totals[folder] and not any(p in self.dependencies for p in folder.parents)):
                add('packages', totals[folder], [folder])
        for path, amount in self.loose.items():
            if path not in self.seen and self.standalone(path):
                add('loose', amount, [path])
        result['items'].sort(key=lambda row:(-row['size'],row['paths']))
        result['omitted'] = max(0,len(result['items'])-200)
        result['items'] = result['items'][:200]
        return result


def scan(root, compare=False, max_files=200000):
    review = Review(Path(root), compare)
    report = assessment.scan([review.root], max_files=max_files, observer=review)
    return review.finish(report)


def sample():
    """Run the same scanner on disposable files. Return only fictional paths."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix='shelf-example-') as tmp:
        root = Path(tmp).resolve()
        old = time.time()-90*DAY
        for name, data in {
            'Downloads/Notes.txt': b'example\n'*32768,
            'Desktop/Notes copy.txt': b'example\n'*32768,
            'Downloads/transfer.part': b'x'*32768,
            'Garden/package.json': b'{}',
            'Garden/package-lock.json': b'{}',
            'Garden/node_modules/demo/lib.js': b' '*131072,
            'Garden/.git/config': b'[remote "origin"]\nurl=https://example.org/garden.git\n',
            'Garden test/.git/config': b'[remote "origin"]\nurl=https://example.org/garden.git\n',
            'Garden test/README.md': b'Fictional project\n'*512,
        }.items():
            path = root/name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
            os.utime(path,(old,old))
        result = scan(root, True)
        for item in result['items']:
            item['paths'] = [str(Path(p).relative_to(root)) for p in item['paths']]
        result.update(sample=True,root='Sample files only · No personal folders scanned')
        return result
