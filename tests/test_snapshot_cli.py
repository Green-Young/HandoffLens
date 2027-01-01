"""Real synthetic Git worktree comparison and privacy regression tests."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import handofflens as hl


class SnapshotCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="fake-private-path-")
        self.addCleanup(self.tmp.cleanup)
        self.parent = Path(self.tmp.name).resolve()
        self.repo = self.parent / "fake-private-folder"
        self.repo.mkdir()
        self.git(self.repo, "init", "-q")
        self.git(self.repo, "config", "user.name", "Synthetic")
        self.git(self.repo, "config", "user.email", "synthetic@example.invalid")
        self.fname = "fake-private-filename.txt"
        (self.repo / self.fname).write_text("sample")
        self.git(self.repo, "add", ".")
        self.git(self.repo, "commit", "-qm", "synthetic")
        self.wt = self.parent / "fake-private-worktree"
        self.git(self.repo, "worktree", "add", "-qb", "fake-private-branch", str(self.wt))

    def git(self, repo, *args):
        return subprocess.check_output(["git", "-C", str(repo), *args],
                                       stderr=subprocess.PIPE).decode().strip()

    def invoke(self, *args, code=0):
        p = subprocess.run([sys.executable, str(ROOT / "handofflens.py"), "snapshot",
                            *map(str, args)], capture_output=True, text=True, timeout=20)
        self.assertEqual(p.returncode, code, p.stderr)
        for marker in ("fake-private-", str(self.parent)):
            self.assertNotIn(marker, p.stdout + p.stderr)
        if code == 2:
            self.assertEqual(p.stdout, "")
            return p.stderr
        self.assertEqual(p.stderr, "")
        return json.loads(p.stdout)

    def test_one_clean_worktree(self):
        r = self.invoke("--repo", self.repo)
        self.assertEqual(r["kind"], "git_snapshot_observation")
        self.assertEqual(len(r["observations"]), 1)
        self.assertEqual(r["observations"][0], {
            "selection": 1, "commit": self.git(self.repo, "rev-parse", "HEAD"),
            "tree": self.git(self.repo, "rev-parse", "HEAD^{tree}"),
            "clean": True, "expected_commit_matches": None, "expected_tree_matches": None})
        self.assertNotIn("receipt", r.keys())

    def test_two_same_clean_worktrees(self):
        r = self.invoke("--repo", self.wt, "--repo", self.repo)
        self.assertTrue(r["all_same_commit"])
        self.assertTrue(r["all_same_tree"])
        self.assertEqual([x["selection"] for x in r["observations"]], [1, 2])

    def test_diverged_worktrees(self):
        (self.wt / self.fname).write_text("change")
        self.git(self.wt, "commit", "-qam", "second")
        r = self.invoke("--repo", self.repo, "--repo", self.wt, code=1)
        self.assertFalse(r["all_same_commit"])
        self.assertFalse(r["all_same_tree"])
        self.assertFalse(r["all_clean_and_aligned"])

    def test_same_tree_different_commit(self):
        self.git(self.wt, "commit", "--allow-empty", "-qm", "second empty")
        r = self.invoke("--repo", self.repo, "--repo", self.wt, code=1)
        self.assertFalse(r["all_same_commit"])
        self.assertTrue(r["all_same_tree"])

    def test_dirty_and_untracked(self):
        (self.wt / self.fname).write_text("dirty")
        r = self.invoke("--repo", self.wt, code=1)
        self.assertFalse(r["observations"][0]["clean"])
        self.git(self.wt, "checkout", "--", self.fname)
        (self.wt / "untracked").write_text("not tracked")
        self.assertFalse(self.invoke("--repo", self.wt, code=1)["observations"][0]["clean"])

    def test_expected_matches_and_mismatch(self):
        commit, tree = [self.git(self.repo, "rev-parse", x) for x in ("HEAD", "HEAD^{tree}")]
        r = self.invoke("--repo", self.repo, "--expected-commit", commit.upper(),
                        "--expected-tree", tree)
        self.assertTrue(r["observations"][0]["expected_commit_matches"])
        self.assertTrue(r["observations"][0]["expected_tree_matches"])
        r = self.invoke("--repo", self.repo, "--expected-tree", "0"*len(tree), code=1)
        self.assertFalse(r["observations"][0]["expected_tree_matches"])
        self.assertIsNone(r["observations"][0]["expected_commit_matches"])

    def test_invalid_expectation_and_duplicate_root(self):
        self.invoke("--repo", self.repo, "--expected-commit", "fake-private-invalid", code=2)
        self.invoke("--repo", self.repo, "--expected-commit", "0"*40,
                    "--expected-tree", "0"*64, code=2)
        self.invoke("--repo", self.repo, "--repo", self.repo / ".", code=2)

    def test_failed_second_selection_no_partial_stdout(self):
        self.invoke("--repo", self.repo, "--repo", self.parent / "missing", code=2)

    def test_hidden_index_and_only_selected_worktree(self):
        self.git(self.wt, "update-index", "--assume-unchanged", self.fname)
        self.invoke("--repo", self.repo)  # never probes the unselected dirty worktree
        self.invoke("--repo", self.wt, code=2)

    def test_skip_worktree(self):
        self.git(self.wt, "update-index", "--skip-worktree", self.fname)
        self.invoke("--repo", self.wt, code=2)

    def test_unstable_observation_is_rejected(self):
        args = hl.parser().parse_args(["snapshot", "--repo", str(self.repo)])
        with mock.patch.object(hl, "snapshot", side_effect=[("a"*40, "b"*40, True),
                                                             ("c"*40, "b"*40, True)]):
            with self.assertRaisesRegex(hl.InputError, "changed"):
                hl.snapshot_command(args)

    def test_no_index_or_worktree_mutation(self):
        before = (self.repo / ".git/index").read_bytes()
        self.invoke("--repo", self.repo)
        self.assertEqual(before, (self.repo / ".git/index").read_bytes())
        self.assertEqual((self.repo / self.fname).read_text(), "sample")

    def test_too_many_explicit_paths(self):
        self.invoke(*(["--repo", self.repo] * 17), code=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
