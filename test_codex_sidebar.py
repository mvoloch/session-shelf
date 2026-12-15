from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import codex_sidebar as adapter


IDENT = "12345678-1234-5678-1234-567812345678"


@unittest.skipUnless(os.name == "nt", "Windows native adapter")
class TestCodexSidebar(unittest.TestCase):
    def test_extended_prefix_only(self):
        prefix="\\\\?\\"
        self.assertTrue(adapter._same_cwd(r"C:\demo",prefix+r"C:\demo"))
        self.assertFalse(adapter._same_cwd(r"C:\demo",prefix+r"C:\other"))
        for name in [r"C:\demo.",r"C:\foo\..\demo",r"\\server\share",r"C:\AUX",r"C:\a/b"]:
            self.assertFalse(adapter._same_cwd(name,prefix+name))

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        patcher = patch.object(Path, "home", return_value=home)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.profile = home / ".codex"
        self.root = self.profile / "sessions"
        self.day = self.root / "2025" / "02" / "18"
        self.day.mkdir(parents=True)
        self.path = self.day / f"rollout-2025-02-18T13-10-10-{IDENT}.jsonl"
        self.archived = self.profile / "archived_sessions" / self.path.name
        self.archived.parent.mkdir()
        self.db = self.profile / "state_5.sqlite"
        self.receipt = home / "receipt.json"
        self.pins = self.profile / ".codex-global-state.json"
        self.pins.write_text('{"pinned-thread-ids":[]}', encoding="utf8")
        self.path.write_text(json.dumps(dict(type="session_meta", payload=dict(
            id=IDENT, cwd=str(home), source="cli"))) + "\n", encoding="utf8")
        old = int(time.time()) - 8 * 86400
        os.utime(self.path, (old, old))
        with closing(sqlite3.connect(self.db)) as db, db:
            db.executescript("""
                CREATE TABLE threads (
                    id TEXT PRIMARY KEY, archived INTEGER, is_pinned INTEGER,
                    title TEXT, name TEXT, rollout_path TEXT, source TEXT, cwd TEXT,
                    created_at INTEGER, updated_at INTEGER, recency_at INTEGER,
                    updated_at_ms INTEGER, recency_at_ms INTEGER, thread_section_id TEXT,
                    attached_thread_parent_id TEXT
                );
                CREATE TABLE thread_spawn_edges (parent_thread_id TEXT, child_thread_id TEXT);
            """)
            db.execute("INSERT INTO threads VALUES (?,0,0,'Title',NULL,?,'cli',?,?,?,NULL,NULL,NULL,NULL,NULL)",
                       (IDENT, str(self.path), str(home), old, old))
        self.exe = home / "codex.exe"
        self.exe.touch()

    def scan(self, days=7, blocked=None):
        return adapter.scan(self.root, days, blocked or set())

    def update(self, sql, values=()):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute(sql, values)

    def command(self, args, **kwargs):
        from subprocess import CompletedProcess
        _, flag, verb, arg = args
        self.assertEqual(flag,"--no-daemon")
        if arg == "--help":
            return CompletedProcess(args, 0, f"Usage: codex {verb} [OPTIONS] <SESSION> (UUID)")
        self.assertEqual(arg, IDENT)
        self.assertTrue(self.receipt.is_file())
        self.assertEqual(kwargs["env"]["CODEX_HOME"], str(self.profile))
        self.assertEqual(kwargs["env"]["CODEX_SQLITE_HOME"], str(self.profile))
        before, after = (self.path, self.archived) if verb == "archive" else (self.archived, self.path)
        before.rename(after)
        self.update("UPDATE threads SET archived=?, rollout_path=?", (verb == "archive", str(after)))
        return CompletedProcess(args, 0, "")

    def change(self, row, archive, blocked=None):
        with (patch.object(adapter, "_closed"),
              patch.object(adapter.cli_resume, "_executable", return_value=self.exe),
              patch.object(adapter.subprocess, "run", side_effect=self.command)):
            adapter.change(self.root, row, archive, 7, blocked if blocked is not None else set(), self.receipt)

    def test_round_trip_and_receipt(self):
        row = json.loads(json.dumps(self.scan()[0]))
        self.assertEqual(row["id"], IDENT)
        self.change(row, True)
        self.assertEqual(self.scan(), [])
        self.assertFalse(self.path.exists())
        self.assertTrue(self.archived.exists())
        self.assertEqual(len(self.receipt.read_text().splitlines()), 2)
        self.change(row, False)
        self.assertTrue(self.path.exists())
        self.assertFalse(self.archived.exists())
        self.assertEqual(len(self.receipt.read_text().splitlines()), 3)

    def test_protection_and_recency(self):
        self.assertEqual(self.scan(blocked={IDENT}), [])
        with self.assertRaises(ValueError):
            self.scan(days=6)
        for field, enabled in (
            ("is_pinned", 1), ("thread_section_id", IDENT), ("attached_thread_parent_id", IDENT),
            ("recency_at_ms", int(time.time() * 1000)),
        ):
            with self.subTest(field=field):
                self.update(f"UPDATE threads SET {field}=?", (enabled,))
                self.assertEqual(self.scan(), [])
                self.update(f"UPDATE threads SET {field}=?", (0 if field == "is_pinned" else None,))
        self.update("INSERT INTO thread_spawn_edges VALUES (?, 'child')", (IDENT,))
        self.assertEqual(self.scan(), [])
        self.update("DELETE FROM thread_spawn_edges")
        self.pins.write_text(json.dumps({"pinned-thread-ids": [IDENT]}))
        self.assertEqual(self.scan(), [])

    def test_changed_source_blocks_archive(self):
        row = self.scan()[0]
        self.path.write_text("{}\n", encoding="utf8")
        with self.assertRaises(ValueError):
            self.change(row, True)
        self.assertFalse(self.receipt.exists())

    def test_changed_archive_blocks_undo(self):
        row = self.scan()[0]
        self.change(row, True)
        with self.archived.open("ab") as stream:
            stream.write(b"{}\n")
        with self.assertRaises(ValueError):
            self.change(row, False)
        self.assertTrue(self.archived.exists())

    def test_t3_rechecked_after_durable_receipt(self):
        class LateBlock(set):
            def __contains__(self, value):
                return self.owner.receipt.exists() and value == IDENT

        row = self.scan()[0]
        blocked = LateBlock()
        blocked.owner = self
        with self.assertRaises(ValueError):
            self.change(row, True, blocked)
        self.assertTrue(self.path.exists())
        self.assertEqual(len(self.receipt.read_text().splitlines()), 1)


    def test_success_status_without_native_change_retains_only_pending_receipt(self):
        from subprocess import CompletedProcess

        def no_move(args, **kwargs):
            if args[-1] == "--help":
                return self.command(args, **kwargs)
            return CompletedProcess(args, 0, "")

        row = self.scan()[0]
        with (patch.object(adapter, "_closed"),
              patch.object(adapter.cli_resume, "_executable", return_value=self.exe),
              patch.object(adapter.subprocess, "run", side_effect=no_move)):
            with self.assertRaises(ValueError):
                adapter.change(self.root, row, True, 7, set(), self.receipt)
        self.assertTrue(self.path.exists())
        self.assertEqual(len(self.receipt.read_text().splitlines()), 1)

    def test_process_detection_blocks_codex_and_t3(self):
        from subprocess import CompletedProcess

        for image in ("Codex.exe", "t3code.exe"):
            with self.subTest(image=image):
                output = f'"{image}","1048","Console","1","2048 K"\r\n'.encode("ascii")
                with patch.object(adapter.subprocess, "run", return_value=CompletedProcess([], 0, output)):
                    with self.assertRaises(RuntimeError):
                        adapter._closed()


if __name__ == "__main__":
    unittest.main()
