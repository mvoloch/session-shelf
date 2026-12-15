import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setup_peer


class SetupPeerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        (self.home / ".ssh").mkdir()
        self.config = self.home / ".ssh" / "config"

    def test_aliases_reads_only_literal_host_entries(self):
        self.config.write_text(
            """# comment
Include ~/.ssh/other-config
Host *.example.com ?
    HostName ignored.example.com
Host studio laptop !blocked *.internal
Host studio
""",
            encoding="utf-8",
        )
        with patch.object(setup_peer.Path, "home", return_value=self.home):
            self.assertEqual(setup_peer.aliases(), ["studio", "laptop"])

    def test_missing_or_unreadable_config_yields_empty_list(self):
        with patch.object(setup_peer.Path, "home", return_value=self.home):
            self.assertEqual(setup_peer.aliases(), [])

    def test_rejects_unsafe_path_non_regular_and_oversized_config(self):
        self.config.write_text("Host studio\n", encoding="utf-8")
        with (patch.object(setup_peer.Path, "home", return_value=self.home),
              patch.object(setup_peer.discovery, "safe", side_effect=ValueError("redirect"))):
            self.assertEqual(setup_peer.aliases(), [])

        self.config.unlink()
        self.config.mkdir()
        with patch.object(setup_peer.Path, "home", return_value=self.home):
            self.assertEqual(setup_peer.aliases(), [])

        self.config.rmdir()
        self.config.write_bytes(b"#" * (setup_peer._MAX_CONFIG_BYTES + 1))
        with patch.object(setup_peer.Path, "home", return_value=self.home):
            self.assertEqual(setup_peer.aliases(), [])

    def test_pair_revalidates_before_registering(self):
        self.config.write_text("Host studio\n", encoding="utf-8")
        with (patch.object(setup_peer.Path, "home", return_value=self.home),
              patch.object(setup_peer.jobs, "Jobs") as jobs_class):
            jobs_class.return_value.register.return_value = "device-123"
            self.assertEqual(setup_peer.pair("studio"), "device-123")
            jobs_class.return_value.register.assert_called_once_with("studio")

    def test_pair_rejects_unlisted_and_unsafe_values(self):
        self.config.write_text("Host studio *.example.com\n", encoding="utf-8")
        with (patch.object(setup_peer.Path, "home", return_value=self.home),
              patch.object(setup_peer.jobs, "Jobs") as jobs_class):
            for candidate in ("other", "*.example.com", "-oProxyCommand=bad", "../studio", ""):
                with self.subTest(candidate=candidate):
                    with self.assertRaises(ValueError):
                        setup_peer.pair(candidate)
            jobs_class.return_value.register.assert_not_called()

    def test_aliases_enforces_remote_alias_length_limit(self):
        too_long = "a" * 129
        self.config.write_text(f"Host {too_long} " + "b" * 128 + "\n", encoding="utf-8")
        with patch.object(setup_peer.Path, "home", return_value=self.home):
            self.assertEqual(setup_peer.aliases(), ["b" * 128])


if __name__ == "__main__":
    unittest.main()
