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
