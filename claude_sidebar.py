"""Reversible local mutation of Claude Desktop Code cards."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
import time
import uuid

import connections
import discovery


LOCAL_CARD = re.compile(r'local_' + connections.UUID.pattern + r'\.json', re.IGNORECASE)
TIMESTAMP_KEY = re.compile(r'(?:At|Time|Timestamp|Date|_(?:at|time|timestamp|date))$')
INACTIVE = {'idle', 'completed', 'done', 'stopped', 'closed', 'ended', 'failed', 'cancelled'}
PROTECTION = re.compile(
    r'pinn|pinCopy|starred|schedul|worktree|dependen|pending|awaiting|streaming|'
    r'^(?:isRunning|isActive|isLive|isExecuting|hasActiveRun|isQueued|parentSessionId)$',
    re.IGNORECASE,
)
MAX_CARD_BYTES = 4_000_000


def _app_closed():
    if os.name != 'nt':
        return False
    from ctypes import wintypes

    class ProcessEntry(ctypes.Structure):
        _fields_ = [
            ('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
            ('heap', ctypes.c_size_t), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
            ('parent', wintypes.DWORD), ('priority', wintypes.LONG), ('flags', wintypes.DWORD),
            ('exe', wintypes.WCHAR * 260),
        ]

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    snapshot = kernel.CreateToolhelp32Snapshot
    snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    snapshot.restype = wintypes.HANDLE
    first, next_process = kernel.Process32FirstW, kernel.Process32NextW
    for operation in (first, next_process):
        operation.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessEntry))
        operation.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if handle in (None, ctypes.c_void_p(-1).value):
        return False
    try:
        entry = ProcessEntry(size=ctypes.sizeof(ProcessEntry))
        if not first(handle, ctypes.byref(entry)):
            return False
        while True:
            if 'claude' in entry.exe.casefold():
                return False
            if not next_process(handle, ctypes.byref(entry)):
                return ctypes.get_last_error() == 18  # ERROR_NO_MORE_FILES
    finally:
        kernel.CloseHandle(handle)


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _signature(info):
    if (not stat.S_ISREG(info.st_mode) or not info.st_ino or info.st_nlink != 1
            or getattr(info, 'st_file_attributes', 0) & 0x441400):
        raise ValueError('Unsafe Claude card or backup')
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _read(path):
    signature = _signature(discovery.safe(path).lstat())
    if signature[2] > MAX_CARD_BYTES:
        raise ValueError('Oversized Claude card or backup')
    with path.open('rb') as stream:
        if _signature(os.fstat(stream.fileno())) != signature:
            raise ValueError('Claude card or backup changed')
        raw = stream.read(MAX_CARD_BYTES + 1)
        if _signature(os.fstat(stream.fileno())) != signature:
            raise ValueError('Claude card or backup changed')
    if len(raw) != signature[2] or _signature(discovery.safe(path).lstat()) != signature:
        raise ValueError('Claude card or backup changed')
    return raw, signature


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate Claude card field')
        result[key] = value
    return result


def _card(raw):
    def invalid_constant(_value):
        raise ValueError('Invalid Claude card JSON constant')

    try:
        data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_pairs, parse_constant=invalid_constant)
    except RecursionError as error:
        raise ValueError('Claude card JSON is nested too deeply') from error
    if not isinstance(data, dict):
        raise ValueError('Invalid Claude card')
    return data


def _timestamp(value):
    if type(value) in (int, float):
        result = value / 1000
    elif isinstance(value, str):
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if value.tzinfo is None:
            raise ValueError('Invalid Claude card timestamp')
        result = value.timestamp()
    else:
        raise ValueError('Invalid Claude card timestamp')
    if not math.isfinite(result) or result <= 0:
        raise ValueError('Invalid Claude card timestamp')
    return result


def _timestamps(data):
    if isinstance(data, dict):
        for key, value in data.items():
            if value is not None and TIMESTAMP_KEY.search(key):
                yield _timestamp(value)
            elif isinstance(value, (dict, list)):
                yield from _timestamps(value)
    elif isinstance(data, list):
        for item in data:
            yield from _timestamps(item)


def _archive_bytes(raw, data):
    if 'isArchived' not in data:
        offset = raw.index(b'{') + 1
        return raw[:offset] + b'"isArchived":true,' + raw[offset:]
    source = raw.decode('utf-8')
    decoder = json.JSONDecoder()
    spaces = re.compile(r'[ \t\r\n]*')
    offset = source.index('{') + 1
    while True:
        key, offset = decoder.raw_decode(source, spaces.match(source, offset).end())
        offset = spaces.match(source, offset).end() + 1  # colon
        start = spaces.match(source, offset).end()
        _, offset = decoder.raw_decode(source, start)
        if key == 'isArchived':
            return (source[:start] + 'true' + source[offset:]).encode('utf-8')
        offset = spaces.match(source, offset).end() + 1  # comma


def _row(folder, path, data, raw, signature, days, blocked, now):
    ident = data.get('cliSessionId')
    if (not isinstance(ident, str) or not connections.UUID.fullmatch(ident)
            or ident.casefold() in blocked or not LOCAL_CARD.fullmatch(path.name)
            or data.get('sessionId') != path.stem
            or data.get('isArchived', False) is not False
            or data.get('prState') not in (None, 'CLOSED', 'MERGED')):
        return None
    status = data.get('status')
    if status is not None and (not isinstance(status, str) or status.casefold() not in INACTIVE):
        return None
    cwd = data.get('cwd')
    if cwd is not None and (not isinstance(cwd, str) or
                            re.search(r'(?:^|[\\/])\.?worktrees?(?:[\\/]|$)', cwd, re.I)):
        return None
    if any(value and PROTECTION.search(key) for key, value in data.items()):
        return None
    activity = max(_timestamp(data.get('lastActivityAt')), signature[3] / 1_000_000_000, *_timestamps(data))
    if signature[3] <= 0 or now - activity <= days * 86400:
        return None
    title = data.get('title')
    return dict(id=ident.casefold(), title=title[:300] if isinstance(title, str) and title.strip()
                else 'Untitled Code session', activity=activity, proof=dict(
                    path=path.relative_to(folder).as_posix(), sha256=_digest(raw),
                    archived_sha256=_digest(_archive_bytes(raw, data)), signature=list(signature)))


def _inventory(folder):
    """Require complete coverage before asserting that a local or CLI ID is unique."""
    if not discovery.safe(folder).exists():
        return []
    entries = []
    todo = [folder]
    examined = 0
    bytes_read = 0
    while todo:
        directory = discovery.safe(todo.pop())
        with os.scandir(directory) as listing:
            for entry in listing:
                examined += 1
                if examined > 60_000:
                    raise ValueError('Claude card inventory exceeds the limit')
                path = Path(entry.path)
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x441400:
                    raise ValueError('Claude card inventory contains redirected entries')
                if stat.S_ISDIR(info.st_mode):
                    todo.append(path)
                elif path.name.casefold().startswith('local_') and path.suffix.casefold() == '.json':
                    raw, signature = _read(path)
                    bytes_read += len(raw)
                    if bytes_read > 64_000_000:
                        raise ValueError('Claude card inventory exceeds the byte limit')
                    data = _card(raw)
                    entries.append((path, data, raw, signature))
    return entries


def _unique(entries):
    local = Counter(path.stem.casefold() for path, *_ in entries)
    cli = Counter(data['cliSessionId'].casefold() for _, data, *_ in entries
                  if isinstance(data.get('cliSessionId'), str))
    return [entry for entry in entries if local[entry[0].stem.casefold()] == 1
            and isinstance(entry[1].get('cliSessionId'), str)
            and cli[entry[1]['cliSessionId'].casefold()] == 1]


def _folder(root, days):
    if (type(days) is not int or days < 7 or not root.is_absolute()
            or '..' in root.parts or root.drive.startswith(chr(92))):
        raise ValueError('Invalid Claude profile or minimum age')
    return root / 'claude-code-sessions'


def scan(root: Path, days: int, blocked: set[str]) -> list[dict]:
    folder = _folder(root, days)
    now = time.time()
    rows = []
    for entry in _unique(_inventory(folder)):
        try:
            row = _row(folder, *entry, days, blocked, now)
        except (ValueError, OverflowError, OSError, RecursionError):
            continue
        if row is not None:
            rows.append(row)
    return sorted(rows, key=lambda row: (row['activity'], row['id']))


def _move(source, destination, replace=False):
    if os.name == 'nt':
        from ctypes import wintypes
        move = ctypes.WinDLL('kernel32', use_last_error=True).MoveFileExW
        move.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD)
        move.restype = wintypes.BOOL
        if not move(str(source), str(destination), 8 | int(replace)):  # WRITE_THROUGH
            raise ctypes.WinError(ctypes.get_last_error())
    elif replace:
        os.replace(source, destination)
    else:
        os.link(source, destination)


def _stage(path, raw, mtime=None):
    with tempfile.NamedTemporaryFile(dir=discovery.safe(path.parent), prefix='.shelf-card-',
                                     delete=False) as stream:
        staged = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            if mtime is not None:
                os.utime(staged, ns=(mtime, mtime))
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            staged.unlink(missing_ok=True)
            raise
    return staged


def _current(folder, row, days, blocked, archive):
    ident = row['id']
    if not isinstance(ident, str) or not connections.UUID.fullmatch(ident) or ident.casefold() in blocked:
        raise ValueError('Protected or invalid Claude session')
    for path, data, raw, signature in _unique(_inventory(folder)):
        if data['cliSessionId'].casefold() != ident:
            continue
        proof = row['proof']
        if archive:
            current = _row(folder, path, data, raw, signature, days, blocked, time.time())
            if current is not None and current['proof'] == proof:
                return path, raw, signature, _archive_bytes(raw, data)
        elif (path.relative_to(folder).as_posix() == proof['path']
                and data.get('sessionId') == path.stem
                and data.get('isArchived') is True and _digest(raw) == proof['archived_sha256']):
            return path, raw, signature, None
    raise ValueError('Claude card no longer matches the reviewed state')


def change(root: Path, row: dict, archive: bool, days: int, blocked: set[str], backup: Path) -> None:
    _change(root, row, archive, days, blocked, backup, _app_closed)


def _change(root, row, archive, days, blocked, backup, can_change):
    folder = _folder(root, days)
    if (type(archive) is not bool or not backup.is_absolute()
            or '..' in backup.parts or backup.drive.startswith(chr(92))):
        raise ValueError('Invalid Claude card change or backup location')
    if backup.is_relative_to(root):
        raise ValueError('Claude card backup must be outside the Claude profile')
    if not can_change():
        raise PermissionError('Close Claude before changing its local Code cards')
    path, raw, signature, replacement = _current(folder, row, days, blocked, archive)
    discovery.safe(backup)
    mtime = row['proof']['signature'][3]
    if archive:
        copy = _stage(backup, raw)
        try:
            _move(copy, backup)
        finally:
            copy.unlink(missing_ok=True)
    backup_bytes, backup_signature = _read(backup)
    if _digest(backup_bytes) != row['proof']['sha256']:
        raise ValueError('Claude card backup verification failed')
    if not archive:
        replacement = backup_bytes
        if _archive_bytes(backup_bytes, _card(backup_bytes)) != raw:
            raise ValueError('Claude card backup does not match the archived state')
    staged = _stage(path, replacement, mtime)
    try:
        if _current(folder, row, days, blocked, archive)[:3] != (path, raw, signature):
            raise ValueError('Claude card changed during the operation')
        if _read(backup) != (backup_bytes, backup_signature) or _read(staged)[0] != replacement:
            raise ValueError('Claude card backup or staged write changed')
        if not can_change():
            raise PermissionError('Claude reopened before the Code card could be changed')
        if _read(path) != (raw, signature):
            raise ValueError('Claude card changed before replacement')
        if row['id'] in blocked:
            raise ValueError('Claude session became protected')
        _move(staged, path, replace=True)
    finally:
        staged.unlink(missing_ok=True)


@contextmanager
def _practice_sandbox(days):
    """Bind mutation to fixture files created in a fresh temporary directory."""
    with tempfile.TemporaryDirectory(prefix='shelf-practice-') as directory:
        sandbox = discovery.safe(Path(directory).absolute())
        profile = sandbox / 'profile'
        folder = profile / 'claude-code-sessions'
        folder.mkdir(parents=True)
        backup = sandbox / 'backup.json'
        now = int(time.time())
        old = now - (days + 3) * 86400
        fixtures = (
            ('Archive practice', old, 'idle', False, False),
            ('Pinned practice card', old, 'idle', True, False),
            ('Active practice card', old, 'running', False, False),
            ('Recent practice card', now, 'idle', False, False),
            ('Linked practice card', old, 'idle', False, True),
        )
        originals = {}
        blocked = set()
        for title, activity, status, pinned, linked in fixtures:
            card = folder / f'local_{uuid.uuid4()}.json'
            ident = str(uuid.uuid4())
            raw = (json.dumps(dict(
                sessionId=card.stem, cliSessionId=ident, title=title,
                lastActivityAt=activity * 1000, status=status, isPinned=pinned,
                isArchived=False,
            ), indent=2) + '\r\n').encode('utf-8')
            with card.open('xb') as stream:
                stream.write(raw)
            os.utime(card, (activity, activity))
            originals[card] = raw
            if linked:
                blocked.add(ident)

        eligible = next(iter(originals))
        eligible_id = _card(originals[eligible])['cliSessionId']
        archived = _archive_bytes(originals[eligible], _card(originals[eligible]))
        directories = (sandbox, profile, folder)
        directory_ids = tuple(
            (info.st_dev, info.st_ino) for info in (path.lstat() for path in directories)
        )

        def practice_change(row, archive):
            if row['id'] != eligible_id or row['proof']['path'] != eligible.name:
                raise ValueError('Invalid practice card')

            def fixture_intact():
                current_ids = tuple((info.st_dev, info.st_ino) for info in
                                    (discovery.safe(path).lstat() for path in directories))
                return (current_ids == directory_ids and all(
                    _read(card)[0] == (archived if card == eligible and not archive else raw)
                    for card, raw in originals.items()
                ))

            _change(profile, row, archive, days, blocked, backup, fixture_intact)

        yield profile, backup, blocked.copy(), originals.copy(), practice_change
