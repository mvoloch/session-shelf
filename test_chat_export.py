import json
import tempfile
import unittest
from pathlib import Path

import chat_export


def conversation(ident="c1"):
    return {
        "id": ident, "title": "Synthetic chat", "create_time": 1700000000,
        "is_archived": True, "current_node": "a2",
        "mapping": {
            "root": {"id": "root", "parent": None, "children": ["u1"], "message": None},
            "u1": {"id": "u1", "parent": "root", "children": ["a1", "a2"],
                   "message": {"author": {"role": "user"}, "content": {"parts": ["Question"]}}},
            "a1": {"id": "a1", "parent": "u1", "children": [],
                   "message": {"author": {"role": "assistant"}, "content": {"parts": ["Old branch"]}}},
            "a2": {"id": "a2", "parent": "u1", "children": [],
                   "message": {"author": {"role": "assistant"}, "content": {"parts": ["Answer", {"image": "ignored"}]}}},
        },
    }


class ChatExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "conversations.json"

    def save(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def test_records_and_current_branch_plain_text(self):
        self.save([conversation()])
        row, = chat_export.records(self.path)
        self.assertEqual(row, {
            "source": "ChatGPT export", "id": "c1",
            "date": "2023-11-14T22:13:20+00:00", "title": "Synthetic chat",
            "project": "Unassigned", "last": "Answer", "archived": True,
        })
        self.assertEqual(chat_export.read(self.path, "c1"), "Question\n\nAnswer")

    def test_duplicate_ids_and_cycles_rejected(self):
        self.save([conversation(), conversation()])
        with self.assertRaises(ValueError):
            chat_export.records(self.path)
        item = conversation()
        item["mapping"]["root"]["parent"] = "a2"
        self.save([item])
        with self.assertRaises(ValueError):
            chat_export.records(self.path)

    def test_bad_json_shape_and_missing_id_rejected(self):
        for value in ({}, [{"id": "c"}], [conversation(), {"id": "c1"}]):
            self.save(value)
            with self.assertRaises(ValueError):
                chat_export.records(self.path)

    def test_symlink_rejected(self):
        target = Path(self.tmp.name) / "target.json"
        target.write_text("[]", encoding="utf-8")
        link = Path(self.tmp.name) / "link.json"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            chat_export.records(link)

    def test_output_cap(self):
        item = conversation()
        item["mapping"]["a2"]["message"]["content"]["parts"] = ["x" * (chat_export.MAX_TEXT + 50)]
        self.save([item])
        self.assertEqual(len(chat_export.read(self.path, "c1")), chat_export.MAX_TEXT)


if __name__ == "__main__":
    unittest.main()
