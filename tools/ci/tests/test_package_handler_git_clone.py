import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packager.package_handler import PackageHandler


def git(repo_path, *args):
    return subprocess.run(
        ["git", "-C", str(repo_path), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


class PackageHandlerGitCloneTest(unittest.TestCase):
    def test_git_clone_checks_out_pinned_commit_on_fresh_and_cached_clone(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            origin = root / "origin"
            origin.mkdir()
            git(origin, "init", "-b", "master")

            (origin / "version.txt").write_text("one\n")
            git(origin, "add", "version.txt")
            git(origin, "commit", "-m", "one")
            first_commit = git(origin, "rev-parse", "HEAD")

            (origin / "version.txt").write_text("two\n")
            git(origin, "add", "version.txt")
            git(origin, "commit", "-m", "two")
            second_commit = git(origin, "rev-parse", "HEAD")

            (origin / "version.txt").write_text("three\n")
            git(origin, "add", "version.txt")
            git(origin, "commit", "-m", "three")

            clone_path = root / "clone"
            handler = PackageHandler()

            self.assertTrue(handler.git_clone(str(origin), "master", str(clone_path), git_commit=first_commit))
            self.assertEqual(git(clone_path, "rev-parse", "HEAD"), first_commit)
            self.assertEqual((clone_path / "version.txt").read_text(), "one\n")

            self.assertTrue(
                handler.git_clone(
                    str(origin), "master", str(clone_path), force_update=True, git_commit=second_commit
                )
            )
            self.assertEqual(git(clone_path, "rev-parse", "HEAD"), second_commit)
            self.assertEqual((clone_path / "version.txt").read_text(), "two\n")


if __name__ == "__main__":
    unittest.main()
