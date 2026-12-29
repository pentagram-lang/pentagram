# Command reference

This specification defines the complete `0 proj` CLI grammar, options, defaults, text and `--json` outputs, side-effect reporting, handoff formatting, argument validation, repeated-change semantics, and exit statuses governing `proj/cli.py` and `proj/fmt.py`. For everyday operations, [workflow](workflow.md) and live `0 proj <command> --help` are enough; consult this reference when scripting `--json`, checking formatting or truncation rules, or modifying the CLI. For state rules and invariants, see [lifecycle](lifecycle.md); for file-reference curation and union resolution, see [project references](refs.md); for storage layout and error conversion, see [storage and architecture](storage.md).

## Command surface

Every project-specific command names its project (`NAME`). Two cross-cutting options are omitted from the grammar and options table below:

- `--root PATH` selects the repository root and goes directly after `0 proj`, before any subcommand (for example, `0 proj --root PATH task list NAME`). It defaults to Click `ctx.obj` when that is a `Path`, and otherwise to the enclosing repository root.
- `--json` goes after the subcommand name (for example, `0 proj task list NAME --json`). Every command accepts `--json` except `goal text` and `goal copy`.

```text
0 proj create NAME --objective TEXT [OPTIONS] [--replace]
0 proj list
0 proj show NAME
0 proj handoff NAME
0 proj update NAME [OPTIONS] [--re-charter]
0 proj archive NAME

0 proj goal list NAME
0 proj goal create NAME --text TEXT --stage STAGE [--stage STAGE...]
0 proj goal activate NAME GOAL
0 proj goal show NAME [GOAL]
0 proj goal text NAME [GOAL]
0 proj goal copy NAME [GOAL]
0 proj goal achieve NAME [GOAL]
0 proj goal block NAME [GOAL] --description TEXT --required TEXT [--impact TEXT] [--attempts TEXT]
0 proj goal cancel NAME [GOAL] [--reason TEXT]

0 proj kind list NAME
0 proj kind create NAME KIND --summary TEXT [--requires-strategy/--no-requires-strategy]
0 proj kind update NAME KIND [--summary TEXT] [--requires-strategy/--no-requires-strategy]

0 proj stage list NAME
0 proj stage create NAME STAGE_NAME --outcome TEXT [OPTIONS]
0 proj stage update NAME STAGE [OPTIONS]
0 proj stage achieve NAME STAGE --evidence EVIDENCE
0 proj stage add-dependency NAME STAGE DEPENDENCY
0 proj stage remove-dependency NAME STAGE DEPENDENCY

0 proj task list NAME [--stage STAGE] [--status STATUS] [--goal GOAL] [--kind KIND] [--tag TAG]
0 proj task ready NAME [--stage STAGE] [--goal GOAL] [--kind KIND] [--tag TAG]
0 proj task create NAME --title TEXT [OPTIONS]
0 proj task show NAME TASK
0 proj task list-logs NAME TASK [--limit LIMIT] [--since UNIX_TIMESTAMP]
0 proj task activate NAME TASK [--kind KIND]
0 proj task add-log NAME TASK MESSAGE [--kind TEXT]
0 proj task update NAME TASK [OPTIONS]
0 proj task complete NAME TASK
0 proj task block NAME TASK --description TEXT --required TEXT [--impact TEXT] [--attempts TEXT]
0 proj task reopen NAME TASK
0 proj task cancel NAME TASK
0 proj task add-tag NAME TASK TAGS...
0 proj task remove-tag NAME TASK TAGS...
0 proj task add-dependency NAME TASK DEPENDENCY
0 proj task remove-dependency NAME TASK DEPENDENCY

0 proj decision create NAME --summary TEXT [OPTIONS]
0 proj decision list NAME [--limit LIMIT] [--stage STAGE] [--task TASK] [--goal GOAL] [--no-task]
0 proj blocker create NAME --description TEXT --required TEXT [OPTIONS]
0 proj blocker list NAME [--status open|resolved|withdrawn|all]
0 proj blocker resolve NAME BLOCKER --resolution TEXT
0 proj evidence create NAME --claim TEXT [OPTIONS]
0 proj evidence list NAME [--limit LIMIT] [--stage STAGE] [--task TASK] [--goal GOAL] [--no-task]
0 proj ref list NAME [--stage STAGE | --task TASK] [--direct] [--required-reading/--no-required-reading]
0 proj ref add NAME PATH [--scope TEXT] [--description TEXT] [--required-reading/--no-required-reading] [--stage STAGE | --task TASK]
0 proj ref remove NAME PATH [--scope TEXT] [--stage STAGE | --task TASK]
```

### Command options and defaults

The table below lists flags, repeatable options, aliases, and defaults for commands with extended option sets:

| Command                                              | Options and defaults                                                                                                                                                                                                                                                                                          |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `create`                                             | `--objective TEXT` (required), `--scope TEXT` (`''`), `--non-goals TEXT` (`''`), `--constraints TEXT` (`''`), `--acceptance TEXT` (`''`), `--summary TEXT` (`''`), `--next-action TEXT` (`''`), `--replace`                                                                                                   |
| `update`                                             | `--objective TEXT`, `--scope TEXT`, `--non-goals TEXT`, `--constraints TEXT`, `--acceptance TEXT`, `--summary TEXT`, `--next-action TEXT` (all unset by default), `--re-charter`                                                                                                                              |
| `goal show`/`text`/`copy`/`achieve`/`block`/`cancel` | Optional positional `GOAL` defaults to `active`.                                                                                                                                                                                                                                                              |
| `goal block`                                         | `--description TEXT` (required), `--required TEXT` (required), `--impact TEXT` (`''`), `--attempts TEXT` (`''`)                                                                                                                                                                                               |
| `goal cancel`                                        | `--reason TEXT` (`''`)                                                                                                                                                                                                                                                                                        |
| `kind create`                                        | `--summary TEXT` (required), `--requires-strategy/--no-requires-strategy` (default `True`)                                                                                                                                                                                                                    |
| `kind update`                                        | `--summary TEXT`, `--requires-strategy/--no-requires-strategy` (both unset by default)                                                                                                                                                                                                                        |
| `stage create`                                       | `--outcome TEXT` (required), `--strategy TEXT` (`''`), `--purpose TEXT` (`''`), `--entry-conditions TEXT` (`''`), `--exit-evidence TEXT` (`''`), `--position INT` (after the last stage), `--depends-on STAGE` (repeatable)                                                                                   |
| `stage update`                                       | `--stage-name TEXT`, `--outcome TEXT`, `--strategy TEXT`, `--purpose TEXT`, `--entry-conditions TEXT`, `--exit-evidence TEXT`, `--position INT` (all unset by default)                                                                                                                                        |
| `stage achieve`                                      | `--evidence INT` (required stage-linked evidence ID)                                                                                                                                                                                                                                                          |
| `task list`                                          | `--stage STAGE`, `--status pending\|active\|blocked\|completed\|cancelled`, `--goal GOAL`, `--kind KIND`, `--tag TAG`                                                                                                                                                                                         |
| `task ready`                                         | `--stage STAGE`, `--goal GOAL`, `--kind KIND`, `--tag TAG`                                                                                                                                                                                                                                                    |
| `task create`                                        | `--title TEXT` (required), `--stage STAGE`, `--goal GOAL`, `--kind KIND`, `--purpose TEXT` (`''`), `--scope TEXT` (`''`), `--exclusions TEXT` (`''`), `--result TEXT` (`''`), `--completion-evidence TEXT` (`''`), `--priority INT` (default `0`), `--depends-on INT` (repeatable), `--tag TEXT` (repeatable) |
| `task update`                                        | `--title TEXT`, `--stage STAGE`, `--goal GOAL`, `--no-goal`, `--kind KIND`, `--purpose TEXT`, `--scope TEXT`, `--exclusions TEXT`, `--result TEXT`, `--completion-evidence TEXT`, `--priority INT` (all unset by default)                                                                                     |
| `task list-logs`                                     | `--limit INT` (default `20`), `--since INT` (Unix timestamp)                                                                                                                                                                                                                                                  |
| `task activate`                                      | `--kind KIND` (binds task kind atomically before activation)                                                                                                                                                                                                                                                  |
| `task add-log`                                       | `--kind TEXT` (default `'note'`)                                                                                                                                                                                                                                                                              |
| `task block`                                         | `--description TEXT` (required), `--required TEXT` (required), `--impact TEXT` (`''`), `--attempts TEXT` (`''`)                                                                                                                                                                                               |
| `decision create`                                    | `--summary TEXT` (required), `--rationale TEXT` (`''`), `--alternatives TEXT` (`''`), `--consequences TEXT` (`''`), `--task INT`, `--stage STAGE`, `--goal GOAL`                                                                                                                                              |
| `decision list`                                      | `--limit INT` (default `20`), `--stage STAGE`, `--task INT`, `--goal GOAL`, `--no-task`                                                                                                                                                                                                                       |
| `blocker create`                                     | `--description TEXT` (required), `--required TEXT` (required), `--task INT`, `--goal GOAL`, `--stage STAGE`, `--impact TEXT` (`''`), `--attempts TEXT` (`''`)                                                                                                                                                 |
| `blocker list`                                       | `--status open\|resolved\|withdrawn\|all` (default `open`)                                                                                                                                                                                                                                                    |
| `blocker resolve`                                    | `--resolution TEXT` (required)                                                                                                                                                                                                                                                                                |
| `evidence create`                                    | `--claim TEXT` (required), `--source TEXT` (`''`), `--result TEXT` (`''`), `--task INT`, `--stage STAGE`, `--goal GOAL`                                                                                                                                                                                       |
| `evidence list`                                      | `--limit INT` (default `20`), `--stage STAGE`, `--task INT`, `--goal GOAL`, `--no-task`                                                                                                                                                                                                                       |
| `ref list`                                           | `--stage STAGE` or `--task INT`, `--direct`, `--required-reading/--no-required-reading` (default unset)                                                                                                                                                                                                       |
| `ref add`                                            | `--scope TEXT` (`''`), `--description TEXT` (alias `--desc`, unset by default), `--required-reading/--no-required-reading` (unset by default), `--stage STAGE` or `--task INT`                                                                                                                                |
| `ref remove`                                         | `--scope TEXT` (`''`), `--stage STAGE` or `--task INT`                                                                                                                                                                                                                                                        |

`--priority` and `--position` accept signed 64-bit integers (`-9223372036854775808` to `9223372036854775807`).

## Read output and JSON

Commands print readable text by default. With `--json`, commands print a single line of UTF-8 JSON (`ensure_ascii=False`) containing one record object, an array of records, or a page envelope `{"items": [...], "has_more": <bool>}`. Paginated commands (`task list-logs`, `decision list`, `evidence list`) take `--limit` (default `20`, minimum `1`).

### JSON records

Keys marked `?` may be `null`; all other keys are non-null. Unset text fields serialize as `""`, not `null`. All `*_at` timestamps are integer Unix seconds, `id` and `*_id` values are positive integers, `priority`, `position`, and `*_total` values are integers, `status` strings follow [lifecycle](lifecycle.md), `focus_kind` is `"task"` or `"goal"`, and `levels` contains `"project"`, `"stage"`, or `"task"`:

| Record         | Keys and types                                                                                                                                                                                                                                                                                                                                                                                    |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `summary`      | `name: str`, `status: str`, `objective: str`, `summary: str`, `next_action: str`, `created_at: int`, `updated_at: int`                                                                                                                                                                                                                                                                            |
| `project`      | `name: str`, `status: str`, `objective: str`, `scope: str`, `non_goals: str`, `constraints_text: str`, `acceptance: str`, `summary: str`, `next_action: str`, `charter_complete: bool`, `created_at: int`, `updated_at: int`, `refs: list[ref]`                                                                                                                                                   |
| `kind`         | `name: str`, `summary: str`, `requires_strategy: bool`                                                                                                                                                                                                                                                                                                                                            |
| `stage`        | `id: int`, `name: str`, `outcome: str`, `strategy: str`, `purpose: str`, `entry_conditions: str`, `exit_evidence: str`, `position: int`, `status: str`, `dependencies: list[int]`, `achievement_evidence_id?: int`, `achieved_at?: int`, `created_at: int`, `updated_at: int`                                                                                                                     |
| `goal`         | `id: int`, `text: str`, `status: str`, `status_reason: str`, `stages: list[int]`, `created_at: int`, `started_at: int`, `achieved_at?: int`, `updated_at: int`                                                                                                                                                                                                                                    |
| `task`         | `id: int`, `goal_id?: int`, `stage_id?: int`, `kind?: str`, `title: str`, `purpose: str`, `scope: str`, `exclusions: str`, `result: str`, `completion_evidence: str`, `status: str`, `priority: int`, `dependencies: list[int]`, `tags: list[str]`, `created_at: int`, `started_at?: int`, `completed_at?: int`, `updated_at: int`                                                                |
| `log`          | `id: int`, `task_id: int`, `occurred_at: int`, `kind: str`, `message: str`                                                                                                                                                                                                                                                                                                                        |
| `blocker`      | `id: int`, `goal_id?: int`, `stage_id?: int`, `task_id?: int`, `description: str`, `impact: str`, `attempts: str`, `required: str`, `status: str`, `opened_at: int`, `resolved_at?: int`, `resolution: str`                                                                                                                                                                                       |
| `decision`     | `id: int`, `goal_id?: int`, `stage_id?: int`, `task_id?: int`, `summary: str`, `rationale: str`, `alternatives: str`, `consequences: str`, `decided_at: int`                                                                                                                                                                                                                                      |
| `evidence`     | `id: int`, `goal_id?: int`, `stage_id?: int`, `task_id?: int`, `claim: str`, `source: str`, `result: str`, `captured_at: int`                                                                                                                                                                                                                                                                     |
| `ref`          | `path: str`, `scope: str`, `description: str`, `required_reading: bool`, `missing?: bool`, `levels: list[str]`                                                                                                                                                                                                                                                                                    |
| `goal details` | `goal: goal`, `tasks: list[task]`, `blockers: list[blocker]`, `decisions: list[decision]`, `evidence: list[evidence]`                                                                                                                                                                                                                                                                             |
| `task details` | `task: task`, `logs: list[log]`, `blockers: list[blocker]`, `decisions: list[decision]`, `evidence: list[evidence]`, `refs: list[ref]`                                                                                                                                                                                                                                                            |
| `handoff`      | `project: project`, `active_goal?: goal`, `active_task?: task`, `active_stage?: stage`, `open_blockers: list[blocker]`, `blocked_tasks: list[task]`, `blocked_goals: list[goal]`, `focus_kind?: str`, `focus_id?: int`, `decisions: list[decision]`, `decisions_total: int`, `evidence: list[evidence]`, `evidence_total: int`, `task_logs: list[log]`, `task_logs_total: int`, `refs: list[ref]` |

### Output of each command

In text mode, each command emits a status line, a table, or multi-section output (detailed under [text sections](#text-sections)). Placeholders `<key>` refer to the corresponding JSON field:

| Command                                                                                                    | Text output                                                                                                                | `--json` payload                                               |
| ---------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `create`                                                                                                   | Line `Created <name>: <database path>`                                                                                     | `project`                                                      |
| `list`                                                                                                     | Table `Name`, `Status`, `Objective`, `Summary`, `Next action`                                                              | `list[summary]`                                                |
| `show`, `update`                                                                                           | Multi-section project view                                                                                                 | `project`                                                      |
| `handoff`                                                                                                  | Multi-section handoff view                                                                                                 | `handoff`                                                      |
| `archive`                                                                                                  | Line `Archived <name>: <archive_path>[ (+ <archive_dir>)]`                                                                 | `{"name": str, "archive_path": str, "archive_dir": str\|null}` |
| `goal list`                                                                                                | Table `ID`, `Status`, `Stages`, `Reason`, `Text`                                                                           | `list[goal]`                                                   |
| `goal create`, `goal activate`, `goal achieve`, `goal block`, `goal cancel`                                | Line `Goal <id>: <status>`                                                                                                 | `goal`                                                         |
| `goal show`                                                                                                | Multi-section goal view                                                                                                    | `goal details`                                                 |
| `goal text`                                                                                                | Exact goal text followed by one newline                                                                                    | Not supported                                                  |
| `goal copy`                                                                                                | OSC 52 escape sequence (`\x1b]52;c;<base64>\x07`), no trailing newline                                                     | Not supported                                                  |
| `kind list`                                                                                                | Table `Kind`, `Requires strategy`, `Summary`                                                                               | `list[kind]`                                                   |
| `kind create`, `kind update`                                                                               | Line `Kind <name>: requires_strategy=<requires_strategy>`                                                                  | `kind`                                                         |
| `stage list`                                                                                               | Table `ID`, `Name`, `Status`, `Deps`, `Outcome`, `Strategy`, `Exit evidence`                                               | `list[stage]`                                                  |
| `stage create`, `stage update`, `stage achieve`, `stage add-dependency`, `stage remove-dependency`         | Line `Stage <id> (<name>): <status>`                                                                                       | `stage`                                                        |
| `task list`, `task ready`                                                                                  | Table `ID`, `Status`, `Kind`, `Priority`, `Stage`, `Goal`, `Deps`, `Tags`, `Title`                                         | `list[task]`                                                   |
| `task show`                                                                                                | Multi-section task view                                                                                                    | `task details`                                                 |
| `task create`, `task activate`, `task update`, `task complete`, `task block`, `task reopen`, `task cancel` | Line `Task <id>: <status>`                                                                                                 | `task`                                                         |
| `task add-tag`, `task remove-tag`                                                                          | Line `Task <id>: <tags>`                                                                                                   | `task`                                                         |
| `task add-dependency`, `task remove-dependency`                                                            | Line `Task <id>: <dependencies>`                                                                                           | `task`                                                         |
| `task add-log`                                                                                             | Line `Log <id>`                                                                                                            | `log`                                                          |
| `task list-logs`                                                                                           | Table `ID`, `Occurred`, `Kind`, `Message`                                                                                  | Page of `log`                                                  |
| `decision create`                                                                                          | Line `Decision <id>`                                                                                                       | `decision`                                                     |
| `decision list`                                                                                            | Table `ID`, `Decided`, `Goal`, `Stage`, `Task`, `Summary`                                                                  | Page of `decision`                                             |
| `blocker create`, `blocker resolve`                                                                        | Line `Blocker <id>: <status>`                                                                                              | `blocker`                                                      |
| `blocker list`                                                                                             | `Blockers (status=<filter>):` above table `ID`, `Status`, `Goal`, `Stage`, `Task`, `Description`, `Required`, `Resolution` | `list[blocker]`                                                |
| `evidence create`                                                                                          | Line `Evidence <id>`                                                                                                       | `evidence`                                                     |
| `evidence list`                                                                                            | Table `ID`, `Captured`, `Goal`, `Stage`, `Task`, `Claim`, `Source`, `Result`                                               | Page of `evidence`                                             |
| `ref list`                                                                                                 | Table `Path`, `Scope`, `Level`, `Required reading`, `Description`, `Status`                                                | `list[ref]`                                                    |
| `ref add`                                                                                                  | Line `Ref <path>[ [<scope>]] (required_reading=<required_reading>): <ok\|missing>`                                         | `ref`                                                          |
| `ref remove`                                                                                               | Line `Removed ref: <removed>[ [<scope>]]`                                                                                  | `{"removed": str, "scope": str}`                               |

Additional line details:

- `archive` appends `(+ <archive_dir>)` when `.tmp/<name>/` existed; the archived project leaves `list` and cannot be read or restored through `0 proj` ([storage and architecture: working directories and archive lifecycle](storage.md#working-directories-and-archive-lifecycle)).
- `task add-tag`, `task remove-tag`, `task add-dependency`, and `task remove-dependency` format the updated collection as a Python tuple in text mode (for example, `('a', 'b')` or `(1,)`). Scripts parsing those collections should use `--json`.
- `goal copy` writes an OSC 52 escape sequence to standard output without accessing the host clipboard directly; copying works only in terminals that support OSC 52.

### Text tables and fields

Fields omitted from text tables and sections—including stage `purpose` and `entry_conditions`, decision `rationale`, `alternatives`, and `consequences`, and blocker `impact` and `attempts`—are available through `--json`.

Every table prints a header row and a `-` separator row even when empty. Columns align by terminal display width (`wcwidth.wcswidth`, falling back to `len` when `wcswidth` returns a negative value) with two-space gutters and no trailing padding on the final column. When a paginated text table has additional rows, a trailing line prints `Showing <shown> rows; more exist. Pass --limit for more.`

Cell and `Field: value` formatting (`escape_cell`) follows four rules:

- `null`, `''`, and empty arrays render as `-`; a literal `-` renders as `"-"`.
- Booleans render as `True` or `False`, and timestamps render as integer Unix seconds.
- Non-empty arrays join recursively escaped elements with `', '`.
- Other strings are serialized with `json.dumps(..., ensure_ascii=False)` minus outer quotes so every value stays on one line.

List ordering is fixed: `list` sorts by `.tmp/*.sqlite3` filename; `goal list` by ID ascending; `kind list` by name ascending; `stage list` by `(position ASC, id ASC)`; `task list` and `task ready` by `(priority DESC, id ASC)`; logs, decisions, blockers, and evidence newest first (`(timestamp DESC, id DESC)`); and `ref list` follows [project references: validation, two-pass union, and missing files](refs.md#validation-two-pass-union-and-missing-files).

On `decision list` and `evidence list`, `--stage`, `--task`, `--goal`, and `--no-task` combine with logical `AND` against each record's stored snapshot columns (`stage_id`, `task_id`, `goal_id`, where `--no-task` matches `task_id IS NULL` and cannot be combined with `--task`). On `task list` (`--stage`, `--status`, `--goal`, `--kind`, `--tag`) and `task ready` (`--stage`, `--goal`, `--kind`, `--tag`), filters likewise combine with logical `AND`.

### Text sections

Multi-section commands separate sections with a blank line. Each opens with an unheaded `Field: value` block followed by headed sections in the exact order printed below. Table headings include row counts (for example, `Tasks (2):`). Reference `Status` prints `ok` or `missing` based on file existence only (CLI presentation commands always pass the repository root, so `missing` is always boolean `true` or `false`; `null` / `unchecked` occurs only when the Python read API is called with `root=None`). A stale `--scope` still prints `ok`.

- **`show`, `update`** (omit `Required reading` and `References` when empty):
  1. Unheaded fields: `Name`, `Status`, `Charter complete`, `Objective`, `Scope`, `Non-goals`, `Constraints`, `Acceptance`, `Summary`, `Next action`, `Created`, `Updated`
  2. `Required reading (n):` — `Path`, `Scope`, `Level`, `Description`, `Status`
  3. `References (n):` — `Path`, `Scope`, `Level`, `Description`, `Status`

- **`goal show`** (always prints all five sections; includes every `task`, `blocker`, `decision`, and `evidence` row with `goal_id = gid`, including records that also carry a `task_id`, in list sort order with no row limit):
  1. Unheaded fields: `ID`, `Status`, `Reason`, `Stages`, `Text`, `Started`, `Achieved`
  2. `Tasks (n):` — `task list` columns
  3. `Blockers (n):` — `blocker list` columns
  4. `Decisions (n):` — `decision list` columns
  5. `Evidence (n):` — `evidence list` columns

- **`task show`** (always prints all seven sections; includes the task's resolved `project -> stage -> task` reference union plus every `log`, `blocker`, `decision`, and `evidence` row with `task_id = tid`, newest first with no row limit):
  1. Unheaded fields: `ID`, `Status`, `Kind`, `Priority`, `Stage`, `Goal`, `Deps`, `Tags`, `Title`, `Purpose`, `Scope`, `Exclusions`, `Result`, `Completion evidence`, `Started`, `Completed`
  2. `Required reading (n):` — `Path`, `Scope`, `Level`, `Description`, `Status`
  3. `References (n):` — `Path`, `Scope`, `Level`, `Description`, `Status`
  4. `Logs (n):` — `task list-logs` columns
  5. `Blockers (n):` — `blocker list` columns
  6. `Decisions (n):` — `decision list` columns
  7. `Evidence (n):` — `evidence list` columns

- **`handoff`** (omits every section after the first when absent or empty):
  1. Unheaded fields: `Project`, `Status`, `Charter complete`, `Objective`, `Summary`, `Next action`, `Focus`
  2. `Active goal:` — `ID`, `Stages`, `Text`
  3. `Active task:` — `ID`, `Kind`, `Stage`, `Stage strategy` (omitted if stage record is absent), `Goal`, `Deps`, `Title`, `Purpose`, `Scope`, `Exclusions`, `Result`, `Completion evidence`
  4. `Required reading (n):` — `Path`, `Scope`, `Level`, `Description`, `Status`
  5. `References (n):` — `Path`, `Scope`, `Level`, `Description`, `Status`
  6. `Open blockers (n):` — `ID`, `Goal`, `Task`, `Description`, `Required`
  7. `Blocked tasks (n):` — `ID`, `Kind`, `Stage`, `Goal`, `Title`
  8. `Blocked goals (n):` — `ID`, `Reason`, `Text`
  9. `Decisions (n of total):` — `ID`, `Decided`, `Summary`
  10. `Evidence (n of total):` — `ID`, `Captured`, `Claim`, `Result`
  11. `Task logs (n of total):` — `ID`, `Occurred`, `Kind`, `Message`

### Side-effect reporting

When a mutating command changes secondary records, it appends extra text lines (in the order listed below) and merges additive keys into the top-level `--json` object:

| Command(s)                                                                                    | Appended text line                                                                                                                                                                                             | Additive `--json` key(s)                               |
| --------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| `create --replace`                                                                            | `Archived previous <name>: <archive_path>[ (+ <archive_dir>)]`                                                                                                                                                 | `"archive_path"`, `"archive_dir"` (`null` when absent) |
| `update`, `stage update`, `stage add-dependency`, `task create`, `task update`, `task reopen` | `Invalidated stages: <ids>`                                                                                                                                                                                    | `"invalidated_stages"` (`list[int]`)                   |
| `blocker resolve`                                                                             | `Unblocked task: <id>` or `Reactivated goal: <id>`                                                                                                                                                             | `"unblocked_task_id"`, `"reactivated_goal_id"`         |
| `goal create`, `goal activate`, `blocker resolve` (when a goal reactivates)                   | `Deferred goal: <id>`                                                                                                                                                                                          | `"deferred_goal_id"`                                   |
| `task activate`, `goal create`, `goal activate`, `blocker resolve` (when a goal reactivates)  | `Deferred task: <id>`                                                                                                                                                                                          | `"deferred_task_id"`                                   |
| `task block`, `goal block`                                                                    | `Created blocker: <id>`                                                                                                                                                                                        | `"blocker_id"`                                         |
| `goal create`, `goal activate`, `blocker resolve` (when a goal reactivates)                   | `Project plane only; sync the harness goal with 0 proj goal text <name> or 0 proj goal copy <name>.` (`<name>` shell-quoted via `shlex.quote`; see [workflow: goals for agents](workflow.md#goals-for-agents)) | None (text only)                                       |

Other side effects are not printed: `blocker create` transitions its target task or goal to `blocked`, `task cancel` withdraws open blockers targeting that task, and `goal cancel` withdraws open goal-level blockers (`task_id IS NULL`) for that goal ([lifecycle: blockers](lifecycle.md#blockers)). Read the affected records to inspect those changes.

### Handoff output

`handoff` derives a single focus in priority order: the `active` task, the newest `blocked` task, the `active` goal, or the newest `blocked` goal (newest means latest `updated_at`, breaking ties by highest ID). Text prints `task <id>`, `goal <id>`, or `none`; `--json` sets `focus_kind` and `focus_id` to `null` when there is no focus. The active task's `Stage` renders as `<id> (<name>)`.

When focus is a task, `Required reading` and `References` resolve the task's reference union, and `Decisions`, `Evidence`, and `Task logs` show records linked to that task. When focus is a goal, `Decisions` and `Evidence` show records linked to the goal with `task_id IS NULL`, and `Task logs` is omitted. When focus is a goal or `none`, `Required reading` and `References` include only project-level references.

`Decisions`, `Evidence`, and `Task logs` return at most the newest `5` records (`HANDOFF_LIMIT`) in both text and `--json`, with text headings formatted as `(n of total)`. Text `Task logs` prints those newest records in chronological order (oldest first).

Text `handoff` truncates long prose fields after `1,000` characters (`HANDOFF_TEXT_LIMIT`), appending `…`: `objective`, `summary`, `next_action`, `active_goal.text`, `active_stage.name` and `strategy`, `active_task` prose fields (`title`, `purpose`, `scope`, `exclusions`, `result`, `completion_evidence`), reference `scope` and `description`, blocker `description` and `required`, `blocked_tasks.title`, `blocked_goals.status_reason` and `text`, `decisions.summary`, `evidence.claim` and `result`, and `task_logs.kind` and `message`. `project.name`, `ref.path`, and `task.kind` are not truncated. `--json` never truncates any field.

What text `handoff` omits and which commands retrieve it:

- **Charter fields and stage contracts:** Text `handoff` omits `scope`, `non_goals`, `constraints`, and `acceptance` (read via `0 proj show NAME`) and omits stage outcomes and exit evidence (read via `0 proj stage list NAME`).
- **Stage required reading when focus is a goal or `none`:** `handoff` includes only project-level references; read stage required reading with `0 proj ref list NAME --stage STAGE --required-reading` for each stage a goal covers (`handoff` prints an active goal's stages; `0 proj goal list NAME` prints a blocked goal's stages) or for the resumed stage identified via `0 proj stage list NAME` when focus is `none` (omitting `--required-reading` returns the full project-to-stage union).
- **Blocked task fields:** Text `handoff` prints only an outline row in `Blocked tasks`; read full fields and refs via `0 proj task show NAME TASK`.
- **Truncated text fields:** Any field ending in `…` was truncated at `1,000` characters; read full text via `0 proj handoff NAME --json`.
- **JSON-only details:** Read decision rationale, alternatives, and consequences via `0 proj decision list NAME --json`, and blocker impact and attempts via `0 proj blocker list NAME --json`.
- **Additional records and evidence sources:** Use `0 proj decision list`, `0 proj evidence list` (which also shows `Source`), and `0 proj task list-logs` for older records or records outside the current focus.
- **Exact goal text:** Always read canonical goal text from `0 proj goal text NAME [GOAL]`, never from text `handoff`.

## Argument parsing

The CLI validates identifiers, references, and mutually exclusive options before mutating state:

- **Project names** follow [storage and architecture: project files](storage.md#project-files).
- **Task kind names** (`parse_kind_name`) follow [lifecycle: task kinds](lifecycle.md#task-kinds).
- **Task, blocker, and evidence IDs** must be positive integers.
- **Stage references** (`parse_stage_ref`) parse non-empty all-ASCII-digit strings as positive integer IDs (rejecting `0`) and any other non-empty string as a stage name. Stage creation and update reject names made solely of ASCII digits.
- **Goal references** (`parse_goal_ref`) accept `active` or positive integer IDs.
- **Ref paths, scopes, and descriptions** (`parse_ref_path`, `parse_ref_scope`, `parse_ref_description`) follow [project references: validation, two-pass union, and missing files](refs.md#validation-two-pass-union-and-missing-files).
- **Mutually exclusive options:** `task update` rejects combining `--no-goal` with `--goal`; `decision list` and `evidence list` reject combining `--no-task` with `--task`; `ref list`, `ref add`, and `ref remove` reject combining `--stage` with `--task`.
- **Empty and unknown filters:** `task list` and `task ready` return zero rows when `--kind` or `--tag` is blank whitespace; unknown non-empty `--kind` values raise `ProjectError`.

## Repeated changes

Repeating a command whose target state already holds behaves as follows:

| Request                                                                                                                      | Result                                       |
| ---------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| `update`, `kind update`, `stage update`, or `task update` with no fields passed, or `kind update` with already-stored values | Succeeds and changes nothing                 |
| `update`, `stage update`, or `task update` with values equal to what is already stored                                       | Succeeds and advances only `updated_at`      |
| `task add-tag` with an existing tag, or `task remove-tag` with an absent tag                                                 | Succeeds and changes nothing                 |
| `ref add` for an existing `(path, scope)` at the same level                                                                  | Succeeds and updates only the options passed |
| `ref remove` for an absent `(path, scope)`                                                                                   | Fails                                        |
| Adding an existing dependency or removing an absent dependency                                                               | Fails                                        |
| Creating a project (without `--replace`), stage, or kind with an existing name                                               | Fails                                        |
| Activating, achieving, completing, reopening, cancelling, or resolving a record already in that status                       | Fails                                        |

`goal block` and `task block` accept an already-blocked target and open an additional blocker. Creation commands for goals, tasks, decisions, evidence, blockers, and logs always insert a new record even when an identical record exists. No-op calls that succeed return exit status `0` and the same text or `--json` output shape as calls that modify state; callers must compare against prior state to tell whether a field changed.

## Errors and exit status

| Exit status | Meaning                                    | Standard error                                                                                               |
| ----------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------------------ |
| `0`         | Command succeeded                          | Empty                                                                                                        |
| `1`         | CLI arguments parsed, but execution failed | `Error: <message>`                                                                                           |
| `2`         | CLI arguments could not be parsed          | Usage lines followed by `Error: <message>` (invoking a command group without a subcommand prints group help) |

Invalid inputs can yield either non-zero status: Click-level syntax and type errors (unknown options, missing required arguments, non-integer IDs, invalid choice values) exit with `2`, whereas domain validation failures (ID `0`, `--limit 0`, invalid goal references, mutually exclusive flags, or rejected lifecycle gates) exit with `1`.

Failed commands write nothing to standard output, and `--json` does not alter error formatting; scripts should inspect the exit status rather than parsing error text. Lifecycle rejections roll back without altering stored records, whereas filesystem errors under `.tmp/` may occur after a database write—inspect project state before retrying.

Known defect: some values that SQLite cannot store or convert—including integers outside the signed 64-bit range—fail with an unhandled Python traceback and exit status `1` instead of `Error: <message>`.
