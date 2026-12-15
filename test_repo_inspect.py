import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from repo_inspect import inspect


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)


class RepoInspect(unittest.TestCase):
    def setUp(self):
        if not shutil.which("git"):
            self.skipTest("Git unavailable")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def repo(self, name):
        path = self.root / name
        path.mkdir()
        git(path, "init", "-q")
        git(path, "config", "user.name", "Synthetic")
        git(path, "config", "user.email", "synthetic@example.invalid")
        (path / "tracked.txt").write_text("fixture\n", encoding="utf8")
        git(path, "add", "tracked.txt")
        git(path, "commit", "-qm", "fixture")
        return path

    def test_root_and_immediate_repositories_only(self):
        rootrepo = self.root
        git(rootrepo, "init", "-q")
        git(rootrepo, "config", "user.name", "Synthetic")
        git(rootrepo, "config", "user.email", "synthetic@example.invalid")
        (rootrepo / "tracked.txt").write_text("fixture\n", encoding="utf8")
        git(rootrepo, "add", "tracked.txt")
        git(rootrepo, "commit", "-qm", "fixture")
        child = self.repo("child")
        nested = child / "nested"
        nested.mkdir()
        git(nested, "init", "-q")
        plain = rootrepo / "plain-child"
        plain.mkdir()
        deep = plain / "deep-repo"
        deep.mkdir()
        git(deep, "init", "-q")
        rows = inspect(rootrepo)
        self.assertEqual({Path(row["path"]).name for row in rows}, {rootrepo.name, "child"})
        self.assertTrue(all(row["dirty"] is None for row in rows))
        self.assertTrue(all(row["worktrees"] == 1 for row in rows))

    def test_dirty_changes_are_protected(self):
        path = self.repo("dirty")
        (path / "tracked.txt").write_text("modified\n", encoding="utf8")
        row = inspect(path, trusted=True)[0]
        self.assertTrue(row["dirty"])
        self.assertIn("preserve", row["reason"])

    def test_origin_identity_hash_hides_credentials(self):
        path = self.repo("origin")
        git(path, "remote", "add", "origin", "https://user:secret@example.invalid/team/repo.git?token=hidden")
        row = inspect(path)[0]
        self.assertNotIn("secret", str(row))
        self.assertNotIn("hidden", str(row))
        self.assertEqual(len(row["identity"]), 64)

    def test_non_repo_and_relative_root_are_empty(self):
        self.assertEqual(inspect(self.root), [])
        self.assertEqual(inspect(Path(".")), [])

    def test_symlink_selected_root_is_rejected(self):
        target = self.repo("target")
        link = self.root / "linked"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("Symlink creation unavailable")
        self.assertEqual(inspect(link), [])

    def test_symlink_child_is_not_inspected(self):
        parent = self.repo("parent")
        target = self.repo("target")
        link = parent / "linked"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("Symlink creation unavailable")
        self.assertEqual({Path(row["path"]).name for row in inspect(parent)}, {"parent"})

    def test_ignored_child_detected(self):
        parent = self.repo("parent")
        child = parent / "child"
        child.mkdir()
        git(child, "init", "-q")
        (parent / ".gitignore").write_text("child/\n", encoding="utf8")
        git(parent, "add", ".gitignore")
        git(parent, "commit", "-qm", "ignore child")
        rows = inspect(parent)
        by_name = {Path(row["path"]).name: row for row in rows}
        self.assertTrue(by_name["child"]["ignored"])


if __name__ == "__main__":
    unittest.main()
