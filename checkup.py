"""Read-only startup check. No report files, transcript reads or cleanup plans."""
import os
import shutil
import stat
import time
import cleanup


def inspect(home, base, *, seconds=2.0, max_entries=50000, per_group=20000):
    deadline = time.monotonic() + seconds
    now = time.time()
    rows = {}
    errors = skipped = visited = 0
    limited = False
    protected = cleanup.read_json(base / 'protected.json', [])
    if type(protected) is not list or any(type(k) is not str for k in protected):
        raise ValueError('Invalid cleanup preferences')
    # Count archives without opening them. Grouping is an explicit second step.
    held = archives = 0
    box = base / 'quarantine'
    try:
        cleanup.check(box)
        with os.scandir(box) as entries:
            for item in entries:
                if visited >= max_entries or time.monotonic() >= deadline:
                    limited = True
                    break
                visited += 1
                if not item.name.lower().endswith('.zip'):
                    continue
                meta = item.stat(follow_symlinks=False)
                if cleanup.linked(meta) or not stat.S_ISREG(meta.st_mode):
                    skipped += 1
                    continue
                held += meta.st_size
                archives += 1
    except FileNotFoundError:
        pass
    except (ValueError, OSError):
        errors += 1
    found = 0
    for name, (relative, kind, days) in cleanup.RULES.items():
        if kind.endswith('_once') or name in protected:
            continue
        if visited >= max_entries or time.monotonic() >= deadline:
            limited = True
            break
        root = home / relative
        try:
            cleanup.check(root)
            if not stat.S_ISDIR(root.lstat().st_mode):
                raise ValueError()
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            errors += 1
            continue
        found += 1
        info = rows.setdefault(name, dict(total=0, ready=0, errors=0, skip=0))
        count = 0
        pending = [root]
        while pending:
            if time.monotonic() >= deadline:
                limited = True
                break
            folder = pending.pop()
            try:
                cleanup.check(folder)
                if os.path.lexists(folder / '.git'):
                    info['skip'] += 1
                    continue
                with os.scandir(folder) as entries:
                    for item in entries:
                        if count >= per_group or visited >= max_entries or time.monotonic() >= deadline:
                            limited = True
                            pending.clear()
                            break
                        visited += 1
                        count += 1
                        try:
                            meta = item.stat(follow_symlinks=False)
                            if cleanup.linked(meta):
                                info['skip'] += 1
                                continue
                            path = folder / item.name
                            if stat.S_ISDIR(meta.st_mode):
                                pending.append(path)
                            elif stat.S_ISREG(meta.st_mode):
                                info['total'] += meta.st_size
                                if (not 0 < meta.st_size <= 128 * 1024**2
                                        or meta.st_mtime > now - days * cleanup.DAY
                                        or not cleanup.eligible(path.relative_to(root), kind)):
                                    continue
                                cleanup.source(home, name, path.relative_to(root).as_posix())
                                # Windows DirEntry can report zero links. Recheck the file itself.
                                actual = path.lstat()
                                if (actual.st_nlink != 1 or cleanup.linked(actual)
                                        or not stat.S_ISREG(actual.st_mode)
                                        or actual.st_size != meta.st_size
                                        or actual.st_mtime_ns != meta.st_mtime_ns):
                                    info['skip'] += 1
                                    continue
                                info['ready'] += actual.st_size
                                info['files'] = info.get('files', 0) + 1
                        except (OSError, ValueError):
                            info['errors'] += 1
            except (OSError, ValueError):
                info['errors'] += 1
        errors += info['errors']
        skipped += info['skip']
    if cleanup.read_json(base / 'protected.json', []) != protected:
        raise ValueError('Protection changed during check')
    return dict(action='checkup', time=now, rows=rows, protected=protected,
                free=shutil.disk_usage(home).free, folders=found, limited=limited, stored=held, archives=archives,
                stats=dict(errors=errors, skipped=skipped))
