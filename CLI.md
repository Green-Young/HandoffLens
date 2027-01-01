# HandoffLens local receipt CLI / 本地验收记录命令行

Python 3.10+ and Git are required. There are no Python package dependencies.
The CLI does not start an AI agent, upload files, merge, push or make network requests.
It does not execute commands from a receipt, task manifest, imported JSON or a Notion page.

需要 Python 3.10+ 和 Git，无第三方 Python 依赖。CLI 不启动 AI、不联网、不上传、
不合并、不推送，也不执行导入 JSON 中声明的命令。

## Quick start

Run an explicitly trusted check at the root of a clean, trusted Git worktree.
Choose new paths **outside** that worktree for the receipt and optional output log:

```sh
python3 handofflens.py run --repo ../my-project --task T-1 --agent codex --check unit --out ./receipt.json --log ./private-output.log -- python3 -m unittest
python3 handofflens.py verify --repo ../my-project --receipt ./receipt.json --log ./private-output.log
python3 handofflens.py bundle --manifest ./tasks.json --out ./bundle.json ./receipt.json
```

### Multiple required checks

The dashboard intentionally flags multiple current receipts for one task as a
conflict. If a frozen task requires several checks, run each explicitly against
the same clean commit/tree and then combine compatible records into one receipt
before bundling. For example (substitute your actual test modules):

```sh
python3 handofflens.py run --repo ../my-project --task T-1 --agent codex --check unit --out ./unit.json --log ./unit.log -- python3 -m unittest tests.test_unit
python3 handofflens.py run --repo ../my-project --task T-1 --agent codex --check integration --out ./integration.json --log ./integration.log -- python3 -m unittest tests.test_integration
python3 handofflens.py combine --out ./combined.json ./unit.json ./integration.json
python3 handofflens.py verify --repo ../my-project --receipt ./combined.json --check unit --log ./unit.log
python3 handofflens.py verify --repo ../my-project --receipt ./combined.json --check integration --log ./integration.log
python3 handofflens.py bundle --manifest ./tasks.json --out ./bundle.json ./combined.json
```

Include both unit and integration names in the frozen task's required_checks.
Do not include the original source receipts alongside the combined one in that
bundle; retain them privately if needed. Combine accepts 2–100 explicit source
JSON files from local_runner, the same task/agent/full commit/tree/reviewer,
unique source IDs and nonduplicate check names (up to 100 total). Conflicts
fail with exit 2 instead of choosing a winner. Each check's fields are preserved,
including any previously opted-in raw argv, so inspect before sharing. Neither
imported commands nor log paths are executed or followed by combine. If any
source reports a changed tree, failed check, incomplete output or nonexited
command, the aggregate is not passing verification; multiple nonexited reasons
are represented conservatively as capture_incomplete. A successful combine
operation (exit 0) means only that the records were assembled. It is not an
additional execution, independent validation, or proof of authenticity.

同一任务有多个必需检查时，分别在同一 commit/tree 执行后，使用 combine 合并。
合并拒绝身份、版本、审阅者、检查名称或回执 ID 冲突；保留失败、过期不可混合、
捕获不完整的风险，不执行导入命令。每个日志仍单独用 verify --check 名称选定，
合并成功仅代表 JSON 组合成功，不代表测试通过或真实执行得到认证。只导入合并后的
回执，不要同时把相同任务的原始回执导入，避免冲突；原回执可本地保留。

### Platform and input notes

On Windows, replace `python3` with `python` or `py -3` as installed; run
each command on one line in PowerShell. Use a native executable such as Python,
not a `.cmd` or `.bat` file, as the check command. Paths containing spaces need quotes.
The `--` separator is mandatory: everything after it is the explicit executable
and its arguments. The child runs with no implicit command shell.

在 Windows 中使用本机已安装的 `python` 或 `py -3`，在 PowerShell 单行执行。
建议先用合成项目；外部命令必须由用户明确信任，`--` 后仅传入可执行程序和参数。
`--out` 与可选 `--log` 必须是仓库外、现有真实目录里的新文件，不覆盖已有文件。
运行结束后，在浏览器导入 `bundle.json`；日志只在本地保留，不上传。

A manifest looks like the following (replace the example commit with the full result
of `git -C ../my-project rev-parse HEAD`):

```json
{
  "schema_version": 1,
  "project": {
    "name": "Synthetic sample",
    "commit": "0000000000000000000000000000000000000000"
  },
  "tasks": [
    {
      "id": "T-1",
      "title": "Run unit tests",
      "owner": "codex",
      "depends_on": [],
      "required_checks": ["unit"]
    }
  ]
}
```

Use `bundle ... receipt1.json receipt2.json` for multiple receipts. It also accepts
a manifest with an existing `receipts` array. Bundle assembly preserves stale or
failed records rather than silently dropping them; it does not verify their claims.
A single or combined receipt is an **unsigned record of claims**, not an approval, task completion or proof.
The bundle is limited to 2 MiB, at most 500 tasks, 2,000 receipts, 100 checks per receipt
and 100 argv entries per check, matching the browser validation ceilings. Unknown fields
are refused rather than silently producing an incompatible bundle.
The offline dashboard and local verification are separate.

## What the CLI actually observes

- Before and after execution: full HEAD commit and tree IDs, ordinary Git status
  (tracked plus nonignored untracked files), no unsupported hidden-index flags.
  Leading lowercase flags from `git ls-files -v` (assume-unchanged), skip-worktree,
  replace refs and submodules are refused rather than treated as clean.
- The child process's exit code, monotonic elapsed milliseconds, bounded combined
  stdout/stderr byte count and SHA-256 digest. Default capture limit: 4 MiB.
  `--max-log-bytes` can raise or lower it (up to 64 MiB). On exceeding it the
  check fails; the digest is of the captured prefix, never represented as a full log.
- `--timeout` accepts seconds (default 300). When a timeout or output limit is hit,
  the result is incomplete and the CLI fails, even if the process previously
  printed a PASS. POSIX process groups are terminated; on Windows direct child
  process termination is best effort. This is not a sandbox and cannot guarantee
  termination of escaped descendant processes.
- Git mutation, deleted repo, post-run Git probe failure, or a dirty snapshot
  makes `repo_unchanged` false even when the test process exits zero. The CLI
  returns failure. The raw process code is kept in the receipt.
- `verify` compares the supplied local worktree's clean HEAD and tree with
  the recorded original, validates record structure and recorded status, and
  optionally hashes a selected local log. For an imported receipt with several
  checks, use `--check NAME` to select which log is compared. No selected log
  explicitly prints NOT CHECKED; it is not silently treated as a matched log.

## Privacy and limitations / 隐私与边界

- Default receipts redact command arguments and arbitrary executable names. Common
  executable names may remain; exact argv digest and argument count remain visible.
  Use `--record-argv` only if you explicitly need full arguments and know they
  contain no secrets, private paths or personal data. Avoid putting secrets in
  command lines in the first place. A digest is not a confidentiality guarantee.
- Without `--log`, raw command output is not persisted or printed by the CLI.
  With it, raw captured bytes are written only to the explicitly named new local
  log. The log may contain sensitive output: inspect before sharing. The CLI
  applies no automatic redaction to a requested raw log.
- Inputs/outputs are local; user-supplied manifest and identifier fields may
  themselves contain private information. Use aliases and synthetic examples,
  and inspect all JSON before posting to Notion or uploading.
- The child receives a minimal environment of common OS, PATH, locale and home/temp
  values rather than arbitrary environment variables. This is not isolation:
  the explicit command can still access files, credentials, the network and
  other processes using the user's permissions. Use only trusted repositories
  and trusted commands (Git may apply repository filters).
- Before/after Git checks do not monitor temporary edits that are reverted before
  the second check, ignored files, changed external dependencies, commands' other
  side effects or a hostile/forged Git repository. The receipt is not signed,
  may be forged, and matching digests cannot prove an execution actually occurred.
  Verify in a separate trusted environment when evidence matters.
- New output files never follow a final-component symlink; the destination must
  not exist and parent must be a real directory. Use trusted directories without
  concurrent path manipulation. An interrupted command or a file-system failure
  may leave a reserved empty/partial output file; choose a new file or inspect and
  remove your own incomplete output manually.
- A receipt states one observed output, not that tests cover all requirements.
  A successful verification is local consistency only, never cryptographic
  provenance, independent review or a release authorization.

默认不记录完整参数及原始日志。只有显式指定 `--log` 才写原始本地日志，
显式 `--record-argv` 才保留完整参数。哈希相符仅表示选中文件字节与记录一致；
未签名 JSON 可被伪造，不保证测试独立执行、覆盖率、隐私或安全性。测试命令不是
沙箱：应仅选择可信项目和可信命令；命令本身仍可能使用用户权限、修改文件或联网。
Git 只做执行前后状态对照，无法发现期间修改再还原、被 Git 忽略的文件或其他副作用。

## Exit codes

| CLI exit | Meaning |
|---|---|
| 0 | Operation succeeded; for run: child exited zero, capture complete, before/after Git consistent |
| 1 | Check failed, incomplete/timed out, dirty/stale after execution, or verification mismatch |
| 2 | Invalid input, unsafe output, unsupported Git state or failed local setup/probe |
| 130 | User interrupted |

In a run receipt, `checks[].exit_code` records the actual child's code if it
completed, or a synthetic code 124 (timeout), 125 (capture failure/limit), 127
(launch failure). Inspect `command_status` and `output_complete`: explicit
failure and incomplete capture are not passing checks.

## Tests

```sh
python3 -m unittest -v test_handofflens.py
```

The integration suite creates temporary synthetic local Git repositories and
calls the CLI process. It does not require external APIs. Linux was actually
tested; Windows compatibility is by portable implementation until separate
Windows tests have been run.


## Version alignment and test quality

- [Read-only Git snapshot comparison](docs/CLI_SNAPSHOT.md) checks explicit trusted worktrees for revision alignment and clean status; not a signature, live sync, or an automatic merge.
- [Acceptance checklist and weak-test example](docs/ACCEPTANCE_CHECKLIST.md) demonstrates why a zero exit code alone does not prove correctness.
