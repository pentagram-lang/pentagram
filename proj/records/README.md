# Project records

`proj/records/` owns the domain model for the seven core project records: declarative specifications, normalization and bounds validation, lifecycle mutations, invariant enforcement, and backward-delta history queries. It imports only from [project storage](../storage/README.md) (`proj/storage/`).

## Core records

Every record has a stable positive integer ID, uniform `created_at` and `updated_at` Unix timestamps, and trigger-recorded audit history with no irreversible delete operation.

The four work records are `charter` (a statusless singleton with optional `details`, `reading`, and `ref`), `stage` (`name`, optional `details`, `depends_on`, `reading`, `ref`), `task` (`stage_id`, `kind`, `name`, optional `details`, `depends_on`, `tags`, `reading`, `ref`, and `block_reason` while `blocked`), and `goal` (decoupled `text` and `block_reason` while `blocked`). The three ledger records are `log` (linked to an explicit `task_id` with `details`), `decision` (`result` and `rationale`), and `evidence` (`process` and `result`).

## Normalization and limits

All text inputs reject NUL bytes and trim leading and trailing whitespace before validation. Required text must be non-empty; optional `details` normalize empty input to `NULL`. Single-line fields (`kind`, `tags`, `name`, and `reading`/`ref` paths and reasons) reject carriage returns and newlines. Integer IDs and page limits are validated against SQLite's 64-bit signed integer range and must be positive.

Paths in `reading` and `ref` must be relative forward-slash repository paths with no `..` traversal, optionally followed by a single `#<fragment>` with no whitespace around `#`. Duplicate normalized paths within one record's list are rejected. Dependencies and tags are normalized to sorted unique sequences.

The power-of-2 length and collection bounds—`64` (`kind`, tag), `128` (`name`), `256` (`reading`/`ref` path and reason), `1024` (ledger fields and `block_reason`), `2048` (`details` and `goal.text`), `8` (`tags`, `reading`), and `16` (`depends_on`, `ref`)—are defined once in `proj/storage/schema.py` and projected into declarative specs (`proj/records/specs.py`).

## Lifecycle and invariants

Statuses map one-to-one to transition verbs: `stage` uses `queued`, `active`, `completed`, and `cancelled`; `task` and `goal` add `blocked` (which requires `--reason`, accepts repeated `block` calls to edit the reason, and clears `block_reason` on exit); ledger records (`log`, `decision`, `evidence`) use `active` and `cancelled`. Any direct transition between a record's valid statuses is permitted whenever three invariants hold:

- **At most one active record:** activating a `stage`, `task`, or `goal` displaces any other active record of that type to `queued`. Displacing or queuing an active `stage` also displaces its active `task` to `queued`.

- **Task–stage coupling:** an `active` task requires its stage to be `active` (activating or moving an active task forces its stage `active`, displacing any prior active stage and task). A `completed` or `cancelled` stage requires zero `queued`, `active`, or `blocked` tasks; introducing an open task into a `completed` or `cancelled` stage reverts that stage to `queued`.

- **Uniform acyclic dependency invariant:** `stage.depends_on` and `task.depends_on` must reference existing records without cycles. Every `active` or `completed` stage or task requires all transitive dependencies to be `completed`. Any mutation—status transition, dependency edit, or task-forced stage revert—that would violate a downstream `active` or `completed` dependent is rejected rather than cascading silently.

## No-op semantics and effects

When a mutation leaves every normalized field and status identical to stored state, it returns `changed=False`, skips the SQL `UPDATE`, leaves `updated_at` untouched, and records zero audit rows. Secondary transitions triggered by displacement or task–stage coupling are returned uniformly as `Effect` records.
