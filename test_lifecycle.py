import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.name == "nt", "The setup executable requires Windows")
class InstallerLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory(prefix="shelf-24-lifecycle-")
        cls.addClassCleanup(directory.cleanup)
        folder = Path(directory.name)
        payload = folder / "payload"
        (payload / "assets").mkdir(parents=True)
        (payload / "SessionShelf.exe").write_bytes(b"synthetic executable")
        (payload / "assets" / "asset.txt").write_bytes(b"synthetic resource")
        cls.setup = folder / "Setup.exe"
        subprocess.run(
            [sys.executable, "-B", str(Path(__file__).with_name("pack_setup.py")),
             str(payload), str(cls.setup)],
            check=True, capture_output=True, text=True,
        )

    def setUp(self):
        directory = TemporaryDirectory(prefix="shelf-24-sandbox-")
        self.addCleanup(directory.cleanup)
        self.parent = Path(directory.name)
        self.root = self.parent / "SessionShelf"
        self.programs = self.parent / "Programs"
        self.preview = self.root / "Preview24"
        self.shortcut = self.programs / "Session Shelf 24.lnk"
        self.tour = self.programs / "Session Shelf 24 Guided Tour.lnk"
        self.run_setup("--test-install", 0)

    def run_setup(self, mode, expected):
        completed = subprocess.run(
            [str(self.setup), mode, str(self.parent)],
            capture_output=True, text=True, timeout=25,
        )
        self.assertEqual(completed.returncode, expected, completed.stderr)

    def assert_preview_present(self):
        self.assertEqual((self.preview / "SessionShelf.exe").read_bytes(), b"synthetic executable")
        self.assertTrue(self.tour.is_file())

    def test_install_reopen_and_remove_preserve_neighbors(self):
        older = self.root / "Preview21" / "SessionShelf.exe"
        older.parent.mkdir()
        shared = self.root / "settings.json"
        older_link = self.programs / "Session Shelf 21.lnk"
        for path in older, shared, older_link:
            path.write_bytes(b"preserve")
        self.run_setup("--test-install", 0)
        self.run_setup("--test-uninstall", 0)
        self.assertFalse(self.preview.exists())
        self.assertFalse(self.shortcut.exists())
        self.assertFalse(self.tour.exists())
        for path in older, shared, older_link:
            self.assertEqual(path.read_bytes(), b"preserve")
        self.run_setup("--test-uninstall", 1)
        self.run_setup("--test-install", 0)
        self.assert_preview_present()

    def test_changed_payload_blocks_removal(self):
        asset = self.preview / "assets" / "asset.txt"
        asset.write_bytes(b"modified")
        self.run_setup("--test-uninstall", 1)
        self.assertEqual(asset.read_bytes(), b"modified")
        self.assertTrue(self.shortcut.is_file())
        self.assert_preview_present()

    def test_extra_file_blocks_removal(self):
        user_file = self.preview / "notes.txt"
        user_file.write_bytes(b"my notes")
        self.run_setup("--test-uninstall", 1)
        self.assertEqual(user_file.read_bytes(), b"my notes")
        self.assert_preview_present()

    def test_changed_or_missing_shortcut_blocks_removal(self):
        self.shortcut.write_bytes(b"a different shortcut")
        self.run_setup("--test-uninstall", 1)
        self.assertEqual(self.shortcut.read_bytes(), b"a different shortcut")
        self.shortcut.unlink()
        self.run_setup("--test-uninstall", 1)
        self.assert_preview_present()

    def test_locked_shortcut_preserves_installation(self):
        with self.tour.open("rb") as locked:
            original = locked.read()
            self.run_setup("--test-uninstall", 1)
            self.assertTrue(self.shortcut.is_file())
            self.assertEqual(self.tour.read_bytes(), original)
            self.assert_preview_present()
        self.run_setup("--test-uninstall", 0)

    def test_read_only_payload_blocks_removal(self):
        asset = self.preview / "assets" / "asset.txt"
        asset.chmod(0o444)
        try:
            self.run_setup("--test-uninstall", 1)
            self.assertEqual(asset.read_bytes(), b"synthetic resource")
            self.assertTrue(self.shortcut.is_file())
            self.assert_preview_present()
        finally:
            asset.chmod(0o666)

    def test_missing_receipt_blocks_removal(self):
        (self.preview / ".setup-shortcuts").unlink()
        self.run_setup("--test-uninstall", 1)
        self.assertTrue(self.shortcut.is_file())
        self.assert_preview_present()

    def test_named_stream_blocks_removal(self):
        asset = self.preview / "assets" / "asset.txt"
        stream = Path(str(asset) + ":notes")
        stream.write_bytes(b"preserve")
        self.run_setup("--test-uninstall", 1)
        self.assertEqual(stream.read_bytes(), b"preserve")
        self.assert_preview_present()

    def test_reparse_directory_blocks_removal(self):
        asset_dir = self.preview / "assets"
        external = self.parent / "elsewhere"
        asset_dir.rename(external)
        subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(asset_dir), str(external)],
            capture_output=True, text=True, check=True,
        )
        try:
            self.run_setup("--test-uninstall", 1)
            self.assertEqual((external / "asset.txt").read_bytes(), b"synthetic resource")
            self.assert_preview_present()
        finally:
            asset_dir.rmdir()


if __name__ == "__main__":
    unittest.main()
