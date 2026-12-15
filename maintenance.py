"""Explicit, short-lived previews for Session Shelf quarantine."""
import hashlib
import json
import os
import secrets
import shutil
import stat
import threading
import time
import zipfile
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import cleanup

PLAN_SECONDS = 600
_MAX_PLANS = 8
_MAX_FILES = 10_000
_PREVIEW_PATHS = 20
_plans = {}
_plans_lock = threading.Lock()


@dataclass(frozen=True)
class _Plan:
    home: Path
    base: Path
    group: str
    rule: tuple
    deadline: float
    picks: tuple


def _scope(home, base, group):
    if (group not in cleanup.RULES or group.endswith('_once')
            or cleanup.RULES[group][1].endswith('_once')):
        raise ValueError('Choose a group with a recurring cleanup rule.')
    cleanup.check(home)
    cleanup.check(base)
    root = home / cleanup.RULES[group][0]
    if base.is_relative_to(root) or root.is_relative_to(base):
        raise ValueError('The quarantine and source folders must be separate.')
    return cleanup.RULES[group]


def _protected(base):
    return set(cleanup.read_json(base / 'protected.json', []))


def _change_stamp(stream, info):
    if os.name != 'nt':
        return info.st_ctime_ns
    import ctypes
    import msvcrt
    from ctypes import wintypes

    class FileBasicInfo(ctypes.Structure):
        _fields_ = [('creation', ctypes.c_longlong), ('access', ctypes.c_longlong),
                    ('write', ctypes.c_longlong), ('change', ctypes.c_longlong),
                    ('attributes', wintypes.DWORD)]

    basic = FileBasicInfo()
    get_info = ctypes.WinDLL('kernel32', use_last_error=True).GetFileInformationByHandleEx
    get_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    get_info.restype = wintypes.BOOL
    handle = msvcrt.get_osfhandle(stream.fileno())
    if not get_info(handle, 0, ctypes.byref(basic), ctypes.sizeof(basic)):
        raise ctypes.WinError(ctypes.get_last_error())
    if basic.attributes & 0x00441400:
        raise ValueError('The candidate became a redirected or offline file.')
    return basic.change


def _proof(stream, info):
    # NTFS change times can repeat. Compare bytes while the same handle is locked.
    stamp = _change_stamp(stream, info)
    digest = hashlib.file_digest(stream, 'sha256').digest()
    stream.seek(0)
    return stamp, digest


def _candidate(home, pick):
    name, relative, expected = pick
    path = cleanup.source(home, name, relative)
    with cleanup.exclusive(path) as (stream, _):
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or cleanup.linked(info)
                or not info.st_ino or cleanup.fingerprint(info) != expected):
            raise ValueError('Candidate changed.')
        return _proof(stream, info)


def preview(home: Path, base: Path, group: str, *, daily=False) -> dict:
    """Read and fingerprint eligible files without writing to the source."""
    rule = _scope(home, base, group)
    if daily:
        rows, scanned = cleanup.scan(home, _protected(base), time.time(), only=group)
        if group not in rows or rows[group]['errors'] or rows[group]['skip']:
            raise ValueError('Incomplete scan')
        if len(scanned) > 100 or sum(p[2][2] for p in scanned) > 64 * 1024**2:
            raise ValueError('Review large groups manually')
    else:
        _, scanned = cleanup.scan(home, _protected(base), time.time())
    picks = []
    for pick in scanned:
        if pick[0] != group:
            continue
        try:
            stamp = _candidate(home, pick)
        except (OSError, ValueError):
            if daily:raise
            continue
        if len(picks) >= _MAX_FILES:
            raise ValueError('The group exceeds the preview limit.')
        picks.append((pick, stamp))
    ordered = tuple(sorted(picks, key=lambda entry: entry[0][1]))
    with _plans_lock:
        now = time.monotonic()
        for token in tuple(_plans):
            if _plans[token].deadline <= now:
                del _plans[token]
        if len(_plans) >= _MAX_PLANS:
            del _plans[next(iter(_plans))]
        token = secrets.token_urlsafe(32)
        _plans[token] = _Plan(home, base, group, rule, now + PLAN_SECONDS, ordered)
    return dict(token=token, files=len(ordered), bytes=sum(p[0][2][2] for p in ordered),
                paths=[p[0][1] for p in ordered[:_PREVIEW_PATHS]], group=group)


def _consume(home, base, group, rule, token):
    if not isinstance(token, str) or not token or len(token) > 128:
        raise ValueError('Create a new preview before applying quarantine.')
    with _plans_lock:
        plan = _plans.get(token)
        if (plan is None or plan.deadline <= time.monotonic()
                or (plan.home, plan.base, plan.group, plan.rule) != (home, base, group, rule)):
            raise ValueError('The preview is invalid or expired. Create a new preview.')
        del _plans[token]
    return plan


def _validate_candidate(plan, expected_stamp, stream, info):
    if (time.monotonic() >= plan.deadline or plan.group in _protected(plan.base)
            or _proof(stream, info) != expected_stamp or time.monotonic() >= plan.deadline):
        raise ValueError('Candidate no longer matches this preview.')


def _held(box, rows):
    errors = 0
    for archive in box.glob('*.zip'):
        try:
            cleanup.check(archive)
            with zipfile.ZipFile(archive) as entries:
                if entries.getinfo('meta').file_size > 16384:
                    raise ValueError('Oversized quarantine metadata.')
                name = json.loads(entries.read('meta'))['name']
            if name not in cleanup.RULES:
                raise ValueError('Unknown quarantine rule.')
            row = rows.setdefault(name, dict(total=0, ready=0, errors=0, skip=0))
            row['held'] = row.get('held', 0) + archive.stat().st_size
        except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile):
            errors += 1
    return errors


def apply(home: Path, base: Path, group: str, token: str, *, daily=False) -> dict:
    """Quarantine only candidates covered by a matching, unexpired preview."""
    rule = _scope(home, base, group)
    plan = _consume(home, base, group, rule, token)
    with cleanup.lock(base):
        now = time.time()
        protected = _protected(base)
        history_path = base / 'history.json'
        history = cleanup.read_json(history_path, [])
        if not isinstance(history, list):
            raise ValueError('Cleanup history is invalid.')
        if daily:
            rows, candidates = cleanup.scan(home, protected, now, only=group)
            if (group not in rows or rows[group]['errors'] or rows[group]['skip']
                    or (base/'retention.json').exists()):
                raise ValueError('Review required')
        else:
            rows, candidates = cleanup.scan(home, protected, now)
        eligible = {pick for pick in candidates if pick[0] == group}
        box = base / 'quarantine'
        cleanup.check(box)
        before = shutil.disk_usage(base).free
        stats = dict(count=0, removed=0, packed=0, skipped=0, changed=0, errors=0)
        for pick, stamp in plan.picks:
            try:
                if (time.monotonic() >= plan.deadline or _scope(home, base, group) != rule
                        or group in protected or pick not in eligible):
                    raise ValueError('Candidate no longer matches this preview.')
                box.mkdir(exist_ok=True)
                raw, stored = cleanup.hold(
                    home, box, pick, now,
                    validate=partial(_validate_candidate, plan, stamp),
                )
            except ValueError:
                stats['skipped'] += 1
                stats['changed'] += 1
                continue
            except (OSError, zipfile.BadZipFile):
                stats['skipped'] += 1
                stats['errors'] += 1
                continue
            stats['count'] += 1
            stats['removed'] += raw
            stats['packed'] += stored
            rows[group]['total'] -= raw
            rows[group]['ready'] -= raw
        stats['errors'] += _held(box, rows) + sum(row['errors'] for row in rows.values())
        free = shutil.disk_usage(base).free
        report = dict(time=now, action='clean', group=group, stats=stats, rows=rows,
                      protected=sorted(_protected(base)), free=free, initial=before,
                      delta=free - before)
        cleanup.write_json(history_path, history[-179:] + [report])
        return report
