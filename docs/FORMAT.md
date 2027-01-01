# Bundle format 1

The input is an object with these fields:
- `schema_version`: integer 1.
- `project`: name and the currently reviewed full Git commit (40 or 64 hexadecimal characters).
- `tasks`: unique IDs, title, owner, dependency-ID array and required-check-name array.
- `receipts`: unique receipt ID, task_id, agent, optional reviewer, full commit, `origin` self_reported or local_runner, and checks. Each check has name, integer exit_code, elapsed_ms, log_sha256 (64 hex), argv string array.

Optional metadata is not a trust signal. A local_runner origin is a claim when imported. A reviewer string is self-asserted and does not prove identity. No signature authorities, remote API calls, or automatic execution. A matching selected local log confirms byte equality against a receipt digest only.

Avoid credentials or private paths in task names, commands and output. For shared reports, prefer synthetic IDs and redacted argv; use actual source only when allowed. Current format does not normalize cross-commit identity or infer that equivalent trees have identical approval. 
