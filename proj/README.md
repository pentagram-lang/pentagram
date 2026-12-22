# Project system

The project system provides Pentagram's control plane for durable outcomes, charters, stages, tasks, goals, decisions, blockers, and evidence across sessions and interruptions. By binding meaningful work to an explicit charter and a single active task, it lets contributors and agents advance, inspect, hand off, and verify work without relying on lossy conversation history.

Its domain semantics govern SQLite databases at `.tmp/<project-name>.sqlite3` and paired working directories at `.tmp/<project-name>/`, exposed through the `0 proj` CLI (mounted by the [command plane](../zero/README.md) as `0 proj` and `0 p`) and implemented in Python under `proj/`.

## Workflow

The [project workflow](workflow.md) defines the control model, project entities, task-bound work, charter and re-chartering gates, stage strategies, task kinds, two-plane goal activation, derived lifecycles, blockers, evidence, and invariants. Read this before planning stages, running tasks, activating or recovering goals, or changing a charter.

## References

The [project references guide](refs.md) governs per-project working files under `.tmp/<name>/`, curation of progressive-disclosure references versus upfront required reading, validation, the two-pass union resolver, and missing-file reporting. Consult this when organizing working artifacts or attaching file links to projects, stages, or tasks.

## Command reference

The [command reference](cli.md) documents the complete `0 proj` command surface, options, defaults, text and `--json` output contracts, side-effect reporting, handoff formatting, and argument parsing rules. Use this when invoking `0 proj` or parsing its output.

## Storage and architecture

The [storage and architecture reference](storage.md) specifies the `.tmp/` filesystem lifecycle, `--replace` rollback semantics, SQLite schema version `1` and all 14 `STRICT` tables, and the acyclic Python module boundaries across `proj/`. Read this when modifying `proj/` internals or diagnosing storage and schema errors.
