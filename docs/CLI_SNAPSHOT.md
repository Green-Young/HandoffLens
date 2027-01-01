# Read-only Git snapshot comparison / 只读 Git 快照对比

Use this command before freezing the target commit/tree in HandoffLens or comparing
multiple agents' explicitly chosen worktrees. It does not start agents or run tests.

```sh
python3 handofflens.py snapshot --repo "../project"
python3 handofflens.py snapshot --repo "../agent-a" --repo "../agent-b"
python3 handofflens.py snapshot --repo "../agent-a" --expected-commit <full-commit> --expected-tree <full-tree>
```

Replace the angle-bracket placeholders with exact full 40- or 64-character Git
object IDs (without brackets). On Windows use your installed `python` or
`py -3`. Each supplied path must be in a trusted Git worktree, never an
untrusted checkout with unknown Git configuration. The tool probes only the
selected roots (up to 16, no duplicates); it never auto-discovers other worktrees.

Output is JSON to stdout. Each row's `selection` is the 1-based order of the
paths you supplied. Copy its full `commit` and `tree` into the project form.
Rows include `clean`, and two expected-hash comparisons only when supplied
(otherwise null). The aggregate reports whether all commits/trees match one
another and whether every selected checkout is clean and aligned with every
supplied expectation. Matching tree hashes alone do not mean matching commits.

- Exit 0: all selected worktrees were clean and aligned by these observations.
- Exit 1: dirty checkout, version divergence or explicit expected hash mismatch;
  the report is still printed.
- Exit 2: invalid input, duplicate selection, unsupported index state,
  Git probe failure or changing sequential observations; no partial JSON emitted.

The existing strict snapshot probe rejects hidden index flags, submodules and
replace refs. Each selected checkout is checked twice, but observations are
sequential rather than atomic. They can become stale immediately. No path,
branch name, filename, raw Git output or log is exported. Full commit/tree
hashes can still reveal revision information; share only when authorized.
The report is a local observation, **not** a receipt, a test result, a signature
or proof that tests ran. It cannot be imported as a HandoffLens receipt.

## 中文

仅核对明确传入的工作树，不自动扫描其它工作树，不执行新测试，不修改
仓库，不联网，不合并。可多次填写 `--repo`，最多16个；输出按输入顺序
编号，提供完整 commit、tree、Git clean 状态和可选的预期哈希比对。
复制准确哈希到项目新建表单；输出不含路径、分支名、文件名、日志。

退出码0表示本次观察均干净且版本对齐；1表示脏工作树、版本不一致或
预期不匹配，仍会输出报告；2表示输入/探测错误，不输出部分报告。
每项观察两次，但不是原子快照：可能随时过期，不代表测试通过或执行证明，
也不是可导入的回执。哈希本身可能透露版本信息，分享前请检查。
仅用于可信仓库。
