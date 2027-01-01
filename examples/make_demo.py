"""Create deterministic, entirely fictional handoff bundles (no real checks run)."""
import json
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve().parent
CURRENT = "a" * 40
OLD = "b" * 40

def check(name, code, text):
    return {
        "name": name, "exit_code": code, "elapsed_ms": 18,
        "log_sha256": sha256(text).hexdigest(), "argv": ["python", "-m", "unittest"],
    }

def task(name, title, owner, deps=None, checks=None):
    return dict(id=name, title=title, owner=owner, depends_on=deps or [],
                required_checks=checks or ["unit"])

def receipt(name, task_id, agent, commit, checks, reviewer=None):
    res = {"id": name, "task_id": task_id, "agent": agent, "commit": commit,
           "origin":"self_reported", "checks": checks}
    if reviewer: res["reviewer"] = reviewer
    return res

def main():
    log = b"SYNTHETIC demonstration only, not an execution record.\n"
    demo = {
        "schema_version": 1,
        "project": {"name": "Example: small notes app (fictional)", "commit": CURRENT},
        "tasks": [
            task("T-01", "Parser", "Agent A"),
            task("T-02", "Offline storage", "Agent B"),
            task("T-03", "Keyboard navigation", "Agent C"),
            task("T-04", "Integration", "Coordinator", ["T-01", "T-02", "T-03"]),
            task("T-05", "Docs", "Agent D", checks=["docs"]),
        ],
        "receipts": [
            receipt("R-01", "T-01", "Agent A", CURRENT, [check("unit", 0, log)], "Agent QA"),
            receipt("R-02", "T-02", "Agent B", OLD, [check("unit", 0, log)], "Agent QA"),
            receipt("R-03", "T-03", "Agent C", CURRENT, [check("unit", 1, b"Fictional failure\n")], "Agent QA"),
            receipt("R-04", "T-04", "Coordinator", CURRENT, [check("unit", 0, log)], "Coordinator"),
        ],
    }
    (HERE/"demo.json").write_text(json.dumps(demo, indent=2)+"\n",encoding="utf-8")
    (HERE/"DEMO_NOTION.md").write_text("This fenced JSON is intentionally fictional. Copy the entire block into HandoffLens.\n\n\x60\x60\x60json\n"+json.dumps(demo, indent=2)+"\n\x60\x60\x60\n",encoding="utf-8")
    (HERE/"demo-log.txt").write_bytes(log)
    print("Fictional demo: five tasks, four claims; expected stale, failed, blocked, self-review and missing; a matching log is still not proof.")
if __name__=="__main__": main()
