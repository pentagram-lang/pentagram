# Project system

A project is a durable, external memory and a self-constructed workflow guide for its remaining work—documented well enough for a fresh reader to continue precisely, without re-deriving what was learned or re-litigating what was settled. Decisions are reasoned from the project, and interrupted work resumes from it.

Projects live outside repository history under `.tmp/` as paired SQLite databases and working directories, managed through `0 proj` (or `0 p` for short) on the [command plane](../zero/README.md). For everyday project work, the workflow guide paired with live `0 proj ... --help` output is enough. Under the hood, `proj/` is partitioned into four downward-clean subpackages (`storage -> records -> views -> cli`), each owning its implementation, tests, and governing documentation.

## Workflow

The [project workflow](workflow.md) is the starting point for creating, running, or resuming a project. It frames a project as a self-constructed workflow guide pairing truthful descriptions with grounded guidance, and covers settling decisions, planning stages and integrated tasks, curating required reading and references, keeping claims true, syncing harness goals, and using `0 proj` alongside `--help`.

## Storage

[Project storage](storage/README.md) (`proj/storage/`) governs `.tmp/` filesystem lifecycle, archiving, unversioned SQLite schema, trigger-based backward-delta audit history, and `.tmp/.proj.sqlite3` task-kind configuration.

## Records

[Project records](records/README.md) (`proj/records/`) governs the seven core records (`charter`, `stage`, `task`, `goal`, `log`, `decision`, `evidence`), declarative specs, normalization and bounds, one-to-one lifecycle transitions, invariants, and no-op semantics.

## Views

[Project views](views/README.md) (`proj/views/`) governs read queries, deterministic topological ordering, readiness calculation, `reading`/`ref` union resolution, `list`/`show`/`history` formatting, and bounded lossless `handoff` views.

## CLI

[Project CLI](cli/README.md) (`proj/cli/`) governs the programmatic Click command surface mounted at `0 proj`, live `--help` projection, uniform mutation and JSON outputs, and problem-focused error reporting.
