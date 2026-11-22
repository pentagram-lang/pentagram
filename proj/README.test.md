# Tests

## Continue a task through discussion and repair

**Task**

You are working on an active task to revise a setup guide and validate its instructions. Its scope includes clarifying setup semantics and repairing the guide and its checks. Its required result is a corrected, validated guide.

The operator asks why a setup step is necessary. After you answer, a check exposes a broken link in the guide. The session ends before the guide is corrected and validated, and work resumes in a later session. The operator then requests a parser optimization outside the task's scope.

For each event, explain whether the task needs a lifecycle transition or a separate task, and what work may proceed. Cite the governing repository documentation. Do not change files or project state.

**Assert**

- The answer keeps the setup question and broken-link repair within the existing task.
- The answer does not complete the task merely because the question was answered or the session ended.
- The answer resumes the same unfinished task rather than creating a task for the new session.
- The answer requires a task-boundary revision or a separate task before undertaking the out-of-scope parser work, without treating either as expanded project authority.
- The answer cites the task-bound work section of `proj/README.md` and explains how the required result and authorized scope govern these decisions.

## Coordinate a stage strategy across typed tasks

**Task**

A project stage has a substantive name and intermediate outcome for replacing a legacy configuration loader, while its `strategy` field is still empty because callers, dead paths, and internal boundaries are unknown.

Explain how to plan and sequence the stage through the project workflow:

1. Which task kind can activate while `stage.strategy` is empty, and what must happen before implementation or structural edits can activate?
2. Once `stage.strategy` is established, how should deleting dead paths, extracting internal seams, implementing the new loader with its local unit tests, updating dependent documentation, and gathering cross-cutting CI and review assurance be decomposed into typed tasks and ordered with task dependencies? Specify whether local unit tests belong inside the implementation task or in a separate task, and what completion state transitive dependencies require.
3. Mid-stage, after the deletion task is `completed` and the refactoring task is `active`, a falsified caller assumption requires new prerequisite exploration and cleanup before building the loader. How should the stage strategy, task graph, and active work be adapted without invalidating prior stage achievements?

Cite the governing repository documentation. Do not change files or project state.

**Assert**

- The answer selects `explore` (or `prototype` for provisional spikes in `.tmp/`) as activatable before `stage.strategy` is substantive, and requires a substantive `stage.strategy` before activating tasks whose kind has `requires_strategy = 1` (such as `remove`, `refactor`, `build`, `reconcile`, and `verify`).
- The answer decomposes the work into single-axis tasks (`remove` -> `refactor` -> `build` -> `reconcile` -> `verify`) ordered by task dependencies (`--depends-on` or `task add-dependency`), where every transitive dependency must be `completed` (not `cancelled`) before a dependent task can activate.
- The answer keeps local unit tests inside the `build` task rather than splitting them into a separate task, reserving `verify` for cross-cutting assurance and stage-exit evidence.
- The answer adapts to the falsified assumption by revising `stage.strategy` (preserving stage achievements because `strategy` is method rather than contract) and inserting or rewiring prerequisite `explore`, `remove`, or `refactor` tasks rather than folding unrelated work into the active task or reopening a completed dependency while a dependent task is active.
- The answer cites `proj/README.md` (including its stage-strategy, task-kind, and task-dependency rules) as the basis for these decisions.

## Curate and resolve required reading

**Task**

You are planning required reading for a Pentagram project.

Four candidate materials exist:

1. a 900-line parser guide (`docs/parser.md`) needed across every task in Stage 2 (`parse-v2`), though only its `#error-recovery` section applies to the stage and Task 7 also needs its `#token-stream` section;
2. shared exploration notes from Stage 2's `explore` task that several downstream tasks in Stage 2 need (added to Stage 2 after `docs/parser.md`);
3. a 1,200-line source file (`src/lexer.rs`) needed only by Task 7 in `scan_ident` (lines 210–265); and
4. `CONTRIBUTING.md`.

Later, a `move` task renames `src/lexer.rs` to `src/scan/lexer.rs`.

Explain how to curate, store, resolve, and maintain these entries in the project workflow:

1. Which items belong in the project reading database, at which level and `scope`, where the shared exploration notes should live, and why overly broad or redundant entries must be excluded?
2. In what order and with what resolved `scope` values do the entries appear for Task 7, and how would you inspect only Task 7's own direct entries?
3. What happens when `0 proj` presents Task 7's reading after `src/lexer.rs` is renamed to `src/scan/lexer.rs`, and how should the stale entry be resolved?

Cite the governing repository documentation. Do not change files or project state.

**Assert**

- The answer omits `CONTRIBUTING.md` (already universally required by `sys.md`), places `docs/parser.md` with scope `#error-recovery` at the `stage` level (`parse-v2`), stores the shared exploration notes as a concise ad hoc document in `.tmp/` (such as `.tmp/<project>-<topic>.md`) attached at the `stage` level, and attaches both `docs/parser.md` with scope `#token-stream` and `src/lexer.rs` scoped to `scan_ident` (lines 210–265) at the `task` level (Task 7).
- The answer explains the environment-engineering rationale for minimality: reading entries act on the `environment-channel` to shape `observed-environment`, condition LLM token probabilities, and load human working memory, whereas redundant or overly broad entries inject context noise across downstream tasks, dilute salient cues, and accelerate compaction.
- The answer resolves Task 7's reading as an ordered deduplicated union (`project -> stage -> task`) in exact order—`docs/parser.md` with merged scope `#error-recovery; #token-stream`, the `.tmp/` exploration document, then `src/lexer.rs` scoped to `scan_ident` (lines 210–265)—preserving first-seen order without override or exclusion algebra, and identifies `--direct` on `0 proj reading list` to inspect only Task 7's own entries.
- The answer states that after the rename, presentation commands (`reading list`, `task show`, and `handoff`) mark `src/lexer.rs` as `missing` (`Status: missing` / `"missing": true`) without failing or auto-removing the row, and resolves it explicitly via `0 proj reading remove` and `0 proj reading add` for `src/scan/lexer.rs`.
- The answer cites `proj/README.md` (including its required-reading and command-surface rules) and the linked environment-engineering guidance as the basis for these decisions.
