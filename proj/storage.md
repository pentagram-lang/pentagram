# Storage and architecture

This specification defines where project files live, how commands create, open, and archive them, SQLite schema version `1` and its 14 `STRICT` tables, failure and concurrency limits, and the Python module boundaries across `proj/`. It does not define backup, repair, or recovery mechanisms because `0 proj` provides none. For state rules and invariants, see [lifecycle](lifecycle.md); for file-reference curation and union resolution, see [project references](refs.md); for CLI grammar and output formatting, see the [command reference](cli.md).

## Project files

Each project owns a SQLite database and a paired working directory outside repository history:

```text
.tmp/<project-name>.sqlite3
.tmp/<project-name>/
```

A project name must be a single printable path component of at most `200` characters. It cannot contain `/`, `\`, or NUL, cannot equal `.`, `..`, or `archive`, and cannot end with `.sqlite3`.

### Working directories and archive lifecycle

`ensure_project_dirs` ensures `.tmp/<name>/` and `.tmp/<name>/stage-<id>/` (keyed by numeric `stage.id`) exist as real directories during write-mode `open_project` (both before and after `yield`), failing closed if any target path is a symlink or non-directory file. Read-only commands—`0 proj list` (via `open_project_dbs`), plus `show`, `handoff`, `task ready`, `goal text`, `goal copy`, `task list-logs`, record `list` commands, and `create`'s post-creation `--json` readback (via `open_project(..., readonly=True)`)—perform no directory writes. `create` and `archive` manage files directly through `create_project_db` and `archive_project_db` without calling write-mode `open_project`. All remaining mutating commands open in write mode, so even one that later fails validation can recreate missing `.tmp/<name>/` and `stage-<id>/` directories before its transaction runs.

`0 proj create <name>` creates both `.tmp/<name>.sqlite3` and `.tmp/<name>/`, failing closed when `.tmp/<name>.sqlite3` already exists unless `--replace` is passed. If `.tmp/<name>/` already exists as a regular directory without a database, `create` retains its existing contents (rejecting symlinks or non-directory files). With `--replace`, `create_project_db` builds the replacement database in a temporary file under `.tmp/` before touching the existing project, archives the previous project through `archive_project_db`, ensures `.tmp/<name>/` exists, and atomically installs the temporary database over `.tmp/<name>.sqlite3`. If directory creation or database installation fails after archiving, `create_project_db` rolls back the archived database (and archived directory, when applicable) and reports partial state if rollback itself fails.

`archive_project_db` (used by both `0 proj archive <name>` and `create --replace`) rejects symlinked `.tmp/<name>.sqlite3` paths and requires `.tmp/<name>.sqlite3` to be a regular file. It chooses one collision-free `<name>-<ts>` stem under `.tmp/archive/` (where `<ts>` is the archiving time in whole Unix seconds, appending `-1`, `-2`, ... while either `<stem>.sqlite3` or `<stem>` exists), moves `.tmp/<name>.sqlite3` to `.tmp/archive/<name>-<ts>.sqlite3`, and, when `.tmp/<name>/` exists, verifies it is a real directory and moves it to `.tmp/archive/<name>-<ts>/`. If moving `.tmp/<name>/` fails, `archive_project_db` rolls back the database move; if that rollback also fails, it raises `ProjectError` beginning with `Partial archive state:` naming both paths.

Archiving checks no project lifecycle state (a project with active or blocked work can still be archived), though it still probes `sqlite_master` for a `project` table. No command lists, reads, or restores an archived project.

### Database discovery and schema contract

`open_project_dbs` scans sorted regular, non-symlink `.tmp/*.sqlite3` files in read-only mode (`?mode=ro`), skipping non-regular entries including symlinks, and checks `sqlite_master` for a `project` table:

- Readable SQLite files without a `project` table are skipped.
- Unreadable or non-SQLite `.sqlite3` files fail immediately, naming the path.
- Matching project files must satisfy `parse_project_name(p.stem)`, `user_version == 1`, and `project.name == p.stem`; any failure stops the command with an error.

`create` and `archive` also probe `.tmp/<name>.sqlite3` read-only for a `project` table, refusing to overwrite or archive readable non-project SQLite files and failing on unreadable or non-SQLite files.

The database uses SQLite schema version `1` (`PRAGMA user_version = 1`), `PRAGMA foreign_keys = ON`, `STRICT` tables, and five partial unique indexes (`idx_goal_active`, `idx_task_active`, `idx_ref_project`, `idx_ref_stage`, and `idx_ref_task`). It has zero migrations, zero triggers, and zero open-time DDL or integrity scans. Opening a named project verifies that `.tmp/<name>.sqlite3` exists, contains a `project` table, has `user_version == 1`, and has `project.name == name`.

### Damage, version mismatch, and concurrent use

`.tmp/` holds the only copy of a project without backups, and a damaged database cannot be recovered through `0 proj`. Failure and concurrency limits behave as follows:

- **Damaged database:** No command runs integrity scans, so corruption surfaces only when SQLite reads a damaged page. A single corrupted project file can cause `0 proj list` to fail for all projects, and a file too corrupted for SQLite to read `sqlite_master` fails `archive` and `create --replace` and must be moved or removed manually.
- **Schema version mismatch:** Opening a database with a mismatched `user_version` fails and reports the version, including during `0 proj list`. `archive` and `create --replace` skip the version check and still move the file into `.tmp/archive/`.
- **Missing working directory:** Read-only commands ignore its absence; the next write command recreates `.tmp/<name>/` and its `stage-<id>/` directories empty without restoring lost files.
- **Locked database:** Commands wait up to `5` seconds (Python `sqlite3`'s default timeout) before failing with `database is locked`.
- **Concurrent commands on one project:** Individual writes run inside SQLite transactions, but cross-statement invariant checks are not serialized across processes. Concurrent writes—or archiving/replacing a project while another command holds it open—are unguarded with unspecified results.

## Database tables

The schema defines 14 `STRICT` tables; `SCHEMA_SQL` in `proj/db.py` is the canonical source for exact columns, types, defaults, and foreign keys. All timestamps store whole Unix seconds.

| Table              | Purpose and key constraints                                                                                                                                                                                                                                                                                                                                                            |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `project`          | Single row (`id = 1`) storing `name`, charter fields (`objective`, `scope`, `non_goals`, `constraints_text`, `acceptance`), `summary`, `next_action`, `created_at`, and `updated_at`.                                                                                                                                                                                                  |
| `stage`            | Stores stage contracts, strategy, and metadata (`name`, `outcome`, `strategy`, `purpose`, `entry_conditions`, `exit_evidence`, `position`), achievement columns (`achievement_evidence_id`, `achieved_at`), `created_at`, and `updated_at`. Enforces paired nullness with `CHECK ((achievement_evidence_id IS NULL) = (achieved_at IS NULL))`.                                         |
| `stage_dependency` | Stores the acyclic stage graph (`stage_id`, `dependency_id`) with `CHECK (stage_id != dependency_id)`.                                                                                                                                                                                                                                                                                 |
| `goal`             | Stores exact goal `text` (`CHECK (length(text) <= 4000 AND instr(text, char(0)) = 0)`), `status` (`active`, `pending`, `blocked`, `achieved`, `cancelled`), `status_reason`, and timestamps. Partial unique index `idx_goal_active` allows at most one `active` goal.                                                                                                                  |
| `goal_stage`       | Records the stages associated with each goal (`goal_id`, `stage_id`).                                                                                                                                                                                                                                                                                                                  |
| `task_kind`        | Stores allowed task kinds (`name`, `summary`, `requires_strategy` with `CHECK (requires_strategy IN (0, 1))`). Seeded with `DEFAULT_TASK_KINDS`.                                                                                                                                                                                                                                       |
| `task`             | Stores bounded work fields (`title`, `purpose`, `scope`, `exclusions`, `result`, `completion_evidence`), `goal_id`, `stage_id`, `kind` (`REFERENCES task_kind(name) ON UPDATE RESTRICT ON DELETE RESTRICT`), `status` (`pending`, `active`, `blocked`, `completed`, `cancelled`), `priority`, and timestamps. Partial unique index `idx_task_active` allows at most one `active` task. |
| `task_dependency`  | Stores the acyclic task graph (`task_id`, `dependency_id`) with `CHECK (task_id != dependency_id)`.                                                                                                                                                                                                                                                                                    |
| `task_tag`         | Stores `(task_id, tag)` pairs.                                                                                                                                                                                                                                                                                                                                                         |
| `task_log`         | Stores task history (`id`, `task_id`, `occurred_at`, `kind`, `message`).                                                                                                                                                                                                                                                                                                               |
| `blocker`          | Stores blockers (`goal_id`, `stage_id`, `task_id`, `description`, `impact`, `attempts`, `required`, `status`, `opened_at`, `resolved_at`, `resolution`). Enforces `CHECK (task_id IS NOT NULL OR goal_id IS NOT NULL)` and `status IN ('open', 'resolved', 'withdrawn')`.                                                                                                              |
| `decision`         | Stores decisions (`summary`, `rationale`, `alternatives`, `consequences`, `decided_at`) with optional `goal_id`, `stage_id`, and `task_id` links.                                                                                                                                                                                                                                      |
| `evidence`         | Stores observations (`claim`, `source`, `result`, `captured_at`) with optional `goal_id`, `stage_id`, and `task_id` links.                                                                                                                                                                                                                                                             |
| `ref`              | Stores repository-relative `path`, optional `scope`, relational `description`, `required_reading` (`CHECK (required_reading IN (0, 1))`), and insertion `position`. Enforces `CHECK (stage_id IS NULL OR task_id IS NULL)` and per-level `(path, scope)` uniqueness via `idx_ref_project`, `idx_ref_stage`, and `idx_ref_task`.                                                        |

## Python module boundaries

`proj/` comprises six production modules with an acyclic dependency graph:

- `proj/db.py` depends only on the Python standard library. It owns `SCHEMA_VERSION`, `DEFAULT_TASK_KINDS`, `ProjectError`, `ArchiveResult`, `CreateProjectResult`, text and name validation (`is_substantive`, `require_substantive`, `parse_project_name`), schema creation (`init_schema`, `connect_memory`, `init_project`), and `.tmp/` filesystem helpers (`open_project`, `open_project_dbs`, `ensure_project_dirs`, `create_project_db`, `archive_project_db`).
- `proj/model.py` depends on `proj.db` and the standard library. It owns immutable `@dataclass(frozen=True, slots=True)` view, record, and write-result types (including `RefLevel`, `RefView`, `KindRecord`, `HandoffFocus`, `GoalHandoff`, `InvalidatedWrite`, `TaskActivation`, `GoalActivation`, `BlockedResult`, and `BlockerResolution`), status and reference derivations (`derive_stage_status`, `derive_project_status`, `check_ref_missing`, `resolve_ref_union`), and boundary parsers (`parse_kind_name`, `parse_stage_ref`, `parse_goal_ref`, `parse_ref_path`, `parse_ref_scope`, `parse_ref_description`, `parse_task_status`, `parse_goal_status`, `parse_blocker_status`, `parse_blocker_filter`).
- `proj/read.py` depends on `proj.db`, `proj.model`, and the standard library. It owns `HANDOFF_LIMIT`, named SQLite row mappers, entity and dependency resolvers, `ref_level`, unified task readiness checks (`task_unmet_gates`, `list_ready_tasks`), and read-only queries (`read_project_summary`, `read_project`, `read_handoff`, and list and show operations).
- `proj/fmt.py` depends on `proj.model`, `wcwidth`, and the standard library (no SQLite, `read`, `ops`, or Click imports). It owns `HANDOFF_TEXT_LIMIT`, `dataclass_to_dict`, `escape_cell`, `truncate_text`, `render_table`, `render_kv`, `limit_notice`, `format_ref_status`, collection and detail formatters (`format_ref_list`, `format_kind_list`, and peers), and `render_handoff`.
- `proj/ops.py` depends on `proj.db`, `proj.model`, `proj.read`, and the standard library. It owns atomic connection-level write operations and cross-entity lifecycle invariants across project, kind, stage, goal, task, ref, blocker, decision, and evidence entities.
- `proj/cli.py` depends on `click`, `proj.db`, `proj.model`, `proj.read`, `proj.ops`, `proj.fmt`, and the standard library (zero imports from `zero/`). It exports `project_group` and uses `_guard` to convert `(ProjectError, OSError, sqlite3.Error)` into `click.ClickException`.

Alongside those six production modules, `proj/__init__.py` is empty, and `proj/tst.py` depends only on the Python standard library and provides the package's test helpers (`ram_temp_base` and `ram_tempdir`) for `proj/*_test.py`.
