"""Create synthetic local evidence using the actual HandoffLens CLI, not model claims.

Run with Python 3.10+ and Git. Writes a new directory specified by --out.
It uses a temporary synthetic repository and explicitly selected test commands.
"""
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path

def command(cwd, *argv, expected=0):
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, check=False)
    if result.returncode != expected:
        raise RuntimeError(f"Unexpected exit {result.returncode}, expected {expected}: {result.stderr}")
    return result.stdout.strip()

def create_demo(out):
    out.mkdir(parents=True, exist_ok=False)
    cli = Path(__file__).resolve().parents[1] / "handofflens.py"
    if not cli.is_file():
        raise FileNotFoundError("HandoffLens CLI must be beside the examples directory")
    with tempfile.TemporaryDirectory(prefix="handofflens-fixture-") as tmp:
        repo = Path(tmp)
        command(repo, "git", "init", "-q")
        command(repo, "git", "config", "user.name", "Synthetic Example")
        command(repo, "git", "config", "user.email", "example@invalid.example")
        (repo / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        command(repo, "git", "add", "app.py")
        command(repo, "git", "commit", "-qm", "Demo baseline")
        before = command(repo, "git", "rev-parse", "HEAD")
        old_receipt = out / "old-receipt.json"
        command(repo, sys.executable, str(cli), "run", "--repo", str(repo), "--task", "T-02",
                "--agent", "Synthetic runner B", "--check", "unit", "--out", str(old_receipt),
                "--", sys.executable, "-B", "-c", "from app import add; assert add(2,2)==4")
        (repo / "app.py").write_text("def add(a, b):\n    return a + b\n\nVERSION = 2\n", encoding="utf-8")
        command(repo, "git", "add", "app.py")
        command(repo, "git", "commit", "-qm", "Demo revision")
        current = command(repo, "git", "rev-parse", "HEAD")
        passed = out / "pass-receipt.json"
        failed = out / "fail-receipt.json"
        log = out / "pass-log.txt"
        command(repo, sys.executable, str(cli), "run", "--repo", str(repo), "--task", "T-01",
                "--agent", "Synthetic runner A", "--check", "unit", "--out", str(passed),
                "--log", str(log), "--", sys.executable, "-B", "-c",
                "from app import add; assert add(2,3)==5; print('Synthetic check passed')")
        # CLI must emit a failed receipt yet report nonzero process exit.
        proc = subprocess.run([sys.executable, str(cli), "run", "--repo", str(repo), "--task", "T-03",
                "--agent", "Synthetic runner C", "--check", "unit", "--out", str(failed),
                "--", sys.executable, "-B", "-c", "raise SystemExit(7)"], cwd=repo, capture_output=True, text=True)
        if proc.returncode == 0 or not failed.is_file():
            raise RuntimeError("Failed check was not represented as a failed receipt.")
        manifest = {
            "schema_version": 1, "project": {"name": "Synthetic notes utility with real test runs", "commit": current},
            "tasks": [
                {"id":"T-01","title":"Addition test","owner":"Synthetic runner A","depends_on":[],"required_checks":["unit"]},
                {"id":"T-02","title":"Old-revision test","owner":"Synthetic runner B","depends_on":[],"required_checks":["unit"]},
                {"id":"T-03","title":"Intentional failure","owner":"Synthetic runner C","depends_on":[],"required_checks":["unit"]},
                {"id":"T-04","title":"Integration review","owner":"Reviewer","depends_on":["T-01","T-02","T-03"],"required_checks":["integration"]},
            ],
            "receipts": [],
        }
        mf = out / "manifest.json"
        mf.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
        bundle = out / "bundle.json"
        command(repo, sys.executable, str(cli), "bundle", "--manifest", str(mf), "--out", str(bundle), str(passed), str(old_receipt), str(failed))
        if current == before: raise RuntimeError("synthetic Git revisions unexpectedly equal")
        # Verify against actual current repo; selection of byte-identical log is explicit.
        command(repo, sys.executable, str(cli), "verify", "--repo", str(repo), "--receipt", str(passed), "--log", str(log))
        print("Local synthetic demo pass: real successful check, real failure, stale earlier commit, integration with unresolved dependencies.")
        print("Open index.html and import bundle.json; select pass-log.txt to compare its digest.")
        print("The temporary demo repo is now discarded; imported receipts remain claims, not proof.")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="new folder for fictional local evidence")
    args=parser.parse_args()
    create_demo(args.out.expanduser().absolute())
if __name__=="__main__": main()
