# Why this exists / 为什么要做

A tracker can say Done while a reviewer still cannot establish what branch was tested, which checks ran, or whether the evidence belongs to current code. This is an actual problem in multi-agent work; the project tackles a deliberately narrow part.

Public research:
- [Agent Collab](https://github.com/egesabanci/agent-collab): describes disconnected chat state, duplicate edits, unclear ownership and unreviewed merges.
- [Project Handoff](https://github.com/quzhiii/project-Handoff): bridges browser planning agents and local execution agents through files and handoff receipts.
- [AWO](https://github.com/ystepanoff/awo): coordinates local coding CLIs in isolated Git worktrees and produces proof packs; a useful alternative for users needing orchestration.
- [AgentReceipt](https://github.com/robertbradley-oss/agentreceipt): captures observed coding-agent activity and explicitly distinguishes receipts from attestation; use it when session observation is needed.
- [Runproof](https://github.com/CAOShurong/runproof): executes agents in isolated worktrees with declared verification gates.

These are documented competing approaches, not endorsements or proof of market demand. HandoffLens focuses on the handoff inspection step: paste a small structured bundle from any tool, immediately review dependency/check/commit consistency in an offline viewer, optionally create records with a plain Python CLI. It does not orchestrate agents, analyze their private chats, or require an integration. No claim is made that no competitor has these features. 
