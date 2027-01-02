# Project views

`proj/views/` owns read queries, derived ordering and readiness, path-entry resolution, and text and JSON rendering for `0 proj`. It imports only from [project storage](../storage/README.md) (`proj/storage/`) and [project records](../records/README.md) (`proj/records/`).

## Ordering, readiness, and path resolution

`stage list` and `task list` return records in deterministic topological order across their full dependency graphs, breaking ties by ascending ID. Readiness (`Ready`) is `yes` for `active` records and for `queued` records whose activation gates hold, and `no` for all others.

`goal list` orders by ascending ID. Ledger lists (`log`, `decision`, `evidence`) order newest first (`id DESC`) and default to `16` items (`--limit`).

`reading` and `ref` unions merge `charter -> stage -> task` layers in order; when the same normalized `path[#fragment]` appears at multiple levels, the narrowest level wins while distinct fragments on the same file remain separate. Each resolved entry checks whether its base path exists under the repository root (`ok` or `missing`).

## Rendering contracts

Lossless structured text is the primary surface for both humans and agents; `--json` provides typed equivalents across read and mutation views.

- **`list`:** compact tables showing all statuses by default. Multiline cells print their full first line followed by `…` when additional lines exist.

- **`show`:** prints every field of the target record in full with natural indented multiline blocks. `stage show` includes up to `16` tasks and `task show` includes up to `8` active logs (excluding `cancelled` logs), placing an inline notice with the exact `list` command whenever more rows exist.

- **`history`:** prints newest-first backward-delta audit blocks (`Audit <id> (prior state at <updated_at>):`) listing only changed columns, or `No history.` when empty, with an inline notice when `has_more` is true.

- **Mutations:** prints `<Record> <id>: <status>` (or `Charter: updated`), appending `(unchanged)` (`Charter: unchanged`) on no-op, followed by one uniform line per secondary `Effect` and a text-only harness-sync reminder on actual `goal` mutations. `--json` includes `"changed"` and `"effects"`.

## Handoff

`handoff` prints every included field without mid-field truncation, omits empty sections, and places omission notices inline beneath each sliced section.

It includes the project name and full `charter.details`, the highest-priority open goal (`active` > `blocked` > `queued`, newest first; inline notice when more than one exists), the active stage and active task, the resolved `charter -> active stage -> active task` `reading` and `ref` unions, up to `8` blocked tasks in the active stage, and global active ledger slices (`8` logs, `4` decisions with `rationale` omitted, `4` evidence items with `process` omitted; `cancelled` ledger records are excluded from both slices and totals). When neither an active task nor an open goal exists, `handoff` includes up to `8` ready `queued` tasks in the active stage, or up to `8` ready `queued` stages when no stage is active.
