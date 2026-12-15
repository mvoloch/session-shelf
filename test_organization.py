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

    def test_workspace_path_precedes_title_and_normalizes_windows_spelling(self):
        rows = [{"project": "Unassigned", "title": "Fix Orion release", "profile": "Work",
                 "workspacePath": "C:/Projects/ATLAS/", "cwd": r"c:\projects\atlas",
                 "path": r"C:\Transcripts\session.jsonl"}]
        folders = [{"name": "Atlas", "path": r"c:\Projects\Atlas"},
                   {"name": "Orion", "path": r"C:\Projects\Orion"}]
        self.assertEqual(suggest(rows, folders, 0), [{"uid": 0, "project": "Atlas",
                         "reason": "Project path matches folder metadata", "confidence": "high"}])

    def test_uncertain_explicit_paths_do_not_fall_back_to_title(self):
        folder = {"name": "Atlas", "path": "/work/Atlas"}
        for paths in ({"workspacePath": "/work/atlas"}, {"workspacePath": "/work/Atlas/src"},
                      {"workspacePath": "/work/../work/Atlas"}, {"workspacePath": "work/Atlas"},
                      {"workspacePath": "/work/Atlas", "cwd": "/work/Orion"}):
            with self.subTest(paths=paths):
                self.assertEqual(suggest([{"title": "Fix Atlas", **paths}], [folder], 0), [])

    def test_exact_path_does_not_cross_profile_boundaries(self):
        folders = [{"name": "Atlas", "path": "/work/atlas", "profile": "Work"},
                   {"name": "Orion", "path": "/personal/orion", "profile": "Personal"}]
        rows = [{"title": "Fix Orion", "workspacePath": "/work/atlas", "profile": "Personal"},
                {"title": "Fix Atlas", "workspacePath": "/work/atlas"}, {"title": "Fix Atlas"}]
        self.assertEqual(suggest(rows, folders, 0), [])

    def test_multiple_projects_at_exact_path_are_ambiguous(self):
        rows = [{"title": "Fix Atlas", "workspacePath": "/work/atlas"}]
        folders = [{"name": "Atlas", "path": "/work/atlas"},
                   {"name": "Orion", "path": "/work/atlas/"}]
        self.assertEqual(suggest(rows, folders, 0), [])

    def test_excludes_archived_and_active_rows(self):
        folders = [{"name": "Atlas", "path": "/work/atlas"}]
        for flag in ("hidden", "mirror", "auto", "conflict", "ambiguous", "archived", "shelved",
                     "live", "running", "pending", "dependent", "dependency"):
            with self.subTest(flag=flag):
                self.assertEqual(suggest([{"workspacePath": "/work/atlas", flag: True}], folders, 0), [])
        self.assertEqual(suggest([{"workspacePath": "/work/atlas"}],
                                 [{**folders[0], "category": "Archive"}], 0), [])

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
