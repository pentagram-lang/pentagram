# Project system

A project is a durable, external memory for active work—documented well enough for a fresh reader to continue precisely, without re-deriving what was learned or re-litigating what was settled. Decisions are reasoned from the project, and interrupted work resumes from it.

Projects live outside repository history under `.tmp/` as paired SQLite databases and working directories, managed through `0 proj` (or `0 p` for short) on the [command plane](../zero/README.md). For everyday project work, the workflow guide paired with live `0 proj ... --help` output is enough. The remaining documents provide deeper conventions and the exact specification that governs `proj/*.py` for edge cases, `--json` schemas, and diagnostics.

## Workflow

The [project workflow](workflow.md) is the starting point for creating, running, or resuming a project. It is an opinionated guide to settling decisions from project state, planning stages and single-axis tasks, linking working files, keeping claims truthful, and using `0 proj` alongside `--help` without needing the other documents.

## References

Whether curating required reading for a single working note or organizing multi-file bundles under `.tmp/<name>/`, [project references](refs.md) covers directory layout conventions, required-reading curation, and the exact validation and two-pass union resolution rules behind `0 proj ref`.

## Lifecycle

The [lifecycle specification](lifecycle.md) governs `proj/model.py`, `proj/read.py`, and `proj/ops.py` with the exact stored and derived state model, transition gates, and invariants. It is the reference when modifying that code, diagnosing why a command rejected a change, re-chartering a project after execution begins, or reconciling an agent goal across the project and harness.

## Command reference

For exact `0 proj` syntax, options, defaults, `--json` schemas, formatting and truncation rules, side-effect reporting, handoff omissions, and exit statuses, the [command reference](cli.md) documents the complete CLI contract governing `proj/cli.py` and `proj/fmt.py`—useful when scripting `--json`, checking edge cases, or changing the CLI.

## Storage and architecture

Beneath the commands, [storage and architecture](storage.md) specifies the `.tmp/` filesystem lifecycle, archiving and rollback limits, SQLite schema version `1` (`14` `STRICT` tables), concurrency boundaries, and Python module layout across `proj/`—the reference when diagnosing storage or schema errors or maintaining `proj/` internals.
