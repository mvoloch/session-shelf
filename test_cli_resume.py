import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cli_resume


@unittest.skipUnless(os.name == "nt", "Windows native resume")
class ResumeTests(unittest.TestCase):
    ident = "c4864a27-8e77-454d-9d2b-cedcec1cb2ac"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        mock_home = patch("cli_resume.Path.home", return_value=self.home)
        mock_home.start()
        self.addCleanup(mock_home.stop)
        self.cwd = self.home / "Example Project"
        self.cwd.mkdir()
        self.bin = self.home / ".local" / "bin"
        self.bin.mkdir(parents=True)

    def transcript(self, family="Codex", origin=None, cwd=None):
        cwd = self.cwd if cwd is None else cwd
        if family == "Codex":
            root = self.home / ".codex" / "sessions"
            path = root / "2026" / "12" / "15" / f"rollout-2026-12-15T09-00-00-{self.ident}.jsonl"
            record = {"type": "session_meta", "payload": {
                "id": self.ident, "cwd": str(cwd), "source": "cli",
                "originator": "codex-tui" if origin is None else origin,
            }}
        else:
            root = self.home / ".claude-enterprise" / "projects"
            normalized = re.sub(r"[^A-Za-z0-9]", "-", str(self.cwd))
            path = root / normalized / f"{self.ident}.jsonl"
            record = {"type": "user", "sessionId": self.ident, "cwd": str(cwd),
                      "entrypoint": "cli" if origin is None else origin}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record) + "\n", encoding="utf-8")
        executable = self.bin / f"{family.lower()}.exe"
        if not executable.exists():
            executable.touch()
        return root, path, executable

    @patch("cli_resume.subprocess.Popen")
    @patch("cli_resume.subprocess.run")
    def test_native_plans_probe_help_and_bind_profile(self, run, popen):
        for family, flag, var, help_text in (
            ("Claude", "--resume", "CLAUDE_CONFIG_DIR", "--resume [value] Resume by session ID"),
            ("Codex", "resume", "CODEX_HOME", "Usage: codex resume [OPTIONS] UUID"),
        ):
            with self.subTest(family=family):
                root, path, exe = self.transcript(family)
                run.return_value = subprocess.CompletedProcess([], 0, help_text)
                result = cli_resume.plan(family, root, path, self.ident)
                self.assertEqual(dict(result), {"exe": str(exe), "argv": [str(exe), flag, self.ident],
                                                "cwd": str(self.cwd), "config": str(root.parent)})
                help_argv = [str(exe), "--help"] if family == "Claude" else [str(exe), "resume", "--help"]
                self.assertEqual(run.call_args.args[0], help_argv)
                self.assertFalse(run.call_args.kwargs["shell"])
                cli_resume.launch(result)
                self.assertEqual(popen.call_args.args[0], [str(exe), flag, self.ident])
                self.assertEqual(popen.call_args.kwargs["env"][var], str(root.parent))
                self.assertEqual(popen.call_args.kwargs["cwd"], str(self.cwd))
                self.assertEqual(popen.call_args.kwargs["creationflags"], subprocess.CREATE_NEW_CONSOLE)
                self.assertFalse(popen.call_args.kwargs["shell"])

    @patch("cli_resume.subprocess.run")
    def test_rejects_other_products_and_missing_cwd(self, run):
        for family, origin in (("Codex", "T3 Code"), ("Codex", "Codex Desktop"),
                               ("Claude", "t3-code"), ("Claude", "claude-desktop")):
            with self.subTest(family=family, origin=origin):
                root, path, _ = self.transcript(family, origin)
                with self.assertRaises(ValueError):
                    cli_resume.plan(family, root, path, self.ident)
        root, path, _ = self.transcript(cwd="")
        with self.assertRaises(ValueError):
            cli_resume.plan("Codex", root, path, self.ident)
        run.assert_not_called()

    @patch("cli_resume.subprocess.run")
    def test_rejects_duplicate_and_outside_source(self, run):
        root, path, _ = self.transcript()
        with self.assertRaises(ValueError):
            cli_resume.plan("Codex", root, self.home / path.name, self.ident)
        archive = root.parent / "archived_sessions"
        archive.mkdir()
        (archive / path.name).write_bytes(path.read_bytes())
        with self.assertRaisesRegex(ValueError, "mais de um arquivo"):
            cli_resume.plan("Codex", root, path, self.ident)
        run.assert_not_called()

    @patch("cli_resume.subprocess.run")
    def test_rejects_hardlink_and_wrong_identifier(self, run):
        root, path, _ = self.transcript()
        with self.assertRaises(ValueError):
            cli_resume.plan("Codex", root, path, "c36a66ef-40cf-4fd4-9dbf-46fa0c6136cc")
        os.link(path, self.home / "second-link.jsonl")
        with self.assertRaises(ValueError):
            cli_resume.plan("Codex", root, path, self.ident)
        run.assert_not_called()

    @patch("cli_resume.subprocess.Popen")
    @patch("cli_resume.subprocess.run")
    def test_launch_revalidates_source_and_rejects_serialized_plan(self, run, popen):
        root, path, exe = self.transcript()
        run.return_value = subprocess.CompletedProcess([], 0, "Usage: codex resume [OPTIONS] UUID")
        result = cli_resume.plan("Codex", root, path, self.ident)
        with self.assertRaises(ValueError):
            cli_resume.launch(dict(result))
        exe.write_bytes(b"changed executable")
        with self.assertRaises(ValueError):
            cli_resume.launch(result)
        self.transcript(origin="T3 Code")
        with self.assertRaises(ValueError):
            cli_resume.launch(result)
        popen.assert_not_called()

    @patch("cli_resume.subprocess.run")
    def test_help_must_confirm_resume_by_uuid(self, run):
        root, path, _ = self.transcript()
        run.return_value = subprocess.CompletedProcess([], 0, "Usage: codex resume --last")
        with self.assertRaises(ValueError):
            cli_resume.plan("Codex", root, path, self.ident)


if __name__ == "__main__":
    unittest.main()
