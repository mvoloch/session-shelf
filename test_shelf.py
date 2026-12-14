import json
from pathlib import Path
import unittest

from shelf import fold, identity, select


class ShelfTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).with_name("example.jsonl")
        self.rows = [json.loads(line) for line in path.read_text("utf8").splitlines()]

    def test_latest(self):
        self.assertEqual(list(select(self.rows, True)), [self.rows[0], self.rows[3]])

    def test_import(self):
        self.assertEqual(list(select(self.rows)), [self.rows[0], *self.rows[2:]])

    def test_distinct_providers(self):
        self.assertNotEqual(identity("Claude", "demo"), identity("Codex", "demo"))

    def test_accent(self):
        self.assertEqual(fold("IRRIGAÇÃO"), "irrigacao")

    def test_same_title_is_not_identity(self):
        a = self.rows[0]
        self.assertEqual(len(list(select([a, dict(a, id="demo")]))), 2)

    def test_empty(self):
        self.assertEqual(list(select([], True)), [])


    def test_native(self):
        from tempfile import TemporaryDirectory
        from native import preview
        with TemporaryDirectory() as folder:
            path = Path(folder) / "synthetic.jsonl"
            path.write_text(json.dumps(dict(type="user", sessionId="abc", cwd="/tmp/Garden",
                                            message=dict(content="Seeds"))), encoding="utf8")
            self.assertEqual(preview(path)["title"], "Seeds")
            path.write_text(json.dumps(dict(type="session_meta", payload=dict(id="def", cwd="/tmp/Garden")))
                            + "\n" + json.dumps(dict(type="response_item", payload=dict(role="user",
                                content=[dict(type="input_text", text="Plants")]))), encoding="utf8")
            self.assertEqual(preview(path)["title"], "Plants")
            self.assertEqual(preview(path)["project"], "Garden")
            path.write_text("{}", encoding="utf8")
            with self.assertRaises(ValueError):
                preview(path)
