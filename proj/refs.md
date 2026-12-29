# References

Project work often produces working documents, spikes, scans, and datasets that outgrow task fields without belonging in repository history, and tasks frequently depend on specific tracked files. Each project pairs `.tmp/<project-name>.sqlite3` with a managed `.tmp/<project-name>/` working directory and stores explicit file links in the `ref` table through `0 proj ref`.

The first two sections cover everyday conventions for organizing working files and curating references. The third section specifies the exact validation, two-pass union resolution, and missing-file rules governing `proj/model.py`, `proj/read.py`, and `proj/ops.py`. For directory lifecycle and archiving, see [storage and architecture: working directories and archive lifecycle](storage.md#working-directories-and-archive-lifecycle). For complete `0 proj ref` syntax and formatting, see the [command reference](cli.md).

## Per-project working files

Keep project-specific working files inside `.tmp/<name>/` and `.tmp/<name>/stage-<id>/`, keyed by numeric stage ID. Shared non-project artifacts—such as external `jj git clone` checkouts or `.tmp/commit-message.md`—stay outside `.tmp/<name>/`:

- `.tmp/<name>/<topic>.md` holds a single-file project working document.
- `.tmp/<name>/<topic>/README.md` indexes a multi-file project audit, spike, or dataset bundle.
- `.tmp/<name>/stage-<id>/<topic>.md` holds a single-file stage design, `explore` notes, or a `prototype` writeup.
- `.tmp/<name>/stage-<id>/<topic>/README.md` indexes a multi-file stage audit, benchmark, or spike bundle (use a sibling `<topic>.md` index when a data directory must hold only raw inputs).

Working Markdown files serve two roles: longer-lived design documents guiding the project (edited with normal file tools and linked in part with `--scope`) and short-lived notes that one task leaves for a later task, such as `explore` findings. Working code and data artifacts serve `prototype` spikes and benchmarks, removal-residue scripts ([subtractive design: verify removals](../rm/README.md#verify-removals)), and uncommitted run-once tests ([code test: design judgement](../code/quality/tst.md#design-judgement)).

Published repository code must never import from `.tmp/`. Use `reconcile` tasks to promote durable truths into tracked repository documentation before publication.

## References and required reading

A file under `.tmp/` is invisible to `0 proj` until registered with `0 proj ref add`. An optional `--description` (alias `--desc`) states the **reference relationship**: why the owning project, stage, or task points to `(path, scope)` and how it applies there. Never use `--description` as a generic file summary. Leaving it blank claims no specific relationship; leave it blank rather than inventing one. Registering a reference does not make a file binding—binding choices belong in decision records, the charter, or stage contracts.

By default, `0 proj ref add` sets `required_reading = False`, listing the entry under `References` in `show`, `task show`, and `handoff`. Readers see the path, any description, and whether the file exists, opening it only when the work requires it.

Passing `--required-reading` promotes the entry to `Required reading`. Upfront required reading is loaded before work starts—in fresh sessions, after compaction, and in subagent briefs—so it conditions LLM token probabilities ([environment theory: LLM probability conditioning](../env/theory.md#llm-probability-conditioning)) and occupies human working memory. Because project and stage entries propagate downward, broad or stale entries inject context noise ([agent design: treat context as an interface, not a dump](../env/design/agent.md#treat-context-as-an-interface-not-a-dump)), dilute salient cues, and accelerate compaction.

Curate required reading strictly:

- Omit universal baseline documents (`CONTRIBUTING.md`, `README.md`, `manifesto.md`, `proj/workflow.md`, and, for agents, `sys.md` and the rest of its [required reading](../sys.md#required-reading)) unless a narrow slice specifically governs the work.
- Set `--required-reading` only when upfront reading is genuinely required, and attach it at the narrowest level (`--task` before `--stage`, `--stage` before project).
- Attach single-task notes to that `--task` so they leave required reading when the task finishes.
- Narrow large files with `--scope`, and prune stale project- and stage-level entries with `0 proj ref remove`.

## Validation, two-pass union, and missing files

Each reference attaches to one level: project (`stage_id IS NULL AND task_id IS NULL`), stage (`--stage`), or task (`--task`). Three boundary rules validate inputs:

| Field         | Rule                                                                                                                                                                                                             |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `path`        | Normalized repository-relative POSIX path, printable, `1` to `500` characters, no `\`, no NUL, no leading or trailing `/`, and no empty, `.`, or `..` segments. Permits `.tmp/...` and dotfiles inside `<repo>`. |
| `scope`       | Optional single-line printable text; outer whitespace stripped, at most `500` characters, defaulting to `''` (whole-file scope).                                                                                 |
| `description` | Optional single-line printable text; outer whitespace stripped, at most `500` characters, defaulting to `''`.                                                                                                    |

Within one level (`project`, `stage`, or `task`), `(path, scope)` is unique. `0 proj ref add` appends new rows in insertion order (`position`), defaulting `description` to `''` and `required_reading` to `False`. Updating an existing `(path, scope)` at the same level preserves `position` and any omitted `--description` or `--required-reading` field. `0 proj ref remove NAME PATH [--scope TEXT]` deletes by exact `(path, scope)` (`--scope` defaults to `''`). No command reorders references; removing and re-adding an entry moves it to the end of its level.

Across levels, `resolve_ref_union` merges `project -> stage -> task` (each level ordered by `(position ASC, id ASC)`) in two passes. Entries at one level never hide or overwrite entries at another, and `0 proj` does not track whether a file has been read:

- **Pass 1** merges identical `(path, scope)` rows in first-seen order: it ORs `required_reading`, deduplicates owning `levels` (`project`, `stage`, `task`) in first-seen order, and joins distinct non-empty descriptions with `'; '`.
- **Pass 2** collapses all scoped entries for `path` into the whole-file entry `(path, '')` at `path`'s first-seen Pass-1 slot **if and only if** `(path, '')` has `required_reading == True`. It collects every non-empty description across `path`'s Pass-1 entries in **Pass-1 first-seen order**—leaving the whole-file description unprefixed and formatting each slice as `[<scope>] <description>`—deduplicates them, joins them with `'; '`, and preserves deduplicated owning `levels` across all collapsed entries in original first-seen order. When whole-file `required_reading` is `False` (or absent), scoped entries stay separate rows.

`0 proj ref list` resolves the project level by default, `project -> stage` with `--stage`, and `project -> stage -> task` with `--task`. Passing `--direct` skips inheritance and Pass-2 collapse, returning only raw rows stored at the selected level in `(position ASC, id ASC)` order. Passing `--required-reading` or `--no-required-reading` filters the resolved entries.

At presentation time (`ref list`, `ref add`, `show`, `update`, `task show`, and `handoff`), `check_ref_missing` verifies that `<repo>/<path>` exists as a regular file resolving inside `<repo>`. That check inspects only the file path: a stale `--scope` still presents as `ok`, and verifying that a scope still names the intended heading, symbol, or line range belongs to the reader. Missing files, escaping symlinks, and bare directories (such as a directory path instead of its `README.md`) present as `missing` (`Status` column `missing`, `ref add` appending `: missing`, and `--json` emitting `"missing": true`) without failing commands or auto-removing rows, so broken paths remain visible for repair after `move` or `remove` tasks.

## Reference example

Suppose project `parser` links an architecture index without requiring it, stage `parse-v2` (ID `2`) attaches a multi-file audit index and a required section of `arch/README.md`, and task `4` adds a second relationship on `arch/README.md#errors`, explore notes, and a source slice (with all files present):

```text
0 proj ref add parser arch/README.md --desc "Governing parser boundaries"
0 proj ref add parser .tmp/parser/stage-2/token-audit/README.md --stage parse-v2 --desc "Stage 2 token-audit outputs"
0 proj ref add parser arch/README.md --stage parse-v2 --scope "#errors" --required-reading --desc "Stage 2 error invariants"
0 proj ref add parser arch/README.md --task 4 --scope "#errors" --desc "Task 4 applies them to expr parsing"
0 proj ref add parser .tmp/parser/stage-2/expr-explore.md --task 4 --required-reading --desc "Explore notes for Task 4"
0 proj ref add parser src/parser.rs --task 4 --scope "parse_expr (L120-L185)" --required-reading --desc "Target expression-parser implementation"
```

Resolving `0 proj ref list parser --task 4` keeps whole-file `arch/README.md` (`required_reading = False`) separate from the `#errors` slice, merging the stage and task entries for `#errors` in Pass 1:

```text
Path                                       Scope                   Level        Required reading  Description                                                    Status
-----------------------------------------  ----------------------  -----------  ----------------  -------------------------------------------------------------  ------
arch/README.md                             -                       project      False             Governing parser boundaries                                    ok
.tmp/parser/stage-2/token-audit/README.md  -                       stage        False             Stage 2 token-audit outputs                                    ok
arch/README.md                             #errors                 stage, task  True              Stage 2 error invariants; Task 4 applies them to expr parsing  ok
.tmp/parser/stage-2/expr-explore.md        -                       task         True              Explore notes for Task 4                                       ok
src/parser.rs                              parse_expr (L120-L185)  task         True              Target expression-parser implementation                        ok
```

`0 proj task show parser 4` (and `0 proj handoff parser` while task `4` is active) splits those resolved rows into `Required reading (3):` and `References (2):`.
