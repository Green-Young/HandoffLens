# HandoffLens · 多 Agent 交接验收台

**别只相信 Agent 说的“做完了”。** 不同 AI 协作时，看清任务有没有交接、测试是否失败、结果是否已经过期，以及有哪些证据值得人工复核。

HandoffLens 是离线优先的交接验收工具，可以读取从 Notion 等任务管理工具复制的结构化 JSON。它不替代 Git 或 Notion，不启动模型，不自动合并，也不上传源码。

[English README](README.md) · [数据格式](docs/FORMAT.md) · [命令行教程](CLI.md) · [产品需求](PRODUCT_REQUIREMENTS.md) · [隐私与安全](SECURITY.md)

![HandoffLens 任务清单与失败检查](docs/images/handofflens-v03-zh.png)

*v0.3 在 Windows Edge 实际运行的虚构示例，没有真实客户数据。[新建项目](docs/images/handofflens-v03-create-zh-1440.png) · [模拟31分钟快照提醒](docs/images/handofflens-v03-freshness-zh.png)。*

## 30 秒体验

1. 下载或克隆源码后，在 Edge 或 Chrome 中直接打开 `index.html`。
2. 加载内置虚构示例，点开失败、过期或缺少验收项的任务。
3. 导入 [demo.json](examples/demo.json) 或复制 [DEMO_NOTION.md](examples/DEMO_NOTION.md) 内的完整 JSON 代码块。导入的五任务示例与内置样例不同。点开 T-01 / unit 并手动选择 [示例日志](examples/demo-log.txt) 比对 SHA-256，即使匹配也仍然是虚构自报。

## 运行真正的合成示例

已有 Python 3.10+ 和 Git 时，在项目目录运行：

```sh
python examples/live_demo.py --out ./handofflens-demo-results
```

它会创建一个临时虚构项目，实际跑成功/失败测试，生成旧版本与当次版本的记录、合成日志及 bundle。随后删除临时测试仓库；不会读取你实际的项目。浏览器导入生成的 `bundle.json` 就能看到结果，输出目录需为新的不存在的文件夹。

## 实际使用

- 点击「新建项目」填写项目名称、完整 Git commit、可选 tree、任务 ID、负责人、依赖与必要检查，无需手写 JSON；阅读并确认替换提醒后冻结并打开，随时导出。也可以导入已有清单。浏览器不会访问你的 Git 仓库。在项目目录中可执行 git rev-parse HEAD 查看完整提交哈希，执行 git rev-parse "HEAD^{tree}" 查看可选 tree 哈希。
- 将界面的任务交接提示词复制到各个已授权的 Agent 或 Notion。
- 导入项目交接包后，用「追加回执」粘贴 Agent 单条回执、数组或唯一 JSON 代码块。预览新增、相同重复项、历史版本及当前冲突，再确认追加。同 ID 内容不同会被拒绝，原状态不变。
- 使用「导出交接包」保存已校验 JSON。文件含原始任务与回执字段，分享前请排查敏感文本；不包含所选日志字节、新选择的本地日志路径或临时匹配状态。重新导入需重新核对日志。
- 「离线快照」显示基准本地创建/导入时间以及最后追加记录时间；基准超过30分钟提醒核对最新 Git 版本和回执。追加回执不重置基准年龄，不代表已同步 Notion 或 Git。
- 检查失败、过期、重复提交、自审、缺失检查与依赖。不完整的本地运行记录不能解除下游依赖阻塞；明确提供的原始 argv 会与声明的 SHA-256 比较。这不证明 Agent 身份或实际执行。
- 如果需要记录真实的一次本地检查，使用 Python CLI 显式执行你信任的命令；同一任务有多个不同检查时，先用 CLI 的 combine 将同一提交/树/Agent 的不同检查组合成一份记录，再导入；多个当前回执会显示为冲突。命令行说明见 [CLI.md](CLI.md)。

## 本地验收

安装 Python 3.10+ 和 Node.js 后，在项目根目录执行 `python tests/run_all.py`。默认执行真实临时 Git 仓库、CLI 与浏览器核心逻辑测试。若本机已有 Playwright 和 Chromium 系浏览器，可添加 `--browser` 实测 DOM；默认测试不能证明实际浏览器界面已测。

## 特别注意

导入的 Agent 自报、`local_runner` 字段、审核者姓名均不证明真实性。日志哈希匹配只说明所选日志与记录所写摘要一致，不证明测试真实执行或代码质量。CLI不是沙箱，必须确认你显式执行的命令，建议使用隔离工作区。

本项目没有默认联网、模型费用或账号要求；不包含 Notion 实时自动同步。报告问题时请用合成样例，不上传客户数据、原始日志、账号或密钥。如果项目对你有帮助，欢迎 Star。


## 版本对齐与实际测试质量

- [只读 Git 工作树快照对比](docs/CLI_SNAPSHOT.md)：显式选择工作副本，核对完整 commit/tree 与干净状态；不是签名、实时同步或自动合并。
- [验收清单与弱测试对比](docs/ACCEPTANCE_CHECKLIST.md)：运行实际合成案例，检查为何退出码为零不等于功能正确。
