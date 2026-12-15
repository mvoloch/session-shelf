import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import t3library


ENV = '12345678-1234-1234-1234-123456789abc'
NATIVE = 'abcdef12-abcd-abcd-abcd-abcdef123456'
DATE = '2026-12-15T12:25:00Z'
LIVE = 'import:custom:' + NATIVE
DELETED = 'deleted'
DELEGATED = 'thread:delegated-task:child'
SCHEMA = '''
CREATE TABLE orchestration_v2_projection_threads (
    thread_id TEXT PRIMARY KEY, title TEXT, project_id TEXT, default_provider TEXT,
    provider_instance_id TEXT, active_provider_thread_id TEXT, created_at TEXT,
    updated_at TEXT, archived_at TEXT, deleted_at TEXT
);
CREATE TABLE projection_projects (project_id TEXT PRIMARY KEY, title TEXT, deleted_at TEXT);
CREATE TABLE orchestration_v2_projection_provider_threads (
    provider_thread_id TEXT PRIMARY KEY, thread_id TEXT, driver TEXT, provider_instance_id TEXT,
    payload_json TEXT
);
CREATE TABLE orchestration_v2_projection_runs (thread_id TEXT, status TEXT, completed_at TEXT);
CREATE TABLE orchestration_v2_projection_messages (
    thread_id TEXT, role TEXT, search_text TEXT, created_at TEXT
);
CREATE TABLE projection_thread_messages (thread_id TEXT, role TEXT, text TEXT, created_at TEXT);
'''


class T3LibraryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.folder = self.root / 'userdata'
        self.folder.mkdir()
        self.database = self.folder / 'statev2.sqlite'
        self.environment = self.folder / 'environment-id'
        self.environment.write_text(ENV + '\n', encoding='ascii')
        with closing(sqlite3.connect(self.database)) as db, db:
            db.executescript(SCHEMA)
            db.execute('INSERT INTO projection_projects VALUES (?, ?, ?)', ('p', 'Local project', None))
            db.executemany('INSERT INTO orchestration_v2_projection_threads VALUES (?,?,?,?,?,?,?,?,?,?)', [
                (LIVE, 'Imported', 'p', 'claudeAgent', 'custom-account', 'a', DATE, DATE, DATE, None),
                (DELETED, 'Deleted', 'p', 'codex', 'codex', None, DATE, DATE, None, DATE),
                (DELEGATED, 'Delegated', 'p', 'codex', 'codex', None, DATE, DATE, None, None),
                ('thread:draft:new', 'Draft', 'p', 'codex', 'codex', None, DATE, DATE, None, None),
            ])
            db.execute('INSERT INTO orchestration_v2_projection_runs VALUES (?,?,?)', (LIVE, 'running', None))
            db.execute('INSERT INTO orchestration_v2_projection_runs VALUES (?,?,?)', (DELEGATED, 'running', DATE))
            db.executemany('INSERT INTO orchestration_v2_projection_provider_threads VALUES (?,?,?,?,?)', [
                (key, tid, 'claudeAgent', 'custom-account',
                 json.dumps({'nativeThreadRef': {'nativeId': NATIVE, 'strength': strength}}))
                for key, tid, strength in [('a', LIVE, 'strong'), ('b', DELETED, 'weak')]
            ])
            db.executemany('INSERT INTO orchestration_v2_projection_messages VALUES (?,?,?,?)', [
                (LIVE, 'user', 'Question', DATE),
                (LIVE, 'assistant', 'Answer', DATE),
                (LIVE, 'system', 'Hidden', DATE),
                (DELETED, 'user', 'Deleted', DATE),
            ])
            db.execute('INSERT INTO projection_thread_messages VALUES (?,?,?,?)',
                       (DELEGATED, 'assistant', 'Legacy text', DATE))

    def test_records_respect_scope_and_preserve_exact_profile(self):
        rows = {row['id']: row for row in t3library.records(self.folder)}
        self.assertEqual(set(rows), {LIVE, DELEGATED})
        self.assertEqual(rows[LIVE], dict(id=LIVE, title='Imported', project='Local project',
                                         source='T3 · Claude', date='2026-12-15T12:25:00+00:00', kind='t3',
                                         archived=True, running=True, provider='custom-account'))
        self.assertFalse(rows[DELEGATED]['running'])

    def test_read_returns_only_exact_thread_text_and_legacy_fallback(self):
        self.assertEqual(t3library.read(self.folder, LIVE), 'user:\nQuestion\n\nassistant:\nAnswer')
        self.assertEqual(t3library.read(self.folder, DELEGATED), 'assistant:\nLegacy text')
        with self.assertRaises(LookupError):
            t3library.read(self.folder, DELETED)
        with self.assertRaises(ValueError):
            t3library.read(self.folder, 'thread:draft:new')

    def test_read_limits_long_unicode_text(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('UPDATE orchestration_v2_projection_messages SET search_text = ? WHERE role = ?',
                       ('🧭' * (t3library.TEXT_LIMIT + 20), 'assistant'))
        content = t3library.read(self.folder, LIVE)
        self.assertEqual(len(content), t3library.TEXT_LIMIT)
        self.assertTrue(content.endswith('🧭'))

    def test_target_revalidates_live_row_and_environment(self):
        expected = f't3code://threads/{ENV}/import%3Acustom%3A{NATIVE}'
        self.assertEqual(t3library.target(self.folder, LIVE), expected)
        for invalid in (DELEGATED, 'draft:pending', '../other', 'bad?id', "x' OR 1=1"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                t3library.target(self.folder, invalid)
        with self.assertRaises(LookupError):
            t3library.target(self.folder, 'unknown')
        self.environment.write_text(ENV + ' ' * 200 + 'invalid', encoding='ascii')
        with self.assertRaises(ValueError):
            t3library.target(self.folder, LIVE)
        self.environment.write_text(ENV, encoding='ascii')
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('UPDATE orchestration_v2_projection_threads SET deleted_at = ? WHERE thread_id = ?',
                       (DATE, LIVE))
        with self.assertRaises(LookupError):
            t3library.target(self.folder, LIVE)

    def test_bindings_include_deleted_and_weak_origins(self):
        self.assertEqual(t3library.bindings(self.folder), {
            NATIVE: {('custom-account', LIVE, 'strong'), ('custom-account', DELETED, 'weak')},
        })

    def test_cloud_paths_and_file_links_are_rejected(self):
        with self.assertRaises(ValueError):
            t3library.records(self.root / 'OneDrive - Sample' / 'userdata')
        sidecar = self.folder / 'statev2.sqlite-wal'
        try:
            sidecar.symlink_to(self.environment)
        except OSError:
            self.skipTest('Creating symlinks requires OS privileges')
        with self.assertRaises(ValueError):
            t3library.records(self.folder)

    def test_reading_leaves_synthetic_database_and_environment_intact(self):
        before = {path.name: (path.read_bytes(), path.stat().st_mtime_ns) for path in self.folder.iterdir()}
        t3library.records(self.folder)
        t3library.read(self.folder, LIVE)
        t3library.target(self.folder, LIVE)
        t3library.bindings(self.folder)
        after = {path.name: (path.read_bytes(), path.stat().st_mtime_ns) for path in self.folder.iterdir()}
        self.assertEqual(after, before)


if __name__ == '__main__':
    unittest.main()
