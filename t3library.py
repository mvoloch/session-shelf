"""Read the local T3 conversation projections without launching or writing to T3."""

import os
import re
import sqlite3
import stat
from collections import defaultdict
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

import connections
from protection import PLACEHOLDER_ATTRIBUTES, REPARSE_ATTRIBUTE, _cloud_folder


TEXT_LIMIT = 120_000
_ID = re.compile(r'[a-zA-Z0-9:_%-]{1,512}')
_THREADS = 'orchestration_v2_projection_threads'
_DRIVER_LABELS = {
    'codex': 'Codex',
    'claudeagent': 'Claude',
    'antigravity': 'Antigravity',
}


def _valid_id(tid):
    if not isinstance(tid, str) or not _ID.fullmatch(tid):
        return False
    return not any(part == 'draft' or part.startswith(('draft-', 'draft_'))
                   for part in tid.casefold().split(':'))


def _check_path(path, *, directory=False, optional=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if optional:
            return
        raise
    attrs = getattr(info, 'st_file_attributes', 0)
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected_type(info.st_mode) or attrs & (PLACEHOLDER_ATTRIBUTES | REPARSE_ATTRIBUTE):
        raise ValueError('T3 requires an ordinary local directory and files.')


def _profile(folder):
    folder = Path(folder)
    if not folder.is_absolute() or '..' in folder.parts or str(folder).startswith(('\\\\', '//')):
        raise ValueError('Choose an absolute local T3 directory.')
    if os.name == 'nt':
        from ctypes import windll
        if windll.kernel32.GetDriveTypeW(folder.anchor) != 3:
            raise ValueError('Choose a T3 directory on a fixed local drive.')
    for directory in (*reversed(folder.parents), folder):
        if _cloud_folder(directory) or directory.name.casefold() in {'mobile documents', 'nextcloud'}:
            raise ValueError('A synchronized cloud directory cannot be used as a T3 profile.')
        _check_path(directory, directory=True)
    return folder


@contextmanager
def _open(folder):
    database = _profile(folder) / 'statev2.sqlite'
    _check_path(database)
    for suffix in ('-wal', '-shm', '-journal'):
        _check_path(database.with_name(database.name + suffix), optional=True)
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        yield db


def _iso(value):
    try:
        date = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (AttributeError, ValueError):
        return ''
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    return date.astimezone(timezone.utc).isoformat()


def _has_live_thread(db, tid):
    return db.execute(f'''
        SELECT 1 FROM {_THREADS} WHERE thread_id = ? AND deleted_at IS NULL
    ''', (tid,)).fetchone() is not None


def records(folder: Path) -> list[dict]:
    """Return active and archived conversation rows, with no transcript or paths."""
    with _open(folder) as db:
        result = []
        for row in db.execute(f'''
            SELECT t.thread_id, t.title, t.created_at, t.updated_at, t.archived_at,
                   p.title AS project, COALESCE(NULLIF(t.default_provider, ''), a.driver) AS driver,
                   COALESCE(NULLIF(t.provider_instance_id, ''), a.provider_instance_id, '') AS provider,
                   EXISTS (
                       SELECT 1 FROM orchestration_v2_projection_runs AS r
                       WHERE r.thread_id = t.thread_id AND r.completed_at IS NULL
                         AND r.status IN ('running', 'active', 'inProgress', 'in_progress')
                   ) AS running
            FROM {_THREADS} AS t
            LEFT JOIN projection_projects AS p
              ON p.project_id = t.project_id AND p.deleted_at IS NULL
            LEFT JOIN orchestration_v2_projection_provider_threads AS a
              ON a.provider_thread_id = t.active_provider_thread_id AND a.thread_id = t.thread_id
            WHERE t.deleted_at IS NULL
        '''):
            tid = row['thread_id']
            date = _iso(row['updated_at']) or _iso(row['created_at'])
            if not _valid_id(tid) or not date:
                continue
            driver = row['driver'] or ''
            label = _DRIVER_LABELS.get(driver.casefold(), driver or 'Unknown provider')
            result.append(dict(id=tid, source='T3 · ' + label, date=date,
                               title=row['title'] or 'Untitled', project=row['project'] or 'Unassigned',
                               kind='t3', archived=bool(row['archived_at']), running=bool(row['running']),
                               provider=row['provider']))
    return sorted(result, key=lambda row: (row['date'], row['id']), reverse=True)


def read(folder: Path, tid: str) -> str:
    """Return up to TEXT_LIMIT characters of projected user and assistant text."""
    if not _valid_id(tid):
        raise ValueError('Invalid T3 thread ID.')
    with _open(folder) as db:
        if not _has_live_thread(db, tid):
            raise LookupError('T3 thread was not found.')
        for table, content in (('orchestration_v2_projection_messages', 'search_text'),
                               ('projection_thread_messages', 'text')):
            pieces = []
            remaining = TEXT_LIMIT
            for role, message in db.execute(f'''
                SELECT role, substr({content}, 1, ?) FROM {table}
                WHERE thread_id = ? AND role IN ('user', 'assistant') AND {content} <> ''
                ORDER BY created_at, rowid
            ''', (TEXT_LIMIT, tid)):
                prefix = ('\n\n' if pieces else '') + role + ':\n'
                piece = (prefix + message)[:remaining]
                pieces.append(piece)
                remaining -= len(piece)
                if not remaining:
                    break
            if pieces:
                return ''.join(pieces)
    return ''


def target(folder: Path, tid: str) -> str:
    """Revalidate the exact local target and return the desktop URI without launching it."""
    if not _valid_id(tid) or tid.casefold().startswith('thread:delegated-task:'):
        raise ValueError('Invalid T3 desktop target.')
    with _open(folder) as db:
        if not _has_live_thread(db, tid):
            raise LookupError('T3 thread was not found.')
        environment = Path(folder) / 'environment-id'
        _check_path(environment)
        with environment.open(encoding='ascii') as stream:
            env = stream.read(129)
        if len(env) > 128:
            raise ValueError('Invalid T3 environment ID.')
        return connections.link(env.strip(), tid)


def bindings(folder: Path) -> dict[str, set[tuple[str, str, str]]]:
    """Map exact native UUIDs to known T3 origins, including deleted T3 rows."""
    matches = defaultdict(set)
    with _open(folder) as db:
        for tid, provider, native, strength in db.execute(f'''
            SELECT t.thread_id, p.provider_instance_id,
                   json_extract(p.payload_json, '$.nativeThreadRef.nativeId'),
                   json_extract(p.payload_json, '$.nativeThreadRef.strength')
            FROM {_THREADS} AS t
            JOIN orchestration_v2_projection_provider_threads AS p USING (thread_id)
            WHERE json_valid(p.payload_json)
        '''):
            if _valid_id(tid) and isinstance(native, str) and connections.UUID.fullmatch(native):
                matches[native].add((provider or '', tid, strength or ''))
    return dict(matches)
