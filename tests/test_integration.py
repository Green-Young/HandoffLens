"""Actual CLI run/verify/bundle then actual UI JS core parser, one isolated repository."""
import os, pathlib, tempfile, sys, json, subprocess, hashlib, re
ROOT=pathlib.Path(__file__).parents[1]
CLI=pathlib.Path(os.environ.get("HANDOFFLENS_CLI",ROOT/"handofflens.py")).resolve()
UI=pathlib.Path(os.environ.get("HANDOFFLENS_UI",ROOT/"index.html")).resolve()
NODE_SCRIPT=pathlib.Path(__file__).parent/"assert_bundle_core.cjs"
def run(args,expected):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=20)
    assert p.returncode==expected, f"Unexpected exit={p.returncode}: {p.stdout} {p.stderr}"
    return p.stdout.strip()
def main():
    print("CLI",hashlib.sha256(CLI.read_bytes()).hexdigest())
    print("UI",hashlib.sha256(UI.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory(prefix="hlqa-integration-") as tmp:
        root=pathlib.Path(tmp);repo=root/"synthetic repo 中";repo.mkdir()
        def git(*args):return run(["git","-C",repo,*args],0)
        def cli(*args,expected=0):return run([sys.executable,CLI,*args],expected)
        git("init","-q");git("config","user.email","synthetic@example.invalid");git("config","user.name","Synthetic")
        (repo/"demo.txt").write_text("original",encoding="utf8");git("add","demo.txt");git("commit","-qm","init")
        def receipt(task_id,pycode,expected=0,extra=()):
            fname=root/(task_id+".json");log=root/(task_id+".log")
            msg=cli("run","--repo",repo,"--task",task_id,"--agent","worker","--check","unit","--out",fname,"--log",log,*extra,"--",sys.executable,"-c",pycode,expected=expected)
            r=json.loads(fname.read_text(encoding="utf8"))
            assert r["checks"][0]["log_sha256"]==hashlib.sha256(log.read_bytes()).hexdigest()
            print(task_id,expected,r["checks"][0]["exit_code"],r["repo_unchanged"],r["checks"][0]["output_complete"])
            return fname,log
        old,oldlog=receipt("STALE","print('old commit')")
        git("commit","--allow-empty","-qm","new")
        commit=git("rev-parse","HEAD");tree=git("rev-parse","HEAD^{tree}")
        good,goodlog=receipt("GOOD","print('valid test')")
        print("verify good result:",cli("verify","--repo",repo,"--receipt",good,"--log",goodlog).replace("\n"," | "))
        print("verify old exit1:",cli("verify","--repo",repo,"--receipt",old,"--log",oldlog,expected=1).replace("\n"," | "))
        fail,flog=receipt("FAIL","raise SystemExit(7)",1)
        dirty,dlog=receipt("DIRTY","from pathlib import Path;Path('demo.txt').write_text('modified');print('success but dirty')",1)
        git("reset","--hard","HEAD")
        cap,clog=receipt("CAP","print('x'*4096)",1,extra=("--max-log-bytes","128"))
        block,blog=receipt("BLOCKED","print('depends on fail')")
        assert not git("status","--porcelain")
        def task(t, deps=()):return {"id":t,"title":t,"owner":"worker","depends_on":list(deps),"required_checks":["unit"]}
        manifest={"schema_version":1,"project":{"name":"Synthetic integrated","commit":commit,"tree":tree},"tasks":[task("GOOD"),task("FAIL"),task("STALE"),task("DIRTY"),task("CAP"),task("BLOCKED",["FAIL"])]}
        man=root/"manifest.json";out=root/"bundle.json";man.write_text(json.dumps(manifest),encoding="utf8")
        print(cli("bundle","--manifest",man,"--out",out,good,fail,old,dirty,cap,block))
        b=json.loads(out.read_text(encoding="utf8"))
        assert len(b["receipts"])==6
        assert b["project"]["tree"]==tree
        checked=run(["node",NODE_SCRIPT,UI,out],0)
        print(checked)
        print("PASS actual CLI→bundle→actual UI core, log digest and Git verification")
if __name__=="__main__": main()
