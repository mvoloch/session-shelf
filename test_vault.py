import os
import secrets
import tempfile
import unittest
from pathlib import Path
from vault import Vault


class Recovery(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("SHELF_RESTIC"),"Set SHELF_RESTIC to an absolute restic executable")
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp).resolve()
            repo = d/'vault'
            repo.mkdir()
            f = d/'source.jsonl'
            f.write_bytes(b'{"title":"demo"}\n')
            v = Vault(os.environ['SHELF_RESTIC'], repo, secrets.token_hex(20))
            sid = v.save(f)
            self.assertEqual(v.entries()[0][1],sid)
            out = v.restore(sid,d)
            self.assertEqual(f.read_bytes(),out.read_bytes())
            self.assertNotEqual(f,out)
            with self.assertRaises(ValueError):
                v.restore(sid,repo)
            with self.assertRaises(ValueError):
                v.read('../file')
            with self.assertRaises(RuntimeError):
                Vault(v.exe,repo,'wrong').read(sid)
