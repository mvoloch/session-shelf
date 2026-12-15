"""Read the local T3 conversation projections without launching or writing to T3."""

import json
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


def _activity_date(value):
    """Parse only explicitly zoned, positive source timestamps."""
    if not isinstance(value, str):
        return None
    try:
        date = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if date.tzinfo is not None:
            date = date.astimezone(timezone.utc)
            if date.timestamp() > 0:
                return date
    except (ValueError, OverflowError, OSError):
        pass
    return None


_ACTIVITY_FLAGS = """
    SELECT l.created_at, l.updated_at, l.latest_user_message_at, l.pinned_at,
           l.archived_at, l.pending_approval_count, l.pending_user_input_count,
           l.has_actionable_proposed_plan, l.snoozed_until, l.worktree_path,
           l.linked_pull_request_json, l.branch_pull_request_json,
           t.fork_run_ids_json, t.payload_json,
           EXISTS (SELECT 1 FROM scheduled_tasks
                   WHERE thread_id = t.thread_id OR pending_outcome_thread_id = t.thread_id) AS auto,
           EXISTS (SELECT 1 FROM orchestration_v2_projection_subagents
                   WHERE thread_id = t.thread_id OR child_thread_id = t.thread_id)
             OR EXISTS (SELECT 1 FROM orchestration_v2_projection_context_transfers
                        WHERE source_thread_id = t.thread_id OR target_thread_id = t.thread_id) AS dependent,
           EXISTS (SELECT 1 FROM orchestration_v2_projection_runs
                   WHERE thread_id = t.thread_id AND (completed_at IS NULL OR
                         lower(status) IN ('running', 'active', 'inprogress', 'in_progress', 'queued', 'pending')))
             OR EXISTS (SELECT 1 FROM orchestration_v2_projection_messages
                        WHERE thread_id = t.thread_id AND streaming IS NOT 0)
             OR EXISTS (SELECT 1 FROM projection_thread_messages
                        WHERE thread_id = t.thread_id AND is_streaming IS NOT 0)
             OR EXISTS (SELECT 1 FROM orchestration_v2_projection_provider_sessions
                        WHERE thread_id = t.thread_id AND
                        status NOT IN ('idle', 'ready', 'stopped', 'closed', 'ended'))
             OR EXISTS (SELECT 1 FROM projection_thread_sessions
                        WHERE thread_id = t.thread_id AND
                        (active_turn_id IS NOT NULL OR status NOT IN ('idle', 'ready', 'stopped', 'closed', 'ended')))
             OR EXISTS (SELECT 1 FROM provider_session_runtime
                        WHERE thread_id = t.thread_id AND
                        status NOT IN ('idle', 'ready', 'stopped', 'closed', 'ended')) AS live,
           EXISTS (SELECT 1 FROM orchestration_v2_projection_runtime_requests
                   WHERE thread_id = t.thread_id AND resolved_at IS NULL)
             OR EXISTS (SELECT 1 FROM orchestration_v2_effect_outbox
                        WHERE thread_id = t.thread_id AND completed_at IS NULL)
             OR EXISTS (SELECT 1 FROM orchestration_v2_thread_launch_workflows
                        WHERE thread_id = t.thread_id AND message_committed IS NOT 1) AS pending
    FROM orchestration_v2_projection_threads AS t
    LEFT JOIN projection_threads AS l ON l.thread_id = t.thread_id AND l.deleted_at IS NULL
    WHERE t.thread_id = ?
"""

_ACTIVITY_TIMESTAMPS = """
    SELECT created_at, updated_at FROM orchestration_v2_projection_messages WHERE thread_id = :thread
    UNION ALL SELECT created_at, updated_at FROM projection_thread_messages WHERE thread_id = :thread
    UNION ALL SELECT requested_at, completed_at FROM orchestration_v2_projection_runs WHERE thread_id = :thread
    UNION ALL SELECT created_at, resolved_at FROM orchestration_v2_projection_runtime_requests WHERE thread_id = :thread
    UNION ALL SELECT updated_at, NULL FROM orchestration_v2_projection_provider_sessions WHERE thread_id = :thread
    UNION ALL SELECT updated_at, NULL FROM projection_thread_sessions WHERE thread_id = :thread
    UNION ALL SELECT last_seen_at, NULL FROM provider_session_runtime WHERE thread_id = :thread
"""


def _activity_evidence(db, row):
    tid = row['thread_id']
    flags = db.execute(_ACTIVITY_FLAGS, (tid,)).fetchone()
    result = {key: True for key in ('auto', 'dependent', 'live', 'pending') if flags[key]}
    if tid.casefold().startswith('thread:delegated-task:') or any(flags[key] for key in (
            'worktree_path', 'linked_pull_request_json', 'branch_pull_request_json')):
        result['dependent'] = True
    if any(flags[key] for key in ('pending_approval_count', 'pending_user_input_count',
                                  'has_actionable_proposed_plan', 'snoozed_until')):
        result['pending'] = True
    if flags['pinned_at']:
        result['pinned'] = True
    if flags['archived_at']:
        result['archived'] = True

    try:
        payload = json.loads(flags['payload_json'])
        forks = json.loads(flags['fork_run_ids_json']) if flags['fork_run_ids_json'] is not None else []
    except (TypeError, ValueError):
        return {**result, 'ambiguous': True}
    if not isinstance(payload, dict) or not isinstance(forks, list):
        return {**result, 'ambiguous': True}
    if forks:
        result['dependent'] = True
    for key, fields in (
        ('auto', ('scheduledTaskId', 'scheduledRunId', 'isScheduled')),
        ('dependent', ('parentThreadId', 'childThreadId', 'worktreePath', 'dependencyIds')),
        ('pinned', ('isPinned', 'pinnedAt')),
        ('star', ('isStarred', 'starredAt')),
        ('live', ('isActive', 'isRunning')),
        ('pending', ('pendingApprovalCount', 'pendingUserInputCount', 'hasActionableProposedPlan')),
    ):
        if any(payload.get(field) for field in fields):
            result[key] = True
    timestamps = [row['created_at'], row['updated_at']]
    timestamps.extend(flags[key] for key in ('created_at', 'updated_at', 'latest_user_message_at')
                      if flags[key] is not None)
    for first, second in db.execute(_ACTIVITY_TIMESTAMPS, {'thread': tid}):
        timestamps.append(first)
        if second is not None:
            timestamps.append(second)
    dates = [_activity_date(value) for value in timestamps]
    if None in dates:
        return {**result, 'ambiguous': True}
    return {**result, 'last_activity': max(dates).isoformat()}


def records(folder: Path) -> list[dict]:
    """Return active and archived conversation rows, with no transcript or paths."""
    with _open(folder) as db:
        result = []
        try:
            db.execute("EXPLAIN " + _ACTIVITY_FLAGS, (None,))
            db.execute("EXPLAIN " + _ACTIVITY_TIMESTAMPS, {'thread': None})
            activity_supported = True
        except sqlite3.OperationalError:
            activity_supported = False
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
            card = dict(id=tid, source='T3 · ' + label, date=date,
                               title=row['title'] or 'Untitled', project=row['project'] or 'Unassigned',
                               kind='t3', archived=bool(row['archived_at']), running=bool(row['running']),
                               provider=row['provider'])
            if activity_supported:
                card.update(_activity_evidence(db, row))
            result.append(card)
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
