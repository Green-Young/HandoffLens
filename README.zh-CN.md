# HandoffLens · 多 Agent 交接验收台

**别只相信 Agent 说的“做完了”。** 不同 AI 协作时，看清任务有没有交接、测试是否失败、结果是否已经过期，以及有哪些证据值得人工复核。

HandoffLens 是离线优先的交接验收工具，可以读取从 Notion 等任务管理工具复制的结构化 JSON。它不替代 Git 或 Notion，不启动模型，不自动合并，也不上传源码。

[English README](README.md) · [数据格式](docs/FORMAT.md) · [命令行教程](CLI.md) · [产品需求](PRODUCT_REQUIREMENTS.md) · [隐私与安全](SECURITY.md)

## 30 秒体验

1. 下载或克隆源码后，在 Edge 或 Chrome 中直接打开 `index.html`。
2. 加载内置虚构示例，点开失败、过期或缺少验收项的任务。
3. 导入 [demo.json](examples/demo.json) 或复制 [DEMO_NOTION.md](examples/DEMO_NOTION.md) 内的完整 JSON 代码块。手动选择对应日志，可比对 [示例日志](examples/demo-log.txt) 的 SHA-256。示例记录不是真实执行证据。

## 运行真正的合成示例

已有 Python 3.10+ 和 Git 时，在项目目录运行：

```sh
python examples/live_demo.py --out ./handofflens-demo-results
```

它会创建一个临时虚构项目，实际跑成功/失败测试，生成旧版本与当次版本的记录、合成日志及 bundle。随后删除临时测试仓库；不会读取你实际的项目。浏览器导入生成的 `bundle.json` 就能看到结果，输出目录需为新的不存在的文件夹。

## 实际使用

- 先确定任务负责人、依赖、必须通过的检查与待审查 Git commit。
- 将界面的任务交接提示词复制到各个已授权的 Agent 或 Notion。
- 收集各自的结构化记录并导入，检查失败、过期、重复提交、自审、缺失检查与依赖是否未准备。
- 如果需要记录真实的一次本地检查，使用 Python CLI 显式执行你信任的命令；命令行说明见 [CLI.md](CLI.md)。

## 特别注意

导入的 Agent 自报、`local_runner` 字段、审核者姓名均不证明真实性。日志哈希匹配只说明所选日志与记录所写摘要一致，不证明测试真实执行或代码质量。CLI不是沙箱，必须确认你显式执行的命令，建议使用隔离工作区。

本项目没有默认联网、模型费用或账号要求；不包含 Notion 实时自动同步。报告问题时请用合成样例，不上传客户数据、原始日志、账号或密钥。如果项目对你有帮助，欢迎 Star。
