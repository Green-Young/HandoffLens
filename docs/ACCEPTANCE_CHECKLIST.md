# Review the test, not only the receipt

A green exit code is not proof that a test would catch the bug you care about.
HandoffLens intentionally reports attached evidence rather than certifying test
quality. It never reads your test coverage automatically.

## Before accepting an agent handoff

- Freeze the specific behavior: state one real input and expected output, plus
  relevant failure or boundary cases.
- Ask the agent to record the exact test names, actual pass/fail counts, and
  anything skipped or not run. Ask for a minimal counterexample where relevant.
- Check that the test executes the changed behavior and its assertions would fail
  if that behavior were incorrect. Do not treat an import-only check or an
  always-true assertion as proof of correctness.
- Request independent review of the test design, not just another run of the
  same test. Keep conflicting evidence and old versions visible.
- Compare a selected local log if useful, but remember that the hash confirms bytes
  only, not the coverage, execution or authenticity of the result.

## Reproducible fictional demonstration

Run from the project directory (Python 3.10+ and Git):

```sh
python examples/test_quality_demo.py --out ./handofflens-quality-demo
```

The example makes a deliberately faulty synthetic pricing function. The first
test imports the module and exits with 0 without testing the discount. The second
checks that a price of 100 discounted by 10% is 90, but gets 100 and exits with 4.
Both observations are recorded against the same Git commit/tree by the actual
CLI. The example does not modify any existing repository or access the network.
The output directory must not already exist.

Open the generated `bundle.json` in `index.html`: one task has evidence
attached, the behavioral test fails, and the downstream review is blocked.
The intentionally weak test is not labelled independently verified, and the
tool does not claim to identify all weak assertions. Use the checklist when
choosing what checks to require.

## 中文：不要只验收“测试通过”

- 先说明具体行为、输入、预期输出，以及重要异常和边界。
- 要求 Agent 列出实际运行的测试、失败与跳过项，必要时给出最小反例。
- 检查测试是否真实调用被改动的功能，以及功能错误时断言是否会失败。
- 让独立审阅者审查测试设计，而不是重复运行同一条不充分的测试。
- 日志哈希一致只证明字节匹配，不证明执行、覆盖率或来源真实。

上面的合成案例会用实际命令行生成相同 Git 版本的两份记录：
只导入模块的弱检查返回 0，检查实际折扣行为的测试返回 4。
在 HandoffLens 中导入 bundle 后，下游验收会被失败的必要检查阻塞。
没有使用真实项目数据，不会自动访问网络。
