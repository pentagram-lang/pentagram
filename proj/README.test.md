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

## Curate and resolve project references and required reading

**Task**

You are organizing references and working files for project `compiler` (Stage 2, `parse-v2`, and Task 7, a `build` task).

Five candidate materials exist:

1. a 900-line parser guide (`docs/parser.md`) bookmarked as a whole-file reference at the project level so contributors know where the full specification lives, while Stage 2 requires reading its `#error-recovery` section upfront and Task 7 also requires reading its `#token-stream` section upfront;
2. transient exploration notes from Stage 2's `explore` task that only Task 7 needs to read upfront before editing;
3. a multi-file Stage 2 token-audit bundle (summary notes plus raw logs and benchmark CSVs in a directory under `.tmp/`) that downstream tasks may consult on demand without loading upfront;
4. a 1,200-line source file (`src/lexer.rs`) needed upfront only by Task 7 in `scan_ident` (lines 210–265); and
5. `CONTRIBUTING.md`.

Later, a `move` task renames `src/lexer.rs` to `src/scan/lexer.rs`.

Explain how to organize, register, curate, resolve, inspect, and maintain these materials in the project workflow:

1. Where should the exploration notes and the multi-file audit bundle live, what exact path registers the audit bundle, and which materials belong in `0 proj ref`—at what level, `--scope`, `--required-reading` setting, and relational `--description` framing? Why must `CONTRIBUTING.md` and superfluous or overly broad upfront required reading be excluded?
2. In what order and rows do Task 7's resolved entries appear (both in `0 proj ref list` and in `task show` / `handoff`), how would that resolution change if whole-file `docs/parser.md` were marked `--required-reading`, and how do you inspect only Task 7's own direct entries?
3. What happens when `0 proj` presents Task 7's references after `src/lexer.rs` is renamed to `src/scan/lexer.rs`, and how should the stale entry be repaired?

Cite the governing repository documentation. Do not change files or project state.

**Assert**

- The answer excludes `CONTRIBUTING.md` (already universally required by `sys.md`) and explains the environment-engineering rationale for strict `required_reading` curation: required reading acts on the `environment-channel` to shape `observed-environment`, condition LLM token probabilities, and load human working memory, whereas superfluous or overly broad entries inject context noise, dilute salient cues, and accelerate compaction.
- The answer places working artifacts under `.tmp/compiler/stage-2/` (never in tracked docs), registers the multi-file audit bundle via its `README.md` index file (such as `.tmp/compiler/stage-2/<topic>/README.md`, not a bare directory, because file-only missing detection marks directories `missing`) with default `required_reading = False` (`References` progressive disclosure), and attaches the transient exploration handoff directly to consumer `--task 7` with `--required-reading` (so completing Task 7 retires it from active context) while reserving stage-level required reading for `#error-recovery` in `docs/parser.md` and task-level required reading for `#token-stream` in `docs/parser.md` and `scan_ident` (lines 210–265) in `src/lexer.rs`.
- The answer states that `--description` (`--desc`) describes the reference relationship—why the project, stage, or task points to `(path, scope)` and how it applies there—rather than a generic summary of the target file.
- The answer resolves Task 7's union accurately under two-pass `resolve_ref_union`: with whole-file `docs/parser.md` at `required_reading = False`, `(docs/parser.md, '')`, `(docs/parser.md, '#error-recovery')`, and `(docs/parser.md, '#token-stream')` remain separate rows alongside the audit index (`required_reading = False`), the exploration handoff (`required_reading = True`), and `src/lexer.rs` (`required_reading = True`), and `task show` / `handoff` split them into `Required reading (n):` and `References (n):`; if whole-file `docs/parser.md` had `required_reading = True`, Pass 2 collapses all scoped entries on `docs/parser.md` into `(docs/parser.md, '')` at its first-seen Pass 1 slot and folds distinct non-empty slice descriptions as `[<scope>] <description>`. It also identifies `--direct` on `0 proj ref list` to inspect only Task 7's own rows.
- The answer states that after the rename, presentation commands (`ref list`, `task show`, and `handoff`) mark `src/lexer.rs` as `missing` (`Status: missing` / `"missing": true`) without failing or auto-removing the row, and repairs it explicitly via `0 proj ref remove` (passing `--scope`) and `0 proj ref add` for `src/scan/lexer.rs`.
- The answer cites `proj/README.md` (including its references/working-files, curation, resolution, and command-surface rules) and the linked environment-engineering guidance as the basis for these decisions.
