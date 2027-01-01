"""Run local HandoffLens verification; no package installation or network access.

Use --browser only when Playwright and an existing Chromium-family browser
are available. Set HANDOFFLENS_CHROMIUM to that browser executable if needed.
"""
from pathlib import Path
import argparse, subprocess, os, sys, shutil

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--browser", action="store_true", help="also require actual browser checks")
    args = p.parse_args()
    env = dict(os.environ, HANDOFFLENS_UI=str(ROOT / "index.html"),
               HANDOFFLENS_CLI=str(ROOT / "handofflens.py"), HANDOFFLENS_PYTHON=sys.executable)
    steps = [
        ("CLI development tests", [sys.executable, "-m", "unittest", "-v", "test_handofflens.py"], ROOT),
        ("Independent CLI tests", [sys.executable, "tests/test_cli_independent.py"], ROOT),
        ("Git snapshot comparison", [sys.executable, "tests/test_snapshot_cli.py"], ROOT),
        ("Actual test quality demo", [sys.executable, "tests/test_quality_demo.py"], ROOT),
    ]
    if shutil.which("node"):
        steps += [("Browser core (Node, non-DOM)", ["node","tests/test_ui_core_independent.cjs"], ROOT),
                  ("Independent evidence contract and Python hash parity", ["node","tests/test_security_v02.cjs"], ROOT),
                  ("Actual CLI to browser core integration", [sys.executable,"tests/test_integration.py"], ROOT)]
    else:
        print("Node not found: core and integrated tests NOT RUN", flush=True)
        return 2
    if args.browser:
        env["HANDOFFLENS_REQUIRE_BROWSER"]="1"
        steps.append(("Actual browser DOM (existing Playwright + browser)", [sys.executable,"tests/test_browser_independent.py"], ROOT))
        steps.append(("Independent new project browser adversarial cases", [sys.executable,"tests/test_wizard_security.py"],ROOT))
        steps.append(("Reference delivery browser boundary", [sys.executable,"tests/test_reference_notes.py"], ROOT))
    else:
        print("Actual browser DOM checks NOT RUN (use --browser when available)", flush=True)
    failed = 0
    for name, cmd, cwd in steps:
        print(f"\n== {name} ==", flush=True)
        try:
            r = subprocess.run(cmd, cwd=cwd, env=env, check=False, timeout=600)
            print(f"== {name}: exit {r.returncode} ==", flush=True)
            failed += r.returncode != 0
        except (OSError, subprocess.TimeoutExpired):
            print(f"== {name}: unable to execute ==", flush=True); failed += 1
    return int(bool(failed))

if __name__ == "__main__":
    raise SystemExit(main())
