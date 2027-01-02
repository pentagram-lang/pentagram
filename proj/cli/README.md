# Project CLI

`proj/cli/` owns the `0 proj` Click command surface, wiring declarative specifications from [project records](../records/README.md) (`proj/records/`) to persistence in [project storage](../storage/README.md) (`proj/storage/`) and rendering in [project views](../views/README.md) (`proj/views/`). `proj/cli/__init__.py` exports `project_group`, which `zero/cli.py` mounts as `0 proj` (`0 p`).

## Command structure

The root `SectionedGroup` separates container commands (`list`, `create`, `handoff`, `archive`), work records (`charter`, `stage`, `task`, `goal`), and ledger records (`log`, `decision`, `evidence`). `--root PATH` overrides the repository root before subcommands; otherwise `ctx.obj` supplied by `0` (or the local repository root when invoked directly) sets the `.tmp/` location.

Every record group is built programmatically from `RECORD_SPECS`. Limits, clearable fields, mutually exclusive list clear flags (`--clear-depends-on`, `--clear-tags`, `--clear-reading`, `--clear-ref`), status choices, gates, side effects, and documentation pointers (`Docs: proj/...`) project directly into `--help` from that single source of truth. Task-kind options read `.tmp/.proj.sqlite3` read-only during `--help` without creating or modifying it, falling back to the eight default kinds when absent.

Every targeted subcommand across all seven records takes an explicit positive integer ID (except the singleton `charter` group). `goal text` writes verbatim goal text to stdout and `goal copy` writes an OSC 52 escape sequence (`\x1b]52;c;<base64>\x07`) to stdout; all other commands support `--json`.

## Output and errors

Exit code `0` indicates success. Domain, validation, 64-bit integer overflow, and storage failures exit with status `1`, printing sentence-case `Error: <message>` to stderr with empty stdout regardless of `--json`. Click parse and argument-type errors exit with status `2` on stderr.

Error messages state the failed target, violated invariant, and observed state directly rather than prescribing speculative fixes.
