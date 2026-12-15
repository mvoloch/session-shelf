import os
import stat
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import sources


class SourceDiscoveryTest(unittest.TestCase):
    def setUp(self):
        workspace = self.enterContext(TemporaryDirectory())
        self.home = Path(workspace)

    def directory(self, name):
        path = self.home / name
        path.mkdir(parents=True)
        return path

    def test_discovers_profiles_and_only_supported_transcript_roots(self):
        for name in (".claude/projects", ".claude-enterprise/projects",
                     ".claude-login/projects", ".claude-research/projects",
                     ".codex/sessions", ".t3/userdata", ".gemini/antigravity",
                     ".codeium/windsurf", ".cursor", ".local/share/opencode",
                     "OneDrive - Work"):
            self.directory(name)
        custom = self.directory("custom-codex/sessions")
        self.directory("dedicated-claude/projects")
        (self.home / ".claude-policy.json").write_text("ignored", encoding="utf-8")
        env = {"CODEX_HOME": str(custom.parent),
               "CLAUDE_CONFIG_DIR": str(self.home / "dedicated-claude"),
               "OneDriveCommercial": str(self.home / "OneDrive - Work")}

        rows, issues = sources._discover(self.home, env)
        self.assertEqual(issues, [])
        self.assertEqual((rows, issues), sources._discover(self.home, env))
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        self.assertTrue(all(set(row) == {"id", "tool", "profile", "path", "capability", "status"}
                            for row in rows))
        self.assertTrue(all(len(row["id"]) == 64 and row["status"] == "detected" for row in rows))
        transcript_roots = {Path(row["path"]).relative_to(self.home).as_posix()
                            for row in rows if row["capability"] == "transcripts"}
        self.assertEqual(transcript_roots, {
            ".claude/projects", ".claude-enterprise/projects", ".claude-login/projects",
            ".claude-research/projects", ".codex/sessions", "custom-codex/sessions",
            "dedicated-claude/projects",
        })
        self.assertEqual({row["tool"] for row in rows if row["capability"] == "inventory"}, {
            "Claude Desktop", "T3", "Antigravity", "Gemini CLI", "Windsurf",
            "Cursor", "OpenCode", "Cloud sync",
        })

    def test_missing_sources_are_omitted_and_invalid_locations_are_reported(self):
        self.assertEqual(sources._discover(self.home, {}), ([], []))
        rows, issues = sources._discover(self.home, {"CODEX_HOME": "relative"})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "unavailable")
        self.assertIn("valid absolute location", issues[0])

    def test_remote_mount_is_blocked_before_accessing_it(self):
        remote = self.home / "remote"
        result = sources._probe(remote / "nested", {remote})
        self.assertEqual(result[0], "unavailable")
        self.assertIn("nonlocal", result[1])

    def test_symlink_is_not_traversed(self):
        original = self.directory("original/projects")
        link = self.home / ".claude"
        try:
            link.symlink_to(original.parent, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Symlink creation unavailable: {error}")
        rows, issues = sources._discover(self.home, {})
        self.assertEqual(rows[0]["status"], "unavailable")
        self.assertIn("redirected", issues[0])

    @unittest.skipUnless(os.name == "nt", "Uses Windows file attributes")
    def test_windows_placeholder_and_network_path_are_not_traversed(self):
        placeholder = self.home / ".codex"
        target = placeholder / "sessions"
        def attributes(path):
            if path == placeholder:
                return stat.FILE_ATTRIBUTE_DIRECTORY | 0x400000
            self.assertNotEqual(path, target)
            return stat.FILE_ATTRIBUTE_DIRECTORY

        with patch.object(sources, "_windows_attributes", side_effect=attributes) as probe:
            self.assertEqual(sources._probe(target, set())[0], "unavailable")
            calls = probe.call_count
            unc = Path(r"\\not-contacted\share\sessions")
            self.assertEqual(sources._probe(unc, set())[0], "unavailable")
            self.assertEqual(probe.call_count, calls)


if __name__ == "__main__":
    unittest.main()
