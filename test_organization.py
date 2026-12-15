import unittest
from datetime import datetime, timezone

from organization import archive_candidates, suggest


class Organization(unittest.TestCase):
    def test_unique_title_suggestion(self):
        rows = [{"uid": 7, "project": "Unassigned", "title": "Fix Atlas release"}]
        self.assertEqual(suggest(rows, [{"name": "Atlas", "path": "/work/atlas"}], 0),
                         [{"uid": 7, "project": "Atlas",
                           "reason": "Project name appears in conversation title",
                           "confidence": "low"}])

    def test_same_name_profiles_are_ambiguous(self):
        rows = [{"uid": 2, "project": "Unassigned", "title": "Atlas report"}]
        folders = [{"name": "Atlas", "path": "/a", "profile": "work"},
                   {"name": "Atlas", "path": "/b", "profile": "personal"}]
        self.assertEqual(suggest(rows, folders, 0), [])

    def test_matching_path_disambiguates_duplicate_name(self):
        rows = [{"uid": 3, "project": "Unassigned", "title": "Anything",
                 "cwd": "/b", "profile": "personal"}]
        folders = [{"name": "Atlas", "path": "/a", "profile": "work"},
                   {"name": "Atlas", "path": "/b", "profile": "personal"}]
        found = suggest(rows, folders, 0)
        self.assertEqual([(x["project"], x["confidence"]) for x in found], [("Atlas", "high")])

    def test_does_not_leak_title_or_message_content_in_reason(self):
        secret = "PRIVATE-NEVER-COPY"
        result = suggest([{"project": "Unassigned", "title": secret}], [], 0)
        self.assertEqual(result, [])

    def test_assigned_or_automated_rows_not_suggested(self):
        rows = [{"project": "Existing", "title": "Atlas"},
                {"project": "Unassigned", "title": "Atlas", "auto": True}]
        self.assertEqual(suggest(rows, [{"name": "Atlas"}], 0), [])

    def test_archival_requires_strictly_more_than_168_hours(self):
        now = 2_000_000_000
        exact = now - 168 * 3600
        old = exact - 1
        rows = [{"uid": 1, "last_activity": exact}, {"uid": 2, "last_activity": old}]
        self.assertEqual(archive_candidates(rows, now), [2])

    def test_archive_conservative_exclusions_and_invalid_times(self):
        now = 2_000_000_000
        old = now - 169 * 3600
        rows = [{"uid": 1, "last_activity": old, "pinned": True},
                {"uid": 2, "last_activity": old, "running": True},
                {"uid": 3, "last_activity": old, "conflict": True},
                {"uid": 4, "last_activity": old, "pending": True},
                {"uid": 5, "last_activity": "not a date"},
                {"uid": 6, "last_activity": "2020-01-01T00:00:00"},
                {"uid": 7}]
        self.assertEqual(archive_candidates(rows, now), [])

    def test_iso_timestamp(self):
        old = datetime(2020, 1, 1, tzinfo=timezone.utc).isoformat()
        self.assertEqual(archive_candidates([{"uid": 11, "last_active": old}], 2_000_000_000), [11])


if __name__ == "__main__":
    unittest.main()
