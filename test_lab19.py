import unittest
from unittest.mock import patch

import claude_sidebar
import lab19


class PracticeTests(unittest.TestCase):
    def test_archives_and_restores_even_with_claude_open(self):
        with patch.object(claude_sidebar, '_app_closed', return_value=False) as guard:
            self.assertEqual(lab19.practice(), dict(
                status='passed', eligible=1, protected=4, archived=1, restored=1,
            ))
            guard.assert_not_called()

    def test_reports_permission_error_without_paths(self):
        with patch.object(claude_sidebar, '_change', side_effect=PermissionError('private path')):
            self.assertEqual(lab19.practice(), dict(
                status='blocked', eligible=1, protected=4, archived=0, restored=0,
            ))

    def test_reports_an_unverified_archive_as_failed(self):
        with patch.object(claude_sidebar, '_change', return_value=None):
            self.assertEqual(lab19.practice(), dict(
                status='failed', eligible=1, protected=4, archived=0, restored=0,
            ))

    def test_only_the_generated_card_can_be_changed(self):
        with claude_sidebar._practice_sandbox(lab19.DAYS) as sandbox:
            profile, backup, blocked, originals, change = sandbox
            row, = claude_sidebar.scan(profile, lab19.DAYS, blocked)
            row['proof']['path'] = str(backup)
            with self.assertRaises(ValueError):
                change(row, True)
            self.assertFalse(backup.exists())
            for card, raw in originals.items():
                self.assertEqual(card.read_bytes(), raw)

    def test_rejects_changed_fixture_bytes_and_cleans_up(self):
        with claude_sidebar._practice_sandbox(lab19.DAYS) as sandbox:
            profile, backup, blocked, originals, change = sandbox
            row, = claude_sidebar.scan(profile, lab19.DAYS, blocked)
            eligible, pinned, *_ = originals
            pinned.write_bytes(originals[pinned] + b' ')
            with self.assertRaises(PermissionError):
                change(row, True)
            self.assertFalse(backup.exists())
            self.assertEqual(eligible.read_bytes(), originals[eligible])
        self.assertFalse(profile.parent.exists())


if __name__ == '__main__':
    unittest.main()
