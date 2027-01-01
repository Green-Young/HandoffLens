"""Actual CLI run/verify/bundle then actual UI JS core parser, one isolated repository."""
import os, pathlib, tempfile, sys, json, subprocess, hashlib, re
ROOT=pathlib.Path(__file__).parents[1]
CLI_DEFAULT = ROOT/"handofflens.py" if (ROOT/"handofflens.py").is_file() else ROOT/"cli/handofflens.py"
UI_DEFAULT = ROOT/"index.html" if (ROOT/"index.html").is_file() else ROOT/"ui/index.html"
CLI=pathlib.Path(os.environ.get("HANDOFFLENS_CLI",CLI_DEFAULT)).resolve()
UI=pathlib.Path(os.environ.get("HANDOFFLENS_UI",UI_DEFAULT)).resolve()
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
        git("init","-q","--template=");hooks=root/"empty-hooks";hooks.mkdir();git("config","core.hooksPath",hooks);git("config","user.email","synthetic@example.invalid");git("config","user.name","Synthetic")
        (repo/"demo.txt").write_text("original",encoding="utf8");git("add","demo.txt");git("commit","-qm","init")
        def receipt(task_id,pycode,expected=0,extra=(),check="unit"):
            suffix=task_id+"-"+check; fname=root/(suffix+".json");log=root/(suffix+".log")
            msg=cli("run","--repo",repo,"--task",task_id,"--agent","worker","--check",check,"--out",fname,"--log",log,*extra,"--",sys.executable,"-c",pycode,expected=expected)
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
        m1,m1log=receipt("MULTI","print('unit ok')")
        m2,m2log=receipt("MULTI","print('integration ok')",check="integration")
        multi=root/"multi.json"; print(cli("combine","--out",multi,m1,m2))
        print(cli("verify","--repo",repo,"--receipt",multi,"--log",m2log,"--check","integration").replace("\n"," | "))
        f1,f1log=receipt("MULTIFAIL","print('unit ok')")
        f2,f2log=receipt("MULTIFAIL","raise SystemExit(9)",1,check="integration")
        multifail=root/"multifail.json"; print(cli("combine","--out",multifail,f1,f2))
        print(cli("verify","--repo",repo,"--receipt",multifail,"--log",f1log,"--check","unit",expected=1).replace("\n"," | "))
        def task(t, deps=(), checks=("unit",)):return {"id":t,"title":t,"owner":"worker","depends_on":list(deps),"required_checks":list(checks)}
        manifest={"schema_version":1,"project":{"name":"Synthetic integrated","commit":commit,"tree":tree},"tasks":[task("GOOD"),task("FAIL"),task("STALE"),task("DIRTY"),task("CAP"),task("BLOCKED",["FAIL"]),task("MULTI",checks=("unit","integration")),task("MULTIFAIL",checks=("unit","integration"))]}
        man=root/"manifest.json";out=root/"bundle.json";man.write_text(json.dumps(manifest),encoding="utf8")
        print(cli("bundle","--manifest",man,"--out",out,good,fail,old,dirty,cap,block,multi,multifail))
        b=json.loads(out.read_text(encoding="utf8"))
        assert len(b["receipts"])==8
        assert b["project"]["tree"]==tree
        checked=run(["node",NODE_SCRIPT,UI,out],0)
        print(checked)
        print("PASS actual CLI→bundle→actual UI core, log digest and Git verification")
if __name__=="__main__": main()
