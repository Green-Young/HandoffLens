"""Independent synthetic temporary Git repositories; no network or real credentials."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).with_name("handofflens.py")


class CLIIntegration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hl-cli-test-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "sample.txt").write_text("original\n", encoding="utf-8")
        self.git("add", ".")
        self.git("-c", "user.name=Synthetic Test", "-c", "user.email=example@example.invalid",
                 "commit", "-qm", "synthetic")
        self.receipt = self.base / "receipt.json"
        self.log = self.base / "output.log"

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args],
                                       stderr=subprocess.STDOUT).decode().strip()

    def cli(self, *args, code=0):
        p = subprocess.run([sys.executable, str(CLI), *map(str, args)], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=15)
        self.assertEqual(p.returncode, code, (p.stdout, p.stderr))
        return p

    def run_check(self, command="print('ok')", extras=(), code=0, log=False, check="unit"):
        args = ["run", "--repo", self.repo, "--task", "T-1", "--agent", "synthetic",
                "--check", check, "--out", self.receipt]
        if log:
            args.extend(["--log", self.log])
        self.cli(*args, *extras, "--", sys.executable, "-c", command, code=code)
        if code != 2 and self.receipt.exists():
            return json.loads(self.receipt.read_text(encoding="utf-8"))
        return None

    def test_clean_success_receipt_and_verify(self):
        r = self.run_check(log=True)
        c = r["checks"][0]
        self.assertEqual(r["commit"], self.git("rev-parse", "HEAD"))
        self.assertEqual(r["tree"], self.git("rev-parse", "HEAD^{tree}"))
        self.assertTrue(r["repo_unchanged"])
        self.assertTrue(c["output_complete"])
        self.assertEqual(c["log_sha256"], hashlib.sha256(self.log.read_bytes()).hexdigest())
        self.assertEqual(c["output_bytes"], self.log.stat().st_size)
        self.assertEqual(c["exit_code"], 0)
        p = self.cli("verify", "--repo", self.repo, "--receipt", self.receipt, "--log", self.log)
        self.assertIn("HASH MATCH", p.stdout)
        self.assertIn("can be forged", p.stdout)

    def test_unselected_log_explicitly_not_checked(self):
        self.run_check()
        p = self.cli("verify", "--repo", self.repo, "--receipt", self.receipt)
        self.assertIn("NOT CHECKED", p.stdout)

    def test_default_does_not_record_raw_args_or_output(self):
        marker = "synthetic-private-arg-marker"
        r = self.run_check(f"print({marker!r})")
        s = self.receipt.read_text(encoding="utf-8")
        self.assertNotIn(marker, s)
        self.assertNotIn(str(self.repo), s)
        self.assertTrue(r["checks"][0]["argv_redacted"])
        self.assertTrue(r["checks"][0]["argv_sha256"])

    def test_raw_argv_explicit_opt_in(self):
        r = self.run_check("print('synthetic-only')", extras=("--record-argv",))
        self.assertFalse(r["checks"][0]["argv_redacted"])
        self.assertEqual(r["checks"][0]["argv"][-1], "print('synthetic-only')")
        self.cli("verify", "--repo", self.repo, "--receipt", self.receipt)

    def test_literal_shell_characters(self):
        script = "import sys; assert sys.argv[1]=='literal;echo not-a-shell && < >'"
        self.cli("run", "--repo", self.repo, "--task", "T-1", "--agent", "synthetic",
                 "--check", "unit", "--out", self.receipt,
                 "--", sys.executable, "-c", script, "literal;echo not-a-shell && < >")
        self.assertEqual(json.loads(self.receipt.read_text())["checks"][0]["exit_code"], 0)

    def test_nonzero_command_receipt(self):
        r = self.run_check("raise SystemExit(7)", code=1)
        self.assertEqual(r["checks"][0]["exit_code"], 7)
        self.assertTrue(r["repo_unchanged"])
        self.assertTrue(r["checks"][0]["output_complete"])
        self.cli("verify", "--repo", self.repo, "--receipt", self.receipt, code=1)

    def test_timeout_fails(self):
        r = self.run_check("import time; time.sleep(5)", extras=("--timeout", "0.2"), code=1)
        self.assertEqual(r["command_status"], "timeout")
        self.assertEqual(r["checks"][0]["exit_code"], 124)
        self.assertFalse(r["checks"][0]["output_complete"])

    def test_output_capture_limit(self):
        r = self.run_check("print('a'*50000,end='')", extras=("--max-log-bytes", "100"), code=1, log=True)
        self.assertEqual(r["command_status"], "output_limit")
        self.assertEqual(r["checks"][0]["output_bytes"], 100)
        self.assertEqual(self.log.stat().st_size, 100)
        self.assertEqual(r["checks"][0]["log_sha256"], hashlib.sha256(self.log.read_bytes()).hexdigest())

    def test_assume_unchanged_refused_even_when_status_clean(self):
        self.git("update-index", "--assume-unchanged", "sample.txt")
        (self.repo / "sample.txt").write_text("hidden change")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.run_check("from pathlib import Path; Path('must-not-run').touch()", code=2)
        self.assertFalse(self.receipt.exists())
        self.assertFalse((self.repo / "must-not-run").exists())

    def test_skip_worktree_refused(self):
        self.git("update-index", "--skip-worktree", "sample.txt")
        self.run_check(code=2)
        self.assertFalse(self.receipt.exists())

    def test_replace_ref_refused(self):
        old = self.git("rev-parse", "HEAD")
        (self.repo / "new.txt").write_text("other tree")
        self.git("add", ".")
        self.git("-c", "user.name=Synthetic Test", "-c", "user.email=example@example.invalid",
                 "commit", "-qm", "other commit")
        self.git("replace", old, self.git("rev-parse", "HEAD"))
        self.run_check(code=2)
        self.assertFalse(self.receipt.exists())

    def test_dirty_pre_refused_without_launch(self):
        (self.repo / "dirty").write_text("untracked")
        self.run_check("from pathlib import Path; Path('should-not-exist').touch()", code=2)
        self.assertFalse(self.receipt.exists())
        self.assertFalse((self.repo / "should-not-exist").exists())

    def test_dirty_post_marked_unverified_even_on_exit_zero(self):
        r = self.run_check("from pathlib import Path; Path('sample.txt').write_text('changed')", code=1)
        self.assertEqual(r["checks"][0]["exit_code"], 0)
        self.assertFalse(r["repo_unchanged"])
        self.cli("verify", "--repo", self.repo, "--receipt", self.receipt, code=1)

    def test_stale_commit_and_tree(self):
        self.run_check()
        (self.repo / "new.txt").write_text("new")
        self.git("add", ".")
        self.git("-c", "user.name=Synthetic Test", "-c", "user.email=example@example.invalid",
                 "commit", "-qm", "new commit")
        p = self.cli("verify", "--repo", self.repo, "--receipt", self.receipt, code=1)
        self.assertIn("MISMATCH", p.stdout)

    def test_tampered_log(self):
        self.run_check(log=True)
        self.log.write_bytes(b"tampered")
        p = self.cli("verify", "--repo", self.repo, "--receipt", self.receipt,
                     "--log", self.log, code=1)
        self.assertIn("HASH MISMATCH", p.stdout)

    def test_existing_output_not_overwritten(self):
        self.receipt.write_text("do not overwrite")
        self.run_check("from pathlib import Path; Path('must-not-run').touch()", code=2)
        self.assertEqual(self.receipt.read_text(), "do not overwrite")
        self.assertFalse((self.repo / "must-not-run").exists())

    def test_output_inside_repo_refused(self):
        self.receipt = self.repo / "receipt.json"
        self.run_check(code=2)
        self.assertFalse(self.receipt.exists())

    def test_symlink_output_refused(self):
        target = self.base / "target"
        target.write_text("untouched")
        try:
            self.receipt.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable on this host")
        self.run_check(code=2)
        self.assertEqual(target.read_text(), "untouched")

    def test_existing_log_refused_before_run(self):
        self.log.write_text("untouched")
        self.run_check("from pathlib import Path; Path('must-not-run').touch()", log=True, code=2)
        self.assertEqual(self.log.read_text(), "untouched")
        self.assertFalse(self.receipt.exists())
        self.assertFalse((self.repo / "must-not-run").exists())

    def test_missing_separator_never_runs(self):
        self.cli("run", "--repo", self.repo, "--task", "T-1", "--agent", "synthetic",
                 "--check", "unit", "--out", self.receipt, sys.executable, "-c",
                 "from pathlib import Path; Path('must-not-run').touch()", code=2)
        self.assertFalse(self.receipt.exists())
        self.assertFalse((self.repo / "must-not-run").exists())

    def test_verify_does_not_execute_imported_command(self):
        r = self.run_check()
        r["checks"][0]["argv"] = [sys.executable, "-c",
                                  "from pathlib import Path; Path('must-not-run').touch()"]
        self.receipt.write_text(json.dumps(r))
        self.cli("verify", "--repo", self.repo, "--receipt", self.receipt)
        self.assertFalse((self.repo / "must-not-run").exists())

    def test_launch_failure_receipt(self):
        self.cli("run", "--repo", self.repo, "--task", "T-1", "--agent", "synthetic",
                 "--check", "unit", "--out", self.receipt, "--",
                 "handofflens-nonexistent-synthetic-executable-626", code=1)
        r = json.loads(self.receipt.read_text())
        self.assertEqual(r["command_status"], "launch_error")
        self.assertEqual(r["checks"][0]["exit_code"], 127)

    def manifest(self):
        m = {"schema_version": 1, "project": {"name": "synthetic", "commit": self.git("rev-parse", "HEAD")},
             "tasks": [{"id": "T-1", "title": "Sample task", "owner": "synthetic",
                        "depends_on": [], "required_checks": ["unit"]}]}
        self.manifest_path = self.base / "manifest.json"
        self.bundle_path = self.base / "bundle.json"
        self.manifest_path.write_text(json.dumps(m))
        return m

    def test_bundle_actual_receipt(self):
        self.run_check()
        self.manifest()
        self.cli("bundle", "--manifest", self.manifest_path, "--out", self.bundle_path, self.receipt)
        b = json.loads(self.bundle_path.read_text())
        self.assertEqual(b["schema_version"], 1)
        self.assertEqual(len(b["receipts"]), 1)
        self.assertEqual(b["receipts"][0]["task_id"], "T-1")

    def test_bundle_rejects_cycle(self):
        m = self.manifest()
        m["tasks"][0]["depends_on"] = ["T-1"]
        self.manifest_path.write_text(json.dumps(m))
        self.cli("bundle", "--manifest", self.manifest_path, "--out", self.bundle_path, code=2)

    def test_bundle_rejects_duplicates(self):
        self.run_check()
        self.manifest()
        self.cli("bundle", "--manifest", self.manifest_path, "--out", self.bundle_path,
                 self.receipt, self.receipt, code=2)

    def test_bundle_rejects_unknown_task(self):
        r = self.run_check()
        r["task_id"] = "unknown"
        self.receipt.write_text(json.dumps(r))
        self.manifest()
        self.cli("bundle", "--manifest", self.manifest_path, "--out", self.bundle_path,
                 self.receipt, code=2)

    def test_combine_actual_successful_checks_and_log_selection(self):
        r1 = self.run_check(log=True)
        p1, l1 = self.receipt, self.log
        self.receipt, self.log = self.base / "second.json", self.base / "second.log"
        r2 = self.run_check("print('second')", log=True, check="lint")
        combined = self.base / "combined.json"
        self.cli("combine", "--out", combined, p1, self.receipt)
        r = json.loads(combined.read_text())
        self.assertNotIn(r["id"], (r1["id"], r2["id"]))
        self.assertEqual(r["checks"], r1["checks"] + r2["checks"])
        self.assertTrue(r["repo_unchanged"])
        self.assertEqual(r["command_status"], "exited")
        self.cli("verify", "--repo", self.repo, "--receipt", combined, "--log", l1, "--check", "unit")
        self.cli("verify", "--repo", self.repo, "--receipt", combined, "--log", self.log, "--check", "lint")
        self.cli("verify", "--repo", self.repo, "--receipt", combined, "--log", l1, code=2)
        m = self.manifest()
        m["tasks"][0]["required_checks"].append("lint")
        self.manifest_path.write_text(json.dumps(m))
        self.cli("bundle", "--manifest", self.manifest_path, "--out", self.bundle_path, combined)

    def test_combine_failure_and_timeout_retained(self):
        r1 = self.run_check("raise SystemExit(7)", code=1)
        p1 = self.receipt
        self.receipt = self.base / "second.json"
        r2 = self.run_check("import time; time.sleep(5)", extras=("--timeout", "0.2"),
                            code=1, check="lint")
        combined = self.base / "combined.json"
        self.cli("combine", "--out", combined, p1, self.receipt)
        r = json.loads(combined.read_text())
        self.assertEqual(r["checks"], r1["checks"] + r2["checks"])
        self.assertEqual(r["command_status"], "timeout")
        self.cli("verify", "--repo", self.repo, "--receipt", combined, code=1)

    def test_combine_dirty_post_never_passes(self):
        r1 = self.run_check()
        p1 = self.receipt
        self.receipt = self.base / "second.json"
        r2 = self.run_check("from pathlib import Path; Path('sample.txt').write_text('changed')",
                            code=1, check="lint")
        self.git("checkout", "--", "sample.txt")
        combined = self.base / "combined.json"
        self.cli("combine", "--out", combined, p1, self.receipt)
        r = json.loads(combined.read_text())
        self.assertFalse(r["repo_unchanged"])
        self.assertEqual(r["checks"], r1["checks"] + r2["checks"])
        self.cli("verify", "--repo", self.repo, "--receipt", combined, code=1)

    def test_combine_missing_capture_flag_conservatively_incomplete(self):
        self.run_check()
        p1 = self.receipt
        self.receipt = self.base / "second.json"
        r2 = self.run_check(check="lint")
        del r2["checks"][0]["output_complete"]
        self.receipt.write_text(json.dumps(r2))
        combined = self.base / "combined.json"
        self.cli("combine", "--out", combined, p1, self.receipt)
        self.assertEqual(json.loads(combined.read_text())["command_status"], "capture_incomplete")
        self.cli("verify", "--repo", self.repo, "--receipt", combined, code=1)

    def test_combine_stale_commit_refused(self):
        self.run_check()
        p1 = self.receipt
        (self.repo / "new.txt").write_text("changed")
        self.git("add", ".")
        self.git("-c", "user.name=Synthetic Test", "-c", "user.email=example@example.invalid",
                 "commit", "-qm", "new")
        self.receipt = self.base / "second.json"
        self.run_check(check="lint")
        combined = self.base / "combined.json"
        self.cli("combine", "--out", combined, p1, self.receipt, code=2)
        self.assertFalse(combined.exists())

    def test_combine_conflicting_identity_and_duplicate_rejected(self):
        r1 = self.run_check()
        p1 = self.receipt
        combined = self.base / "combined.json"
        self.cli("combine", "--out", combined, p1, p1, code=2)
        self.assertFalse(combined.exists())
        self.receipt = self.base / "second.json"
        self.run_check()
        self.cli("combine", "--out", combined, p1, self.receipt, code=2)
        self.assertFalse(combined.exists())
        r2 = json.loads(self.receipt.read_text())
        r2["checks"][0]["name"] = "lint"
        for field, value in (("agent", "other"), ("task_id", "other"), ("reviewer", "other"),
                             ("tree", "a"*40), ("origin", "self_reported")):
            with self.subTest(field=field):
                bad = dict(r2, **{field: value})
                self.receipt.write_text(json.dumps(bad))
                self.cli("combine", "--out", combined, p1, self.receipt, code=2)
                self.assertFalse(combined.exists())

    def test_combine_does_not_execute_imported_argv_or_allow_paths(self):
        self.run_check()
        p1 = self.receipt
        self.receipt = self.base / "second.json"
        r2 = self.run_check(check="lint")
        r2["checks"][0]["argv"] = [sys.executable, "-c",
                                  "from pathlib import Path; Path('must-not-run').touch()"]
        self.receipt.write_text(json.dumps(r2))
        combined = self.base / "combined.json"
        self.cli("combine", "--out", combined, p1, self.receipt)
        self.assertFalse((self.repo / "must-not-run").exists())
        combined.unlink()
        r2["checks"][0]["log_path"] = "unknown-private/path.log"
        self.receipt.write_text(json.dumps(r2))
        self.cli("combine", "--out", combined, p1, self.receipt, code=2)
        self.assertFalse(combined.exists())

    def test_bundle_rejects_schema_divergences(self):
        m = self.manifest()
        m["project"]["unexpected"] = 1
        self.manifest_path.write_text(json.dumps(m))
        self.cli("bundle", "--manifest", self.manifest_path, "--out", self.bundle_path, code=2)
        del m["project"]["unexpected"]
        m["tasks"] *= 501
        self.manifest_path.write_text(json.dumps(m))
        self.cli("bundle", "--manifest", self.manifest_path, "--out", self.bundle_path, code=2)
        self.assertFalse(self.bundle_path.exists())

    def test_run_rejects_ui_invalid_ids_and_args(self):
        for check in ("x"*101, "constructor", "\nunsafe"):
            with self.subTest(check=check):
                self.run_check(check=check, code=2)
                self.assertFalse(self.receipt.exists())
        args = ["run", "--repo", self.repo, "--task", "T-1", "--agent", "synthetic",
                "--check", "unit", "--out", self.receipt]
        self.cli(*args, "--", sys.executable, *["unused"]*100, code=2)
        self.cli(*args, "--", "   ", code=2)
        self.assertFalse(self.receipt.exists())

    def test_json_duplicate_or_unsafe_key_rejected(self):
        self.receipt.write_text('{"id":"a","id":"b","__proto__":{}}')
        self.cli("verify", "--repo", self.repo, "--receipt", self.receipt, code=2)


if __name__ == "__main__":
    unittest.main()
