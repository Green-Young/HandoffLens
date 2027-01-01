# HandoffLens

**Review agent handoffs, not promises.** See what's missing, stale, failed, or ready for human review across your ChatGPT, Codex, Claude, Gemini, or any other coding-agent workflow.

HandoffLens is a small, local-first review board for multi-agent coding tasks. Copy a structured handoff from Notion or another task tracker, review required checks and dependencies against the current commit, and optionally compare an evidence-log hash or generate records using the local CLI.

No cloud account. No model API. No uploading your repository. No automated merges.

[中文说明](README.zh-CN.md) · [Receipt format](docs/FORMAT.md) · [CLI guide](CLI.md) · [Product brief](PRODUCT_REQUIREMENTS.md) · [Why this exists](docs/WHY.md)

## Try it in 30 seconds

1. Download or clone this repository; open **`index.html`** locally in a modern browser (Edge or Chrome recommended).
2. Load the fictional demo. Select a failing or stale task and see what must be reviewed.
3. Import [examples/demo.json](examples/demo.json), or paste the fenced JSON from [examples/DEMO_NOTION.md](examples/DEMO_NOTION.md). Choose [examples/demo-log.txt](examples/demo-log.txt) against the appropriate check to compare its digest. The sample claims are explicitly fictional.

### Run actual synthetic checks

If you have Python 3.10+ and Git, run this from the HandoffLens directory:

```sh
python examples/live_demo.py --out ./handofflens-demo-results
```

The command creates a temporary synthetic Git repo, performs actual successful and intentionally failing checks, changes the revision, produces a bundle, verifies one selected log locally, and removes the temporary repo. Import the generated `bundle.json`; inspect past revision, failed check and dependency states. The folder must not exist yet, and this demo does not read your own project.

## Use it with your own agents

- Freeze task IDs, owners, dependencies, required check names and the full current commit.
- Ask agents to return structured handoff records, for example by pasting a task prompt into the agent or a Notion task.
- Import a bundle from a file or a single fenced JSON block. Inspect missing checks, failures, older receipts, self-review and unresolved dependencies. Review evidence before accepting work.
- If you need a local observation, run an explicitly trusted command with the optional CLI in a clean Git checkout. See [CLI.md](CLI.md) for syntax, privacy limits, and verification.

## What it is not

HandoffLens does not launch models, connect automatically to Notion, authorize agents, prove that claims are truthful, or execute imported commands. A receipt marked `local_runner` may be fabricated or modified, and reviewer names are not authenticated. A matching log hash establishes byte equality against the claimed digest, not execution or code quality. The CLI executes an explicitly supplied command, not a sandbox. Use an isolated trusted checkout, and keep raw logs private.

[Security and privacy](SECURITY.md) · [MIT license](LICENSE)

## Contributing

Reproducible synthetic bug reports and real workflow feedback are welcome. Please do not attach private repositories, credentials, customer material, or raw agent logs. See the issue templates. If HandoffLens saves you time, a Star is appreciated.
