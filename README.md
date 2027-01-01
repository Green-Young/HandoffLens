# HandoffLens

**Review agent handoffs, not promises.** See what's missing, stale, failed, or ready for human review across your ChatGPT, Codex, Claude, Gemini, or any other coding-agent workflow.

HandoffLens is a small, local-first review board for multi-agent coding tasks. Copy a structured handoff from Notion or another task tracker, review required checks and dependencies against the current commit, and optionally compare an evidence-log hash or generate records using the local CLI.

No cloud account. No model API. No uploading your repository. No automated merges.

[中文说明](README.zh-CN.md) · [Receipt format](docs/FORMAT.md) · [CLI guide](CLI.md) · [Product brief](PRODUCT_REQUIREMENTS.md) · [Why this exists](docs/WHY.md)

![HandoffLens in action: task ledger and failed check detail](docs/images/handofflens-v03-en.png)

*Actual Windows Edge screenshot of the v0.3 fictional demo; no real client data. [New project](docs/images/handofflens-v03-create-en-1440.png) · [Simulated 31-minute snapshot warning](docs/images/handofflens-v03-freshness-en.png).*

## Try it in 30 seconds

1. Download or clone this repository; open **`index.html`** locally in a modern browser (Edge or Chrome recommended).
2. Load the fictional demo. Select a failing or stale task and see what must be reviewed.
3. Import [examples/demo.json](examples/demo.json), or paste the fenced JSON from [examples/DEMO_NOTION.md](examples/DEMO_NOTION.md). The imported five-task demo is separate from the built-in sample. Select T-01 / unit and choose [examples/demo-log.txt](examples/demo-log.txt) to compare its digest. Even a match remains a fictional self-report.

### Run actual synthetic checks

If you have Python 3.10+ and Git, run this from the HandoffLens directory:

```sh
python examples/live_demo.py --out ./handofflens-demo-results
```

The command creates a temporary synthetic Git repo, performs actual successful and intentionally failing checks, changes the revision, produces a bundle, verifies one selected log locally, and removes the temporary repo. Import the generated `bundle.json`; inspect past revision, failed check and dependency states. The folder must not exist yet, and this demo does not read your own project.

## Use it with your own agents

- Click **New project** to enter the project name, exact current full Git commit (optional tree), tasks, owners, dependencies and required check names. Freeze and open only after reviewing the replacement warning. Or import an existing manifest. No repository access is required by the viewer; exported JSON preserves the portable manifest. In your Git project directory, obtain the commit with "git rev-parse HEAD" and the optional tree with git rev-parse "HEAD^{tree}".
- Ask agents to return structured handoff records, for example by pasting a task prompt into the agent or a Notion task.
- Import a project bundle, then use **Append receipts** to paste one receipt, an array, or one JSON fence from an agent. Preview additions, exact duplicates, history and conflicts, then apply explicitly. A reused ID with different content rejects the append without modifying the old bundle.
- Use **Export bundle** to save validated JSON. It contains imported task and receipt fields, so inspect sensitive text before sharing. It never contains locally selected log bytes, newly selected log paths or temporary hash matches. Re-importing clears those matches; compare logs again if needed.
- Inspect the **Offline snapshot** note: it reports the local time the base was opened/created and last receipt addition. After 30 minutes it reminds you to check the current Git revision and latest receipts. This is not a live Notion/Git sync timestamp; appending cannot make an old base fresh.
- Inspect missing checks, failures, older receipts, self-review and unresolved dependencies. Incomplete local-runner metadata cannot unlock dependent tasks; supplied unredacted argv is compared to its declared SHA-256. This is consistency, not attestation.
- If you need a local observation, run an explicitly trusted command with the optional CLI in a clean Git checkout. For multiple distinct checks of the same task and revision, use the CLI's explicit combine command before adding the resulting receipt to the bundle; duplicate current receipts are treated as conflicts. See [CLI.md](CLI.md) for syntax, privacy limits, and verification.

## What it is not

HandoffLens does not launch models, connect automatically to Notion, authorize agents, prove that claims are truthful, or execute imported commands. A receipt marked `local_runner` may be fabricated or modified, and reviewer names are not authenticated. A matching log hash establishes byte equality against the claimed digest, not execution or code quality. The CLI executes an explicitly supplied command, not a sandbox. Use an isolated trusted checkout, and keep raw logs private.

[Security and privacy](SECURITY.md) · [MIT license](LICENSE)

## Verify locally

With Python 3.10+ and Node.js installed, run `python tests/run_all.py` from the project root. This covers real temporary Git repos, CLI and browser core. Add `--browser` only if Playwright and an existing Chromium-family browser are installed. The default command does not execute browser DOM tests.

## Contributing

Reproducible synthetic bug reports and real workflow feedback are welcome. Please do not attach private repositories, credentials, customer material, or raw agent logs. See the issue templates. If HandoffLens saves you time, a Star is appreciated.


## Version alignment and test quality

- [Read-only Git snapshot comparison](docs/CLI_SNAPSHOT.md) checks explicit trusted worktrees for revision alignment and clean status; not a signature, live sync, or an automatic merge.
- [Acceptance checklist and weak-test example](docs/ACCEPTANCE_CHECKLIST.md) demonstrates why a zero exit code alone does not prove correctness.

## Reference deliveries (non-code handoffs)
Use **Add reference** on a task to record a specification, research, synthetic contract test, or other non-version-bound handoff. It never alters Git evidence, required checks, or dependency gates. A missing gate means missing current-version evidence, not necessarily unfinished design work. Sources and timestamps are unverified claims. Source URLs are text only; never automatically opened.
References stay in this tab, survive appending receipts, and clear when opening/replacing a project. The **Separate reference notes JSON** dialog lets you review, explicitly confirm copying, and atomically replace notes with strict validation of project name and existing task IDs. Notes are excluded from ordinary receipt bundles; exported reference text may contain private data. Import is not identity verification. Keep only what you intend to share.
