import unittest

import handoff


class HandoffTests(unittest.TestCase):
    def test_includes_selected_metadata_and_user_notes_only(self):
        result = handoff.draft({
            "title": "Quarterly plan", "project": "Garden", "source": "Codex",
            "id": "private-id", "path": "C:/private/file", "last": "old transcript",
        }, "Decided to compare two options", "Ask the team which constraint matters")
        self.assertIn("Title: Quarterly plan", result)
        self.assertIn("Project: Garden", result)
        self.assertIn("Source: Codex", result)
        self.assertIn("Summary: Decided to compare two options", result)
        self.assertIn("Next step: Ask the team which constraint matters", result)
        for excluded in ("private-id", "C:/private/file", "old transcript"):
            self.assertNotIn(excluded, result)
        self.assertIn("Reference notes", result)

    def test_strips_control_and_bidi_characters(self):
        result = handoff.draft({"title": "Plan\u202eX\x00", "project": "P", "source": "S"},
                               "A\u2066B\nC", "Continue\tcarefully")
        self.assertNotIn("\u202e", result)
        self.assertNotIn("\u2066", result)
        self.assertNotIn("\x00", result)
        self.assertIn("Title: PlanX", result)
        self.assertIn("Summary: AB C", result)
        self.assertIn("Next step: Continue carefully", result)

    def test_rejects_obvious_credentials_in_user_text_or_metadata(self):
        for summary in ("api_key=abc123", "Bearer abcdefghijk", "AKIA1234567890ABCDEF",
                        "-----BEGIN PRIVATE KEY-----"):
            with self.subTest(summary=summary), self.assertRaises(ValueError):
                handoff.draft({"title": "T", "project": "P", "source": "S"}, summary, "Next")
        with self.assertRaises(ValueError):
            handoff.draft({"title": "password: secretvalue", "project": "P", "source": "S"}, "", "")

    def test_caps_fields_and_handles_missing_values(self):
        result = handoff.draft({"title": "t" * 500}, "s" * 5000, "n" * 5000)
        self.assertLessEqual(len(result.splitlines()[1].removeprefix("Title: ")), handoff.MAX_LABEL)
        self.assertLessEqual(len(result.splitlines()[4].removeprefix("Summary: ")), handoff.MAX_SUMMARY)
        self.assertLessEqual(len(result.splitlines()[5].removeprefix("Next step: ")), handoff.MAX_NEXT_STEP)
        self.assertIn("Project: (unspecified)", result)
        self.assertIn("Source: (unspecified)", result)

    def test_rejects_non_dict_row(self):
        with self.assertRaises(TypeError):
            handoff.draft([], "summary", "next")


if __name__ == "__main__":
    unittest.main()
