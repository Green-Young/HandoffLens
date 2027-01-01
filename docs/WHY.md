# Why this exists / 为什么要做

A tracker can say Done while a reviewer still cannot establish what branch was tested, which checks ran, or whether the evidence belongs to current code. This is an actual problem in multi-agent work; the project tackles a deliberately narrow part.

Public research:
- [Agent Collab](https://github.com/egesabanci/agent-collab): describes disconnected chat state, duplicate edits, unclear ownership and unreviewed merges.
- [Project Handoff](https://github.com/quzhiii/project-Handoff): bridges browser planning agents and local execution agents through files and handoff receipts.
- [AWO](https://github.com/ystepanoff/awo): coordinates local coding CLIs in isolated Git worktrees and produces proof packs; a useful alternative for users needing orchestration.
- [AgentReceipt](https://github.com/robertbradley-oss/agentreceipt): captures observed coding-agent activity and explicitly distinguishes receipts from attestation; use it when session observation is needed.
- [Runproof](https://github.com/CAOShurong/runproof): executes agents in isolated worktrees with declared verification gates.

These are documented competing approaches, not endorsements or proof of market demand. HandoffLens focuses on the handoff inspection step: paste a small structured bundle from any tool, immediately review dependency/check/commit consistency in an offline viewer, optionally create records with a plain Python CLI. It does not orchestrate agents, analyze their private chats, or require an integration. No claim is made that no competitor has these features. 

## Reported user pain (issue reports, not a prevalence study)

| Public report | Reported issue | HandoffLens response |
|---|---|---|
| [Claude Code #22507](https://github.com/anthropics/claude-code/issues/22507) | PR test summary mischaracterized a failing check and later confused the execution sequence. | Display exact named check and exit code with distinct claim/evidence states. |
| [Claude Code #90542](https://github.com/anthropics/claude-code/issues/90542) | An acceptance step was missed and older observations were presented as current. | Bind receipts to a full commit; flag stale results and missing checks. |
| [Claude Code #63861](https://github.com/anthropics/claude-code/issues/63861) | Reporter described green claims despite the canonical build not running. | Missing required named checks cannot be considered complete. |
| [Codex #51552](https://github.com/openai/codex/issues/51552) | Reporter observed completion messages without expected file changes in some repeated runs. | Keep an imported claim separate from independently checked repository and evidence. |
| [Codex #21027](https://github.com/openai/codex/issues/21027) | Users describe coordination challenges when multiple agents work concurrently in a repository. | Explicit task IDs, owners, dependencies and receipts expose handoff boundaries. |
| [Claude Code #51856](https://github.com/anthropics/claude-code/issues/51856) | Reporter says an existing test suite did not exercise changed user-facing behavior despite success claims. | Require checks declared by task rather than assuming a generic pass is sufficient; still no quality guarantee. |

These reports motivate validation criteria, not claims that HandoffLens prevents agent hallucinations or that every reported incident was independently reproduced. 
