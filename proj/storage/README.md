# Project storage

`proj/storage/` owns the SQLite persistence layer and `.tmp/` filesystem lifecycle for `0 proj`. It sits at the bottom of the `proj/` dependency hierarchy and knows nothing about higher-level record invariants, views, or CLI formatting.

## Filesystem layout

Each active project lives directly under `.tmp/` as two sibling paths derived from its project name:

- `.tmp/<name>.sqlite3` holds the project's SQLite database. The base filename is the project's sole name; no redundant project name is stored inside SQLite.
- `.tmp/<name>/` holds per-project working artifacts (for example, design notes or scripts).

Project names must be non-empty printable text up to `200` characters, with no path separators, no leading `.`, no `.sqlite3` suffix, and not equal to `archive`. Discovery scans regular, non-symlink `.sqlite3` files in `.tmp/` (skipping dotfiles) that contain a `charter` table.

Archiving moves `.tmp/<name>.sqlite3`—and `.tmp/<name>/` when present—into `.tmp/archive/<name>-<timestamp>[[-<n>]]`. Creating a project writes to a sibling temporary file before replacing the target atomically; `--replace` archives the existing project first and rolls back the archive if installation fails.

## Schema and audit history

Project databases use **no schema versioning** (`PRAGMA user_version` is unused). The schema evolves freely as `0 proj` changes, with manual uncommitted migrations used when preserving local `.tmp/` databases across breaking changes.

Every database defines seven `STRICT` core tables (`charter`, `stage`, `task`, `goal`, `log`, `decision`, `evidence`) with `PRAGMA foreign_keys = ON`, SQLite `CHECK` constraints enforcing the power-of-2 text and JSON-array length bounds, and partial unique indexes enforcing at most one `active` `stage`, `task`, and `goal`. List fields (`depends_on`, `tags`, `reading`, `ref`) are stored as canonical JSON array columns directly on their owning records with zero side tables.

Each core table has a paired `<table>_audit` table populated automatically by an `AFTER UPDATE` trigger guarded by `OLD.<col> IS NOT NEW.<col>` across all data columns. Each audit row stores backward deltas (`<col>_changed` flags plus nullable `OLD.<col>` values) and `OLD.updated_at`. No-op updates emit zero audit rows.

Write operations execute inside `BEGIN IMMEDIATE` transactions.

## Local task-kind configuration

Valid task kinds are stored outside individual project databases in `.tmp/.proj.sqlite3` (a hidden dotfile excluded from project discovery). The first write path seeds the eight default kinds (`explore`, `prototype`, `remove`, `move`, `refactor`, `build`, `reconcile`, `verify`); read-only paths such as `--help` read the file without creating or modifying it and fall back to the default eight when absent. There is no CLI for editing task kinds—contributors may modify `.tmp/.proj.sqlite3` directly at their own risk.

## Test substrate

`proj/storage/tst.py` provides `ram_temp_base` and `ram_tempdir` for `proj/` tests that exercise `.tmp/` filesystem, SQLite file, or CLI boundaries on RAM-backed `tmpfs` (`/dev/shm` when writable, falling back to `tempfile.gettempdir()`). Pure schema, record, and query tests run against `connect_memory()` directly; see [test design](../../code/quality/tst/design.md) and [checks and tests: Python tests](../../zero/checks.md#python-tests).
