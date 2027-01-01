# HandoffLens 产品需求 / Product brief (v0.3 candidate)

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

## v0.3 onboarding and freshness
- Offer an accessible local new-project form: name, full commit, optional tree, task IDs/titles/owners/dependencies/checks. Validate the same portable schema; explicit replacement, no automatic save, and preserve the prior project on errors/cancellation. Fixed modal header/action while the body scrolls.
- Show the in-memory local base import/creation time, elapsed age and separate last receipt append. Warn after 30 minutes without claiming the latest external Notion or Git state. Never serialize temporary timestamps as proof.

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
10. Start from the demo, use the form to create a new two-task project without editing JSON, export and re-import. Invalid hashes, zero tasks, duplicate/unknown/cyclic dependencies, excessive counts and oversized serialized manifests reject without changing the previous project. Cancel preserves temporary state; confirmed replacement clears it. Verify the primary dialog actions at 320 px viewport.
11. Simulate a 31-minute local base, verify age warning and no-sync wording, append a receipt and confirm the warning remains; export excludes timestamps, re-import starts a new local-age measurement.

## Non-goals
Automatic agent orchestration, model calls, Notion authorization automation, identity attestation, cryptographic signing, secret scanning, enterprise compliance or execution sandboxing. Notion is the coordination surface for this project's team and a copy/paste source for HandoffLens, not a live integration in v0.3.


## Version alignment and test quality

- [Read-only Git snapshot comparison](docs/CLI_SNAPSHOT.md) checks explicit trusted worktrees for revision alignment and clean status; not a signature, live sync, or an automatic merge.
- [Acceptance checklist and weak-test example](docs/ACCEPTANCE_CHECKLIST.md) demonstrates why a zero exit code alone does not prove correctness.
