"""Black-box independent tests. No product imports, no user repositories."""
import unittest, tempfile, subprocess, sys, pathlib, json, hashlib, os, time, re
ROOT = pathlib.Path(__file__).parents[1]
DEFAULT = ROOT/"handofflens.py" if (ROOT/"handofflens.py").is_file() else ROOT/"cli"/"handofflens.py"
CLI = pathlib.Path(os.environ.get("HANDOFFLENS_CLI", str(DEFAULT))).resolve()
PY=sys.executable
class Contract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="hlqa-")
        self.root = pathlib.Path(self.tmp.name)
        self.repo = self.root / "repo 中文 space"
        self.repo.mkdir()
        self.git("init","-q","--template=")
        hooks=self.root/"empty-hooks";hooks.mkdir()
        self.git("config","core.hooksPath",str(hooks))
        self.git("config","user.email","synthetic@example.invalid")
        self.git("config","user.name","Synthetic QA")
        self.path = self.repo/"app.txt"
        self.path.write_text("initial\n",encoding="utf8")
        self.git("add","app.txt")
        self.git("commit","-qm","synthetic initial")
        self.commit=self.git("rev-parse","HEAD").stdout.strip()
        self.tree=self.git("rev-parse","HEAD^{tree}").stdout.strip()
        self.receipt=self.root/"receipt.json"
        self.log=self.root/"output.log"
    def tearDown(self): self.tmp.cleanup()
    def git(self,*args):
        return subprocess.run(["git","-C",str(self.repo),*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,check=True,timeout=15)
    def call(self,*args,limit=25):
        return subprocess.run([PY,str(CLI),*map(str,args)],cwd=self.root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=limit)
    def run_cmd(self, argv=None, *, output=None, log=True, extra=(), task="TASK-01", agent="qa-worker", check="unit", log_path=None):
        args=["run","--repo",str(self.repo),"--task",task,"--agent",agent,"--check",check,"--out",str(output or self.receipt)]
        if log: args += ["--log",str(log_path or self.log)]
        return self.call(*args,*extra,"--",*(argv or [PY,"-c","print('synthetic output')"]))
    def verify(self, *extra, log=True, receipt=None):
        args=["verify","--repo",str(self.repo),"--receipt",str(receipt or self.receipt)]
        if log: args+=["--log",str(self.log)]
        return self.call(*args,*extra)
    def read_receipt(self):
        self.assertTrue(self.receipt.is_file(),"missing receipt")
        return json.loads(self.receipt.read_text(encoding="utf8"))
    def assert_reject(self,proc):
        self.assertNotEqual(proc.returncode,0,f"should fail closed: {proc.stdout} {proc.stderr}")
    def assert_run_pass(self,p):
        self.assertEqual(p.returncode,0,f"{p.stdout}\n{p.stderr}")
        r=self.read_receipt(); self.assertEqual(r["commit"],self.commit); self.assertEqual(r["tree"],self.tree)
        self.assertEqual(r["task_id"],"TASK-01"); self.assertEqual(r["agent"],"qa-worker")
        self.assertEqual(r["origin"],"local_runner"); self.assertEqual(r["checks"][0]["name"],"unit")
        self.assertEqual(r["checks"][0]["exit_code"],0); self.assertGreaterEqual(r["checks"][0]["elapsed_ms"],0)
        self.assertRegex(r["checks"][0]["log_sha256"],r"^[0-9a-f]{64}$")
        return r
    def test_01_success_real_repo_log(self):
        r=self.assert_run_pass(self.run_cmd())
        self.assertEqual(r["checks"][0]["log_sha256"],hashlib.sha256(self.log.read_bytes()).hexdigest())
        self.assertIn(b"synthetic output",self.log.read_bytes())
        self.assertNotIn("synthetic output",self.receipt.read_text(encoding="utf8"))
        self.assertEqual(self.git("status","--porcelain").stdout,"")
    def test_02_exit_nonzero_not_pass(self):
        p=self.run_cmd([PY,"-c","raise SystemExit(7)"])
        self.assert_reject(p)
        self.assertEqual(self.read_receipt()["checks"][0]["exit_code"],7)
    def test_03_dirty_tracked_pre(self):
        self.path.write_text("dirty",encoding="utf8")
        marker=self.root/"ran"; p=self.run_cmd([PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch()"])
        self.assert_reject(p); self.assertFalse(marker.exists(),"command ran against dirty tree")
    def test_04_dirty_untracked_pre(self):
        (self.repo/"not-tracked").write_text("dirty")
        marker=self.root/"ran"; p=self.run_cmd([PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch()"])
        self.assert_reject(p); self.assertFalse(marker.exists(),"command ran against untracked file")
    def test_05_post_mutation_tracked_blocks(self):
        p=self.run_cmd([PY,"-c","from pathlib import Path;Path('app.txt').write_text('changed')"])
        self.assert_reject(p); self.assertEqual(self.path.read_text(),"changed")
    def test_06_post_mutation_untracked_blocks(self):
        p=self.run_cmd([PY,"-c","from pathlib import Path;Path('new.txt').touch()"])
        self.assert_reject(p)
    def test_07_post_head_change_blocks(self):
        p=self.run_cmd([PY,"-c","import subprocess;subprocess.run(['git','commit','--allow-empty','-qm','new'],check=True)"])
        self.assert_reject(p); self.assertNotEqual(self.git("rev-parse","HEAD").stdout.strip(),self.commit)
    def test_08_verify_byte_match_and_mutation(self):
        self.assert_run_pass(self.run_cmd())
        p=self.verify(); self.assertEqual(p.returncode,0,f"{p.stdout}\n{p.stderr}")
        self.log.write_bytes(self.log.read_bytes()+b"tampered")
        self.assert_reject(self.verify())
    def test_09_verify_stale_head(self):
        self.assert_run_pass(self.run_cmd())
        self.git("commit","--allow-empty","-qm","new commit")
        self.assert_reject(self.verify())
    def test_10_verify_dirty_worktree(self):
        self.assert_run_pass(self.run_cmd())
        self.path.write_text("changed")
        self.assert_reject(self.verify())
    def test_11_existing_receipt_never_overwritten(self):
        self.receipt.write_text("keep receipt")
        marker=self.root/"ran"
        p=self.run_cmd([PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch()"])
        self.assert_reject(p); self.assertEqual(self.receipt.read_text(),"keep receipt")
        self.assertFalse(marker.exists(),"preflight failed only after running command")
    def test_12_existing_log_never_overwritten(self):
        self.log.write_text("keep log")
        marker=self.root/"ran"
        p=self.run_cmd([PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch()"])
        self.assert_reject(p); self.assertEqual(self.log.read_text(),"keep log")
        self.assertFalse(marker.exists(),"preflight failed only after running command")
    @unittest.skipUnless(hasattr(os,"symlink"),"symlink unavailable")
    def test_13_symlink_out_protected(self):
        dest=self.root/"real"; dest.write_text("keep")
        try: self.receipt.symlink_to(dest)
        except OSError as exc: self.skipTest(f"Symlink creation not permitted ({type(exc).__name__}); path policy not exercised on this host")
        p=self.run_cmd(); self.assert_reject(p)
        self.assertEqual(dest.read_text(),"keep")
    def test_14_literal_argv_no_shell(self):
        marker=self.root/"NO_SHELL"
        payload=f"$(touch '{marker}'); < > | shell"
        p=self.run_cmd([PY,"-c","import sys;print(sys.argv[1])",payload])
        self.assert_run_pass(p); self.assertFalse(marker.exists()); self.assertIn(payload.encode(),self.log.read_bytes())
    def test_15_verify_never_executes_imported_argv(self):
        r=self.assert_run_pass(self.run_cmd()); marker=self.root/"MUST_NOT_RUN"
        r["checks"][0]["argv"]=[PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch()"]
        self.receipt.write_text(json.dumps(r))
        self.verify()
        self.assertFalse(marker.exists())
    def test_16_timeout(self):
        start=time.monotonic()
        p=self.run_cmd([PY,"-c","import time;time.sleep(6)"],extra=["--timeout","0.5"])
        self.assert_reject(p)
        r=self.read_receipt(); self.assertEqual(r["checks"][0]["exit_code"],124)
        self.assertEqual(r["command_status"],"timeout")
    def test_17_no_output_into_repo(self):
        # Output inside repo would itself contaminate clean evidence.
        p=self.run_cmd(output=self.repo/"receipt.json")
        self.assert_reject(p)
        self.assertFalse((self.repo/"receipt.json").exists())
    def test_18_optional_log(self):
        p=self.run_cmd(log=False); self.assert_run_pass(p)
        self.assertFalse(self.log.exists())
    def test_19_git_replace_ref_rejected(self):
        # A local replacement ref can misrepresent tree for a purported commit.
        # We only check whether the recorded tree equals the actual un-replaced object.
        oldtree=self.tree
        self.path.write_text("alternate\n")
        self.git("add","app.txt"); self.git("commit","-qm","alternate")
        other=self.git("rev-parse","HEAD").stdout.strip()
        self.git("reset","--hard",self.commit)
        self.git("replace",self.commit,other)
        # May fail early because status dirty; either refusal or authentic un-replaced tree.
        p=self.run_cmd()
        if p.returncode==0:
            self.assertEqual(self.read_receipt()["tree"],oldtree,"replacement refs changed true commit tree")
    def _test_index_hidden(self,flag):
        self.git("update-index",flag,"app.txt")
        self.path.write_text("hidden content")
        self.assertEqual(self.git("status","--porcelain").stdout,"")
        marker=self.root/"ran-index-hidden"
        proc=self.run_cmd([PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch(); assert Path('app.txt').read_text()=='hidden content'"])
        self.assert_reject(proc)
        self.assertFalse(marker.exists(),"check ran despite hidden tracked-file change")
    def test_20_assume_unchanged_dirty_not_pass(self):
        self._test_index_hidden("--assume-unchanged")
    def test_21_skip_worktree_dirty_not_pass(self):
        self._test_index_hidden("--skip-worktree")
    def test_22_capture_output_limit(self):
        p=self.run_cmd([PY,"-c","print('x'*4096)"],extra=["--max-log-bytes","128"])
        self.assert_reject(p)
        r=self.read_receipt(); self.assertNotEqual(r["checks"][0]["exit_code"],0)
        self.assertFalse(r["checks"][0]["output_complete"])
        self.assertLessEqual(self.log.stat().st_size,128)
        self.assertEqual(r["checks"][0]["log_sha256"],hashlib.sha256(self.log.read_bytes()).hexdigest())
    def test_23_redacted_argv_by_default(self):
        synthetic="QA_SYNTHETIC_SECRET_12345"
        p=self.run_cmd([PY,"-c","print('redaction test')",synthetic])
        r=self.assert_run_pass(p)
        self.assertNotIn(synthetic,self.receipt.read_text(encoding="utf8"))
        self.assertTrue(r["checks"][0]["argv_redacted"])
    def test_24_explicit_raw_argv(self):
        synthetic="QA_PUBLIC_ONLY_12345"
        argv=[PY,"-c","print('argv opt in')",synthetic]
        p=self.run_cmd(argv,extra=["--record-argv"])
        r=self.assert_run_pass(p)
        self.assertEqual(r["checks"][0]["argv"],argv)
        self.assertFalse(r["checks"][0]["argv_redacted"])
    def test_25_verify_rejects_duplicate_json_key(self):
        self.assert_run_pass(self.run_cmd())
        txt=self.receipt.read_text(encoding="utf8").replace('"exit_code": 0','"exit_code": 7, "exit_code": 0')
        self.receipt.write_text(txt,encoding="utf8")
        self.assert_reject(self.verify())
    def test_26_invalid_receipt_does_not_read_or_run_imported_commands(self):
        marker=self.root/"MUST_NOT_RUN"
        r=self.assert_run_pass(self.run_cmd())
        r["checks"][0]["argv"]=[PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch()"]
        r["checks"][0]["exit_code"]="0"
        self.receipt.write_text(json.dumps(r))
        self.assert_reject(self.verify()); self.assertFalse(marker.exists())
    def test_27_verify_contradictory_command_status(self):
        r=self.assert_run_pass(self.run_cmd())
        r["command_status"]="timeout"; self.receipt.write_text(json.dumps(r))
        self.assert_reject(self.verify())
    def test_28_verify_raw_argv_tamper(self):
        r=self.assert_run_pass(self.run_cmd(extra=["--record-argv"]))
        r["checks"][0]["argv"].append("tampered arg")
        self.receipt.write_text(json.dumps(r))
        self.assert_reject(self.verify())
    def test_29_replace_ref_prevents_command_before_execution(self):
        self.git("commit","--allow-empty","-qm","alternate")
        other=self.git("rev-parse","HEAD").stdout.strip()
        self.git("reset","--hard",self.commit)
        self.git("replace",self.commit,other)
        marker=self.root/"ran-replace"
        p=self.run_cmd([PY,"-c",f"from pathlib import Path;Path({str(marker)!r}).touch()"])
        self.assert_reject(p); self.assertFalse(marker.exists())
    def two_receipts(self, *, argv=None, check="integration", task="TASK-01", agent="qa-worker", extra=(), expected=0):
        first=self.assert_run_pass(self.run_cmd())
        other=self.root/"two.json"; otherlog=self.root/"two.log"
        p=self.run_cmd(argv,output=other,log_path=otherlog,check=check,task=task,agent=agent,extra=extra)
        self.assertEqual(p.returncode,expected,p.stdout+" "+p.stderr)
        second=json.loads(other.read_text(encoding="utf8"))
        return first, second, other, otherlog
    def combine(self, *paths, out=None):
        target=out or self.root/"combined.json"
        p=self.call("combine","--out",target,*paths)
        return p, target
    def test_30_combine_valid_multiple_checks(self):
        first,second,other,otherlog=self.two_receipts()
        p,combined=self.combine(self.receipt,other)
        self.assertEqual(p.returncode,0,p.stdout+" "+p.stderr)
        record=json.loads(combined.read_text())
        self.assertEqual(record["commit"],self.commit); self.assertEqual(record["tree"],self.tree)
        self.assertEqual(record["task_id"],"TASK-01")
        self.assertEqual(record["agent"],"qa-worker")
        self.assertEqual(record["origin"],"local_runner")
        self.assertNotIn(record["id"],[first["id"],second["id"]])
        self.assertEqual(record["checks"],first["checks"]+second["checks"])
        self.assertTrue(record["repo_unchanged"])
        self.assertEqual(record["command_status"],"exited")
        p1=self.call("verify","--repo",self.repo,"--receipt",combined,"--log",self.log,"--check","unit")
        p2=self.call("verify","--repo",self.repo,"--receipt",combined,"--log",otherlog,"--check","integration")
        self.assertEqual(p1.returncode,0,p1.stdout+" "+p1.stderr);self.assertEqual(p2.returncode,0,p2.stdout+" "+p2.stderr)
    def test_31_combine_duplicate_source_id_rejected(self):
        self.assert_run_pass(self.run_cmd())
        p,target=self.combine(self.receipt,self.receipt)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_32_combine_duplicate_check_rejected(self):
        _,_,other,_=self.two_receipts(check="unit")
        p,target=self.combine(self.receipt,other)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_33_combine_cross_task_rejected(self):
        _,_,other,_=self.two_receipts(task="OTHER")
        p,target=self.combine(self.receipt,other)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_34_combine_cross_agent_rejected(self):
        _,_,other,_=self.two_receipts(agent="other")
        p,target=self.combine(self.receipt,other)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_35_combine_cross_commit_rejected(self):
        first=self.assert_run_pass(self.run_cmd()); self.git("commit","--allow-empty","-qm","new")
        other=self.root/"two.json"; otherlog=self.root/"two.log"
        p=self.run_cmd(output=other,log_path=otherlog,check="integration")
        self.assertEqual(p.returncode,0)
        p,target=self.combine(self.receipt,other)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_36_combine_cross_tree_rejected(self):
        _,second,other,_=self.two_receipts()
        second["tree"]="f"*40; other.write_text(json.dumps(second))
        p,target=self.combine(self.receipt,other)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_37_combine_foreign_origin_rejected(self):
        _,second,other,_=self.two_receipts()
        second["origin"]="self_reported"; other.write_text(json.dumps(second))
        p,target=self.combine(self.receipt,other)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_38_combine_nonzero_retained_not_verified(self):
        first,second,other,_=self.two_receipts(argv=[PY,"-c","raise SystemExit(7)"],expected=1)
        p,combined=self.combine(self.receipt,other)
        self.assertEqual(p.returncode,0,p.stdout+" "+p.stderr)
        record=json.loads(combined.read_text())
        self.assertEqual(record["checks"],first["checks"]+second["checks"])
        self.assertEqual(record["checks"][1]["exit_code"],7)
        self.assert_reject(self.call("verify","--repo",self.repo,"--receipt",combined,"--log",self.log,"--check","unit"))
    def test_39_combine_dirty_flag_preserved(self):
        first,second,other,_=self.two_receipts(argv=[PY,"-c","from pathlib import Path;Path('app.txt').write_text('changed')"],expected=1)
        self.git("reset","--hard","HEAD")
        p,combined=self.combine(self.receipt,other)
        self.assertEqual(p.returncode,0,p.stdout+" "+p.stderr)
        record=json.loads(combined.read_text())
        self.assertFalse(record["repo_unchanged"])
        self.assertEqual(record["checks"][1]["exit_code"],0)
        self.assert_reject(self.call("verify","--repo",self.repo,"--receipt",combined))
    def test_40_combine_incomplete_capture_preserved(self):
        first,second,other,_=self.two_receipts(argv=[PY,"-c","print('x'*4096)"],extra=["--max-log-bytes","128"],expected=1)
        p,combined=self.combine(self.receipt,other)
        self.assertEqual(p.returncode,0,p.stdout+" "+p.stderr)
        record=json.loads(combined.read_text())
        self.assertFalse(record["checks"][1]["output_complete"])
        self.assertNotEqual(record["command_status"],"exited")
        self.assert_reject(self.call("verify","--repo",self.repo,"--receipt",combined))
    def test_41_combine_reviewer_mismatch_rejected(self):
        _,second,other,_=self.two_receipts()
        second["reviewer"]="different reviewer"; other.write_text(json.dumps(second))
        p,target=self.combine(self.receipt,other)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_42_combine_never_overwrites(self):
        _,_,other,_=self.two_receipts()
        out=self.root/"existing.json";out.write_text("keep")
        p,target=self.combine(self.receipt,other,out=out)
        self.assert_reject(p);self.assertEqual(target.read_text(),"keep")
    def test_43_bundle_over_ui_task_limit_rejected(self):
        m={"schema_version":1,"project":{"name":"synthetic","commit":self.commit},"tasks":[{"id":str(i),"title":"task","owner":"worker","depends_on":[],"required_checks":["unit"]} for i in range(501)]}
        man=self.root/"manifest.json";man.write_text(json.dumps(m))
        target=self.root/"bundle.json"
        p=self.call("bundle","--manifest",man,"--out",target)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_44_bundle_unknown_schema_property_rejected(self):
        m={"schema_version":1,"project":{"name":"synthetic","commit":self.commit,"unexpected":"extra"},"tasks":[{"id":"1","title":"task","owner":"worker","depends_on":[],"required_checks":["unit"]}]}
        man=self.root/"manifest.json";man.write_text(json.dumps(m));target=self.root/"bundle.json"
        p=self.call("bundle","--manifest",man,"--out",target)
        self.assert_reject(p);self.assertFalse(target.exists())
    def test_45_combine_missing_output_complete_fail_closed(self):
        _,second,other,_=self.two_receipts()
        del second["checks"][0]["output_complete"]
        other.write_text(json.dumps(second))
        p,combined=self.combine(self.receipt,other)
        self.assertEqual(p.returncode,0,p.stdout+" "+p.stderr)
        record=json.loads(combined.read_text())
        self.assertEqual(record["command_status"],"capture_incomplete")
        self.assertNotIn("output_complete",record["checks"][1])
        self.assert_reject(self.call("verify","--repo",self.repo,"--receipt",combined))
if __name__=="__main__":
    print(f"CLI under test: {CLI}, sha256={hashlib.sha256(CLI.read_bytes()).hexdigest()}",flush=True)
    unittest.main(verbosity=2)
