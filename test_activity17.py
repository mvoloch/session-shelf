import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path

import connectors
import organization
import t3library
from test_t3library import SCHEMA


OLD = '2026-11-01T12:00:00Z'
RECENT = '2026-12-14T08:00:00-04:00'
NOW = datetime.fromisoformat('2026-12-15T12:00:00+00:00').timestamp()
FULL_ACTIVITY_SCHEMA = """
ALTER TABLE orchestration_v2_projection_threads ADD payload_json TEXT;
ALTER TABLE orchestration_v2_projection_threads ADD fork_run_ids_json TEXT;
ALTER TABLE orchestration_v2_projection_runs ADD requested_at TEXT;
ALTER TABLE orchestration_v2_projection_messages ADD updated_at TEXT;
ALTER TABLE orchestration_v2_projection_messages ADD streaming INTEGER NOT NULL DEFAULT 0;
ALTER TABLE projection_thread_messages ADD updated_at TEXT;
ALTER TABLE projection_thread_messages ADD is_streaming INTEGER NOT NULL DEFAULT 0;

CREATE TABLE projection_threads (thread_id TEXT PRIMARY KEY, created_at TEXT, updated_at TEXT,
    latest_user_message_at TEXT, pinned_at TEXT, archived_at TEXT, pending_approval_count INTEGER,
    pending_user_input_count INTEGER, has_actionable_proposed_plan INTEGER, snoozed_until TEXT,
    worktree_path TEXT, linked_pull_request_json TEXT, branch_pull_request_json TEXT, deleted_at TEXT);
CREATE TABLE scheduled_tasks (thread_id TEXT, pending_outcome_thread_id TEXT);
CREATE TABLE orchestration_v2_projection_subagents (thread_id TEXT, child_thread_id TEXT);
CREATE TABLE orchestration_v2_projection_context_transfers (source_thread_id TEXT, target_thread_id TEXT);
CREATE TABLE orchestration_v2_projection_provider_sessions (thread_id TEXT, status TEXT, updated_at TEXT);
CREATE TABLE projection_thread_sessions (thread_id TEXT, status TEXT, active_turn_id TEXT, updated_at TEXT);
CREATE TABLE provider_session_runtime (thread_id TEXT, status TEXT, last_seen_at TEXT);
CREATE TABLE orchestration_v2_projection_runtime_requests (thread_id TEXT, created_at TEXT, resolved_at TEXT);
CREATE TABLE orchestration_v2_effect_outbox (thread_id TEXT, completed_at TEXT);
CREATE TABLE orchestration_v2_thread_launch_workflows (thread_id TEXT, message_committed INTEGER);
"""


class T3ActivityTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name).resolve()
        self.dbfile = self.folder / 'statev2.sqlite'
        with closing(sqlite3.connect(self.dbfile)) as db, db:
            db.executescript(SCHEMA + FULL_ACTIVITY_SCHEMA)
            db.execute('''
                INSERT INTO orchestration_v2_projection_threads
                    (thread_id, default_provider, created_at, updated_at, payload_json)
                VALUES ('thread', 'codex', ?, ?, '{}')
            ''', (OLD, OLD))

    def execute(self, statement, *parameters):
        with closing(sqlite3.connect(self.dbfile)) as db, db:
            db.execute(statement, parameters)

    def card(self):
        return t3library.records(self.folder)[0]

    def test_old_thread_is_eligible_and_reader_preserves_source(self):
        before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.folder.iterdir()}
        card = self.card()
        self.assertEqual(card['last_activity'], '2026-11-01T12:00:00+00:00')
        self.assertEqual(organization.archive_candidates([card], NOW), [0])
        after = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.folder.iterdir()}
        self.assertEqual(before, after)

    def test_uses_latest_message_update_across_projections_and_time_zones(self):
        self.execute("INSERT INTO orchestration_v2_projection_messages (thread_id, created_at, updated_at)"
                     " VALUES ('thread', ?, ?)", OLD, '2026-12-14T11:59:00Z')
        self.execute("INSERT INTO projection_thread_messages (thread_id, created_at, updated_at)"
                     " VALUES ('thread', ?, ?)", OLD, RECENT)
        card = self.card()
        self.assertEqual(card['last_activity'], '2026-12-14T12:00:00+00:00')
        self.assertEqual(organization.archive_candidates([card], NOW), [])

    def test_unzoned_activity_and_missing_schema_exclude_thread(self):
        self.execute("UPDATE orchestration_v2_projection_threads SET updated_at = '2026-11-01T12:00:00'")
        self.assertTrue(self.card()['ambiguous'])
        self.assertNotIn('last_activity', self.card())
        self.execute('DROP TABLE scheduled_tasks')
        self.assertNotIn('last_activity', self.card())
        self.assertEqual(organization.archive_candidates([self.card()], NOW), [])

    def test_pending_unknown_run_dependency_schedule_and_pin(self):
        self.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('thread', 'future-status', NULL, ?)", OLD)
        self.execute("INSERT INTO orchestration_v2_projection_runtime_requests VALUES ('thread', ?, NULL)", OLD)
        self.execute("INSERT INTO orchestration_v2_projection_subagents VALUES ('parent', 'thread')")
        self.execute("INSERT INTO scheduled_tasks VALUES ('initiator', 'thread')")
        self.execute("INSERT INTO projection_threads (thread_id, pinned_at) VALUES ('thread', ?)", OLD)
        card = self.card()
        for flag in ('live', 'pending', 'dependent', 'auto', 'pinned'):
            with self.subTest(flag=flag):
                self.assertIs(card[flag], True)
        self.assertEqual(organization.archive_candidates([card], NOW), [])


class DesktopActivityTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name).resolve() / 'local_abcdef12-abcd-abcd-abcd-abcdef123456.json'
        self.old = int(datetime.fromisoformat(OLD).timestamp())
        self.recent = int(datetime.fromisoformat(RECENT).timestamp())

    def card(self, mtime, **extras):
        payload = {'sessionId': self.path.stem, 'lastActivityAt': self.old * 1000, **extras}
        self.path.write_text(json.dumps(payload), encoding='utf-8')
        os.utime(self.path, (mtime, mtime))
        return connectors.desktop_card(self.path)

    def test_focus_turn_and_waiting_exceptions(self):
        for field in ('lastFocusedAt','latestUserFrameAt','lastTurnEdgeAt'):
            card=self.card(self.old,**{field:self.recent*1000})
            self.assertFalse(organization.archive_candidates([card],NOW))
        for field in ('isStreaming','hasPendingApproval'):
            self.assertFalse(organization.archive_candidates([self.card(self.old,**{field:True})],NOW))

    def test_later_mtime_or_metadata_prevents_candidate(self):
        old_card = self.card(self.old)
        self.assertEqual(organization.archive_candidates([old_card], NOW), [0])
        mtime_card = self.card(self.recent)
        updated_card = self.card(self.old, updatedAt=self.recent * 1000)
        self.assertEqual(mtime_card['last_activity'], '2026-12-14T12:00:00+00:00')
        self.assertEqual(updated_card['last_activity'], mtime_card['last_activity'])
        self.assertEqual(organization.archive_candidates([mtime_card, updated_card], NOW), [])

    def test_ambiguous_state_protection_flags_and_invalid_dates(self):
        for flag, fields in (
            ('ambiguous', {'status': 'unknown-new-status'}),
            ('ambiguous', {'updatedAt': '2026-11-01T12:00:00'}),
            ('pinned', {'pinCopyId': 'copy'}),
            ('star', {'isStarred': True}),
            ('live', {'isActive': True}),
            ('pending', {'pendingFirstStart': True}),
            ('dependent', {'worktreePath': 'workspace'}),
            ('auto', {'scheduledTaskId': 'task'}),
        ):
            with self.subTest(flag=flag, fields=fields):
                card = self.card(self.old, **fields)
                self.assertIs(card[flag], True)
                self.assertEqual(organization.archive_candidates([card], NOW), [])
        with self.assertRaises(ValueError):
            self.card(self.old, lastActivityAt=True)


if __name__ == '__main__':
    unittest.main()
