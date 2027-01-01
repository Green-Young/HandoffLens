"""Independent synthetic HandoffLens contract fixtures; no real data."""
import copy, json, hashlib
from pathlib import Path
CURRENT = "a"*40
OLD = "b"*40
LOG = b"synthetic test log\n"
LOG_HASH = hashlib.sha256(LOG).hexdigest()

def task(i, title, owner="builder", deps=(), checks=("unit",)):
    return {"id":i,"title":title,"owner":owner,"depends_on":list(deps),"required_checks":list(checks)}

def receipt(i, task_id, *, agent="builder", reviewer=None, commit=CURRENT, origin="local_runner",checks=None):
    obj={"id":i,"task_id":task_id,"agent":agent,"commit":commit,"origin":origin,
         "checks":checks if checks is not None else [
            {"name":"unit","exit_code":0,"elapsed_ms":12,"log_sha256":LOG_HASH,"argv":["python","-c","print('ok')"]}
         ]}
    if origin=="local_runner":
        obj.update(tree="c"*40,repo_unchanged=True,command_status="exited")
        for check in obj["checks"]: check["output_complete"]=True
    if reviewer is not None: obj["reviewer"]=reviewer
    return obj

def bundle(tasks, receipts=()):
    return {"schema_version":1,"project":{"name":"Synthetic QA","commit":CURRENT},"tasks":list(tasks),"receipts":list(receipts)}

def make():
    clean = bundle([task("TASK-01","Current claimed receipt")],[receipt("RCPT-01","TASK-01")])
    mixed = bundle([
       task("SELF","Self-report only",owner="Alice"),
       task("STALE","Old commit",owner="Bob"),
       task("FAIL","Failed check",owner="Carol"),
       task("MISSING","Missing required checks",owner="Dave",checks=("unit","integration")),
       task("BLOCK","Dependency blocked",owner="Eve",deps=("FAIL",)),
       task("CLEAN","Current local-runner claim",owner="Frank"),
       task("UNREVIEWED","No receipt",owner="Grace"),
       task("SELFREVIEW","Same reviewer",owner="Heidi"),
    ],[
        receipt("R-SELF","SELF",agent="Alice",origin="self_reported"),
        receipt("R-STALE","STALE",agent="Bob",commit=OLD),
        receipt("R-FAIL","FAIL",agent="Carol",checks=[{"name":"unit","exit_code":7,"elapsed_ms":5,"log_sha256":LOG_HASH,"argv":["python","-c","raise SystemExit(7)"]}]),
        receipt("R-MISSING","MISSING",agent="Dave"),
        receipt("R-BLOCK","BLOCK",agent="Eve"),
        receipt("R-CLEAN","CLEAN",agent="Frank",reviewer="Independent"),
        receipt("R-SELFREVIEW","SELFREVIEW",agent="Heidi",reviewer="Heidi")
    ])
    # A malicious-looking title must render as literal data, never as DOM.
    xss = copy.deepcopy(clean)
    xss["project"]["name"] = '<img src="https://example.invalid/synthetic-xss" onerror="window.__QA_PWNED=1">'
    xss["tasks"][0]["title"] = '<svg onload="window.__QA_PWNED=1"><a href="javascript:window.__QA_PWNED=2">QA literal</a></svg>'
    xss["receipts"][0]["checks"][0]["argv"] = ["echo","<img onerror='window.__QA_PWNED=3' src='https://example.invalid/arg'>","$(touch SHOULD_NOT_EXECUTE)"]
    malformed={}
    def mutate(name, transform):
      x=copy.deepcopy(clean); transform(x); malformed[name]=x
    mutate("bad-version",lambda x:x.update(schema_version=2))
    mutate("wrong-task-type",lambda x:x.update(tasks={}))
    mutate("empty-task-id",lambda x:x["tasks"][0].update(id=""))
    mutate("bad-project-commit",lambda x:x["project"].update(commit="not-a-commit"))
    mutate("duplicate-task",lambda x:x["tasks"].append(copy.deepcopy(x["tasks"][0])))
    mutate("duplicate-receipt",lambda x:x["receipts"].append(copy.deepcopy(x["receipts"][0])))
    mutate("duplicate-check",lambda x:x["receipts"][0]["checks"].append(copy.deepcopy(x["receipts"][0]["checks"][0])))
    mutate("dangling-dep",lambda x:x["tasks"][0].update(depends_on=["UNKNOWN"]))
    mutate("self-dep",lambda x:x["tasks"][0].update(depends_on=["TASK-01"]))
    mutate("cycle",lambda x:(x["tasks"][0].update(depends_on=["TASK-02"]),x["tasks"].append(task("TASK-02","Cycle",deps=["TASK-01"]))))
    mutate("unknown-task",lambda x:x["receipts"][0].update(task_id="UNKNOWN"))
    mutate("unknown-origin",lambda x:x["receipts"][0].update(origin="signed_verified"))
    mutate("foreign-agent",lambda x:x["receipts"][0].update(agent="outsider"))
    mutate("bad-check-hash",lambda x:x["receipts"][0]["checks"][0].update(log_sha256="123"))
    mutate("wrong-exit-type",lambda x:x["receipts"][0]["checks"][0].update(exit_code="0"))
    mutate("boolean-exit",lambda x:x["receipts"][0]["checks"][0].update(exit_code=False))
    mutate("negative-duration",lambda x:x["receipts"][0]["checks"][0].update(elapsed_ms=-1))
    mutate("wrong-argv",lambda x:x["receipts"][0]["checks"][0].update(argv="echo shell"))
    mutate("duplicate-required-check",lambda x:x["tasks"][0].update(required_checks=["unit","unit"]))
    mutate("proto-pollution",lambda x:x.update(__proto__={"tampered":True}))
    return {"clean":clean,"mixed":mixed,"xss":xss,**malformed}

if __name__=="__main__":
    out=Path(__file__).parent/"fixtures"
    out.mkdir(exist_ok=True)
    for name,obj in make().items():
        (out/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"same.log").write_bytes(LOG)
    (out/"different.log").write_bytes(LOG+b"altered\n")
    print("generated",len(make()),"synthetic fixtures")
