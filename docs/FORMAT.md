# Bundle format 1

The input is an object with these fields:
- `schema_version`: integer 1.
- `project`: name and the currently reviewed full Git commit (40 or 64 hexadecimal characters).
- `tasks`: unique IDs, title, owner, dependency-ID array and required-check-name array.
- `receipts`: unique receipt ID, task_id, agent, optional reviewer, full commit, `origin` self_reported or local_runner, and checks. Each check has name, integer exit_code, elapsed_ms, log_sha256 (64 hex), argv string array.

Optional metadata is not a trust signal. A local_runner origin is a claim when imported. A reviewer string is self-asserted and does not prove identity. No signature authorities, remote API calls, or automatic execution. A matching selected local log confirms byte equality against a receipt digest only.

Avoid credentials or private paths in task names, commands and output. For shared reports, prefer synthetic IDs and redacted argv; use actual source only when allowed. Current format does not normalize cross-commit identity or infer that equivalent trees have identical approval. 

The [JSON Schema](bundle.schema.json) describes the portable structure; runtime validation is authoritative for 2 MiB input size, whitespace/control characters, duplicate properties/IDs, graph cycles, task/receipt relations and consistency across records. The schema is not an authentication or execution attestation. The optional `project.tree` freezes the expected Git tree alongside the commit. CLI-created records may include `tree`, `repo_unchanged`, `command_status`, and check-level `output_bytes`, `argv_sha256`, `argv_redacted`, `output_complete`; a failing/incomplete flag must never be ignored. V0.2 distinguishes incomplete local-runner metadata and verifies supplied raw unredacted argv digest before classifying evidence. Combine compatible local records explicitly, never silently discard conflicting evidence.

Browser append accepts one receipt object, an array or one fenced JSON block. Validate the complete merged bundle before applying, enforce the serialized 2 MiB limit, treat identical normalized same-ID records as no-ops, and refuse changed-content reused IDs. Distinct current receipts remain potential conflicts; historical ones are preserved. Browser export is portable schema 1, not proof of local log verification: re-import resets transient log hash matches.
