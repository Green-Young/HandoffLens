"""Show why a zero exit code is not proof that an acceptance test is useful.

Runs only a temporary fictional pricing repository, using the actual HandoffLens
CLI. The bug is intentional. The generated bundle contains no real project data.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def run(cwd: Path, *args: str, expected: int = 0) -> str:
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                            check=False, timeout=60)
    if result.returncode != expected:
        raise RuntimeError(f"Synthetic command returned {result.returncode}, expected {expected}.")
    return result.stdout.strip()


def create_demo(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=False)
    cli = Path(__file__).resolve().parents[1] / "handofflens.py"
    with tempfile.TemporaryDirectory(prefix="handofflens-quality-") as tmp:
        repo = Path(tmp)
        run(repo, "git", "init", "-q")
        run(repo, "git", "config", "user.name", "Fictional Test Runner")
        run(repo, "git", "config", "user.email", "example@invalid.example")
        # Deliberate bug: a 10% discount is ignored. All prices are synthetic.
        (repo / "pricing.py").write_text(
            "def discounted(price, percent):\n    return price\n", encoding="utf-8")
        run(repo, "git", "add", "pricing.py")
        run(repo, "git", "commit", "-qm", "Deliberately flawed synthetic pricing")
        commit = run(repo, "git", "rev-parse", "HEAD")
        tree = run(repo, "git", "rev-parse", "HEAD^{tree}")
        weak, negative = out / "weak.json", out / "negative.json"
        weaklog, negativelog = out / "weak-log.txt", out / "negative-log.txt"
        common = (sys.executable, str(cli), "run", "--repo", str(repo))
        run(repo, *common, "--task", "WEAK", "--agent", "Synthetic smoke runner",
            "--check", "import-only", "--out", str(weak), "--log", str(weaklog),
            "--", sys.executable, "-B", "-c",
            "import pricing; print('Import succeeds, but discount behavior was never checked')")
        run(repo, *common, "--task", "NEGATIVE", "--agent", "Synthetic acceptance runner",
            "--check", "discount-behavior", "--out", str(negative), "--log", str(negativelog),
            "--", sys.executable, "-B", "-c",
            "from pricing import discounted; import sys; "
            "actual=discounted(100,10); print('expected=90 actual='+str(actual)); "
            "sys.exit(0 if actual==90 else 4)", expected=1)
        weak_result = json.loads(weak.read_text(encoding="utf-8"))
        negative_result = json.loads(negative.read_text(encoding="utf-8"))
        assert weak_result["checks"][0]["exit_code"] == 0
        assert negative_result["checks"][0]["exit_code"] == 4
        assert weak_result["commit"] == negative_result["commit"] == commit
        assert weak_result["tree"] == negative_result["tree"] == tree
        manifest = {
            "schema_version": 1,
            "project": {"name": "Fictional pricing: passing is not adequate testing",
                        "commit": commit, "tree": tree},
            "tasks": [
                {"id": "WEAK", "title": "Import-only smoke check",
                 "owner": "Synthetic smoke runner", "depends_on": [],
                 "required_checks": ["import-only"]},
                {"id": "NEGATIVE", "title": "Check actual discount behavior",
                 "owner": "Synthetic acceptance runner", "depends_on": [],
                 "required_checks": ["discount-behavior"]},
                {"id": "MERGE", "title": "Human release review", "owner": "Synthetic reviewer",
                 "depends_on": ["WEAK", "NEGATIVE"], "required_checks": ["review"]},
            ],
            "receipts": [],
        }
        manifest_path = out / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        bundle = out / "bundle.json"
        run(repo, sys.executable, str(cli), "bundle", "--manifest", str(manifest_path),
            "--out", str(bundle), str(weak), str(negative))
        run(repo, sys.executable, str(cli), "verify", "--repo", str(repo),
            "--receipt", str(weak), "--log", str(weaklog))
        print("Same synthetic revision: import-only check declared exit 0; behavioral check declared exit 4.")
        print("Import bundle.json in HandoffLens; the weak check has evidence attached,")
        print("the behavioral check failed, and the downstream review remains blocked.")
        print("This demonstrates test adequacy is not established by exit code or log hash.")
        print("Temporary project discarded. No actual project or network was used.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    args = parser.parse_args()
    create_demo(args.out.expanduser().absolute())


if __name__ == "__main__":
    main()
