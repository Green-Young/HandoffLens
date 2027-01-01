"""Actual synthetic weak-test/behavior-test regression, no model services."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class QualityDemo(unittest.TestCase):
    def test_same_revision_weak_exit_passes_but_behavior_fails(self):
        with tempfile.TemporaryDirectory(prefix="handofflens-quality-qa-") as directory:
            output = Path(directory) / "new-output"
            subprocess.run([sys.executable, str(ROOT / "examples/test_quality_demo.py"),
                            "--out", str(output)], check=True, timeout=120)
            bundle = json.loads((output / "bundle.json").read_text(encoding="utf-8"))
            receipts = {receipt["task_id"]: receipt for receipt in bundle["receipts"]}
            self.assertEqual(set(receipts), {"WEAK", "NEGATIVE"})
            for task, expected_exit, log_name in [
                ("WEAK", 0, "weak-log.txt"), ("NEGATIVE", 4, "negative-log.txt")
            ]:
                receipt = receipts[task]
                self.assertEqual(receipt["commit"], bundle["project"]["commit"])
                self.assertEqual(receipt["tree"], bundle["project"]["tree"])
                self.assertTrue(receipt["repo_unchanged"])
                check = receipt["checks"][0]
                self.assertEqual(check["exit_code"], expected_exit)
                self.assertTrue(check["output_complete"])
                self.assertEqual(check["log_sha256"], hashlib.sha256(
                    (output / log_name).read_bytes()).hexdigest())
            if shutil.which("node"):
                javascript = """
const fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const [page,bundle]=process.argv.slice(1);
const html=fs.readFileSync(page,'utf8'),script=html.slice(html.indexOf('<script>')+8);
const start=script.indexOf('window.HandoffLens=Object.freeze('),end=script.indexOf(');',start);
assert(start>=0&&end>start);
const context=vm.createContext({window:{},TextEncoder,crypto:crypto.webcrypto});
vm.runInContext(script.slice(0,end+2),context);
const api=context.window.HandoffLens;
const input=api.parseBundle(fs.readFileSync(bundle,'utf8'));
const states=Object.fromEntries(api.analyze(input).map(x=>[x.task.id,x.status]));
assert.deepEqual(states,{WEAK:'evidence',NEGATIVE:'failed',MERGE:'blocked'});
console.log('Actual UI core',JSON.stringify(states));
"""
                subprocess.run(["node", "-e", javascript, str(ROOT / "index.html"),
                                str(output / "bundle.json")], check=True, timeout=30)
            else:
                print("Node absent: actual UI-state assertion not run.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
