# Changelog

## 0.5.0-beta candidate
- Record non-version-bound reference deliveries separately from Git evidence. Bilingual labels, strict bounded JSON transfer, explicit review confirmation and no gate side effects. Clears on project replacement, omitted from receipt bundles.


## 0.4.0-beta candidate

- Read-only explicit Git worktree snapshot comparison, no automatic discovery or test execution.
- Actual weak-test versus behavior-test demo and bilingual acceptance checklist.
- Visible project settings/tasks navigation inside the scrollable creation form; include the date in local snapshot timestamps.

## 0.3.0-beta candidate

- Create a frozen project from a validated form without hand-editing JSON, with explicit replacement and cancel safety.
- Track local snapshot age separately from receipt append time; 30-minute reminder, no Notion/Git sync claims and no persisted timing metadata.
- Preserve project dialog header and footer while the body scrolls; independent browser tests cover 500 tasks, malformed input, oversized manifests and no network.

## 0.2.0-beta candidate

- Append single, batched or fenced agent receipts with a preview. Identical duplicates are idempotent; conflicting reused IDs reject atomically; preserve history and distinct current conflicts.
- Export validated portable JSON with an explicit privacy reminder. Temporary local log match state is never saved.
- Strengthen local-runner consistency checks and block incomplete or contradictory evidence, including raw argv SHA-256 and numeric bounds. This is not attestation.

## 0.1.0-beta candidate

- Offline bilingual handoff viewer, task dependencies, commit/tree consistency and explicit claim states.
- JSON and single fenced JSON import, sample project, search/filter, task-specific manual handoff prompts, optional local log SHA-256 comparison.
- Python standard-library CLI: explicit run, verify, combine and bundle operations; bounded capture and strict Git snapshot checks.
- Synthetic local demo, structured schema, development and independent tests, opt-in verification workflow.

No model service, Notion live sync, cryptographic attestation, automated command execution from imported data, or approval/merge automation. The initial version is a beta, not a trust guarantee.
