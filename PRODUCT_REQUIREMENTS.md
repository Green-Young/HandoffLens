# HandoffLens 产品需求 / Product brief (v0.2 candidate)

## Problem
People coordinating browser-based and local coding agents often use a shared tracker such as Notion. A task marked Done is typically a claim, not evidence that the current code was tested. Reviewers need to distinguish missing, self-reported, failed, stale, and locally consistent evidence without installing another AI runtime or handing a SaaS their source code.

## Audience and job
Solo maintainers and small teams collaborating across multiple AI tools. When an agent hands work over, I want to inspect its revision, dependencies, acceptance checks and evidence in one view before accepting it.

## MVP
- A static offline browser application importing a project/task manifest and receipts as JSON, including a copied fenced JSON block from Notion. Includes a synthetic demo.
- Distinct results for missing/invalid, failed, stale, dependency-blocked, self-review and evidence attached. Imported claims never establish execution or reviewer identity.
- Show acceptance checks by name and exit code, revision, agent, reviewer and evidence hashes. Explicitly compare a chosen local log against a claimed SHA-256; a byte match does not prove execution.
- A small optional Python CLI, standard library only, runs an explicitly supplied command in a chosen Git checkout, never executes imported commands, records Git revision and test result, can check consistency against a selected local log and repository state, and builds a portable bundle.
- No default network requests, upload, account, LLM, telemetry, auto merge/push or third-party runtime dependency in the browser. No license or security guarantees beyond the documented scope.
- MIT release candidate, bilingual docs and synthetic good/bad/stale examples; Windows and Linux verification scope reported separately.

## v0.2 workflow improvements
- Complete the copy-task-prompt → single receipt → append → export → re-import loop, without hand-editing JSON or using CLI.
- Preview and validate additive merges atomically. Identical normalized IDs are idempotent; reject reused IDs with altered content. Preserve history and conflicts, enforce the serialized 2 MiB limit.
- Export only portable schema 1, excluding locally selected log bytes and transient verification state. Inspect imported strings for private data before sharing.
- Align required local-runner integrity fields and bounded numeric metadata; incomplete evidence cannot unlock dependent tasks. Check supplied raw argv digest without claiming execution or identity.

## Acceptance
1. A newcomer loads the demo and finds the missing/stale/failed receipts within 30 seconds.
2. The same JSON copied from Notion renders the same result without hidden execution.
3. A malformed bundle is rejected; unknown task, duplicate IDs, dependency cycle, XSS strings and inconsistent receipts never silently pass.
4. A real temporary Git repo + successful/failing explicit command produces truthful receipt; stale or dirty tree, hash mismatch and nonzero exits fail the appropriate verification.
5. Imported receipts and log hash matches remain clearly described as untrusted claims and byte consistency, respectively.
6. Git version + code + documented exact runnable tests. No private content or credentials committed.
7. User approves public release after actual review. Stars are an adoption aspiration, never a fabricated metric.
8. Append compatible receipt(s), preview and explicitly apply; export and re-import reproduces task states with temporary verification reset. Reject invalid, oversized and changed-content reused IDs atomically; identical duplicates are idempotent.
9. Missing integrity metadata stays incomplete and blocks dependencies. Raw argv digest mismatches cannot display evidence-ready status; matching digest does not establish execution.

## Non-goals
Automatic agent orchestration, model calls, Notion authorization automation, identity attestation, cryptographic signing, secret scanning, enterprise compliance or execution sandboxing. Notion is the coordination surface for this project's team and a copy/paste source for HandoffLens, not a live integration in v0.2.
