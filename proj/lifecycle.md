# Lifecycle

This specification defines the state model, transition gates, invariants, and side effects enforced by `0 proj`, governing `proj/model.py`, `proj/read.py`, and `proj/ops.py`. Consult it when modifying that implementation, diagnosing why a command rejected a change, re-chartering a project, or reconciling a harness goal. For practical project guidance, see [workflow](workflow.md); for command syntax and outputs, see the [command reference](cli.md); for tables and modules, see [storage and architecture](storage.md).

Text is **substantive** when it contains at least one non-whitespace character. Every mutating command executes inside a single SQLite transaction: if any gate fails, the command rejects the change and leaves stored records untouched. No command enforces actor identity or evaluates semantic truth—for example, `0 proj` verifies that required evidence records exist and carry substantive text, while judging whether evidence actually establishes an outcome remains the contributor's responsibility.

## Stored and derived state

Primary stored statuses live on tasks, goals, and blockers. Stage status is derived from the stage's task statuses and recorded achievement, and project status is derived from all stage statuses. The active stage is the stage of the active task. No separate cursor or pointer selects a current project, stage, task, or goal; [handoff](cli.md#handoff-output) derives its focus from stored records.

All timestamps use whole Unix seconds from the system clock:

- `created_at` is set when a project, stage, goal, or task is created.
- `updated_at` advances when a command writes a stored field on that entity, including a stored status or stage achievement; changing a derived status, tag, dependency, or task log does not advance it.
- `started_at` records when a task was first activated or a goal was created, and persists across subsequent reactivations.
- `completed_at`, `achieved_at`, and `resolved_at` record task completion, stage or goal achievement, and blocker resolution or withdrawal.
- `opened_at`, `decided_at`, `captured_at`, and `occurred_at` record creation times for blockers, decisions, evidence records, and task log entries.

## Charter

A project's charter consists of five stored fields: `objective`, `scope`, `non_goals`, `constraints_text`, and `acceptance`. The charter is complete when all five are substantive. `objective` is required at creation and can never be cleared. The other four fields may start empty while drafting, but no task becomes ready or active—and no stage can be achieved—until all five are substantive. `None` is substantive text and satisfies a field that does not apply.

**Execution begins** the first time any task is activated. Before execution begins, charter edits never require `--re-charter` and never clear stage achievements. Once execution has begun, every charter field passed to `0 proj update` must remain substantive, and changing any charter field to a different value is a **re-charter** requiring `--re-charter`. Re-chartering overwrites the previous text without retaining history and enforces four rules atomically:

1. All five charter fields remain substantive.
2. No task is `active`.
3. No open (non-terminal) goal exists (`active`, `pending`, or `blocked`).
4. Every achieved stage has its `achievement_evidence_id` and `achieved_at` cleared, and its `updated_at` advanced.

Passing the unchanged value of an existing charter field after execution begins does not trigger a re-charter.

To satisfy rules 2 and 3 before re-chartering, complete, block, or cancel the active task, then end every open goal: achieve an `active` goal (when its achievement rules under [goals](#goals) hold) or cancel each `active`, `pending`, or `blocked` goal (`pending` and `blocked` goals cannot be achieved directly without reactivating them first). If a goal is also active in the **harness** ([workflow: goals for agents](workflow.md#goals-for-agents)), end it in the harness before cancelling the project goal, and establish any replacement goal through [goal activation](#goal-activation) before resuming goal work.

Updating only `summary` or `next_action` never requires `--re-charter` and never clears stage achievements.

## Task kinds

Every project is seeded from `DEFAULT_TASK_KINDS` in `proj/db.py` with eight default kinds: `explore` and `prototype` set `requires_strategy = False`, while `remove`, `move`, `refactor`, `build`, `reconcile`, and `verify` set `requires_strategy = True` (see [workflow: work in tasks](workflow.md#work-in-tasks) for each default kind's intended use).

Each kind stores a substantive `summary` and a boolean `requires_strategy` flag (`0`/`1` in SQLite, `False`/`True` in text output, `false`/`true` in `--json`) controlling whether activating a task of that kind requires a substantive stage strategy.

`0 proj kind create` and `0 proj kind update` extend or tailor kinds per project without editing repository code. Kind names must be lowercase ASCII slugs matching `^[a-z][a-z0-9-]*$` (1 to 64 characters) with a substantive summary. Changing an existing kind to `requires_strategy = True` is rejected while any `active` task of that kind belongs to a stage lacking a substantive strategy. No command renames or deletes a kind.

## Tasks

Tasks store one of five statuses:

- `pending`: eligible for further editing or activation;
- `active`: in progress (at most one active task per project, enforced by `idx_task_active`);
- `blocked`: halted while one or more task blockers remain `open`;
- `completed`: required result established; and
- `cancelled`: ended intentionally without claiming completion.

A task always requires a substantive `title` and may be drafted without a `kind`. Bind `--kind` via `task create`, `task update`, or atomically on `task activate`.

### Activation and readiness

Only a `pending` task can activate, and every gate below must pass:

1. All five project charter fields are substantive.
2. The task has a stage with a substantive `name` and `outcome`, and every transitive dependency of that stage is `achieved`.
3. The task has a valid kind, and when that kind requires a strategy, its stage has a substantive `strategy`.
4. Every required task prose field (`title`, `purpose`, `scope`, `exclusions`, `result`, and `completion_evidence`) is substantive.
5. The task has no `open` blocker.
6. Every transitive task dependency is `completed` (`cancelled` never satisfies a dependency).
7. If linked to a goal, that goal is `active` (a goal-less task may run regardless of whether a goal is active).

`0 proj task ready` and `0 proj task activate` share the exact same readiness check; a failed activation reports every unmet gate (starting with non-`pending` status, then gates 1–7 in order) in one deterministic error. `0 proj task ready` still lists eligible `pending` tasks while another task is `active`.

Activating an eligible task while another task is `active` atomically returns the displaced task to `pending`, appends a `handoff` entry to the displaced task's log, preserves its original `started_at`, and activates the requested task. A rejected activation leaves the active task unchanged.

### Dependencies, updates, completion, and logs

Task dependencies form an acyclic graph managed via `task create --depends-on`, `task add-dependency`, and `task remove-dependency`. Repeated IDs are deduplicated by `task create --depends-on` (and `stage create --depends-on`), whereas `add-dependency` rejects duplicates; self-dependencies and cycles are always rejected. Adding an incomplete dependency (direct or transitive) to an `active` or `completed` task is rejected, as is removing a dependency from an `active` task.

Updating an `active` task must leave it with a stage, a kind, and substantive text in every required prose field, and is rejected if the resulting kind and stage fail the strategy gate, the stage has an unachieved transitive dependency, or the linked goal is not `active`.

Completing a task requires status `active` and `completed_at >= started_at`. Completion records the contributor's claim that the task's result meets its completion evidence; the command does not evaluate evidence or require a linked evidence row.

Reopening a `completed` task is rejected while any transitively dependent task is `active`. Reopening either a `completed` or `cancelled` task otherwise returns it to `pending`, clears `completed_at`, appends a `reopened` log entry, and triggers stage-achievement invalidation ([stages](#stages)) if the task belongs to a stage.

A `pending`, `active`, or `blocked` task can be cancelled; cancelling withdraws its open blockers ([blockers](#blockers)).

Task priority is an integer defaulting to `0` (`task list` and `task ready` sort by priority descending, then ID ascending). Tags are trimmed substantive strings deduplicated per task for list filtering. Neither priority nor tags affect activation readiness.

`0 proj task add-log` appends a log entry (default kind `note`, requiring substantive kind and message), and lifecycle commands append automatic entries:

| Kind                                            | Appended when                                                                  | Message                     |
| ----------------------------------------------- | ------------------------------------------------------------------------------ | --------------------------- |
| `started`, `completed`, `reopened`, `cancelled` | Task is activated, completed, reopened, or cancelled                           | Fixed transition sentence   |
| `handoff`                                       | An active task returns to `pending` because another task or goal was activated | The displacing task or goal |
| `blocked`                                       | A blocker is created for the task                                              | The blocker's description   |
| `unblocked`                                     | The task's final open blocker is resolved                                      | The blocker's resolution    |

## Stages

A stage always stores a substantive, project-unique `name` (not composed solely of ASCII digits `0`–`9`) and a substantive `outcome`. Its integer `position` orders `stage list` (ties break by ID ascending); new stages append after the current maximum position unless `--position` is supplied, and positions may repeat or leave gaps. Optional `purpose` and `entry_conditions` document why the stage exists and non-dependency prerequisites; no command checks either field.

Stage status is derived in strict precedence order:

1. `active` if any task in the stage is `active` (at most one stage can be active);
2. `pending` if no task is `active` and any task is `pending`;
3. `blocked` if no task is `active` or `pending` and any task is `blocked`;
4. `achieved` if at least one task is `completed`, every other task is `completed` or `cancelled`, and achievement evidence is recorded;
5. `superseded` if the stage has tasks and every task is `cancelled`; and
6. `pending` otherwise (empty stage, or completed tasks without recorded achievement evidence).

### Achievement and invalidation

Achieving a stage records `achievement_evidence_id` and `achieved_at`. The stage must not already be achieved, and all six conditions must hold:

1. All five project charter fields are substantive.
2. Stage `name`, `outcome`, and `exit_evidence` are substantive.
3. Every transitive stage dependency is `achieved` (`superseded` does not satisfy a dependency).
4. The stage contains at least one `completed` task and zero `pending`, `active`, or `blocked` tasks.
5. Every `completed` task in the stage has `completed_at <= achieved_at`.
6. The named evidence record is linked to the stage, carries a substantive `claim`, and has `captured_at <= achieved_at`.

`outcome` and `exit_evidence` form the stage's achievement contract; `strategy` records its method. `stage update` rejects clearing `strategy` to non-substantive while the stage has an `active` task whose kind requires a strategy, and changing `strategy` never invalidates achievement.

The following events clear `achievement_evidence_id` and `achieved_at` on the affected stage and every transitively dependent stage in one transaction:

- changing the stage's `outcome` or `exit_evidence`;
- adding an unachieved stage dependency;
- creating or reopening a task (`completed` or `cancelled`) in the stage;
- moving a `pending`, `active`, or `blocked` task into the stage;
- moving a `completed` task into the stage unless `completed_at <= achieved_at`; and
- moving the final `completed` task out of the stage.

Invalidation is rejected while any transitively dependent stage contains an `active` task (when moving a task via `task update`, the moving task itself is excluded from that check). Apart from [re-chartering](#charter), nothing else clears stage achievement.

Stage dependencies form an acyclic graph (`self` and cycles are rejected). Adding an unachieved dependency to a stage with an `active` task—or removing a dependency while the dependent stage has an `active` task—is rejected.

## Projects

Project status is derived from all stage statuses in strict precedence order:

1. `complete` if at least one stage is `achieved` and every stage is `achieved` or `superseded`;
2. `active` if any stage is `active` or `pending`;
3. `blocked` if no stage is `active` or `pending` and any stage is `blocked`; and
4. `active` otherwise (no stages, or every stage `superseded`).

`complete` reflects stage status only—verifying charter acceptance belongs to the contributor finishing the project. An all-superseded project stays `active` because cancellation alone never proves the project's outcome.

## Goals

Goal text must be substantive, contain no NUL characters, stay within `4,000` characters, and is stored verbatim.

Goals store one of five statuses: `active` (at most one per project, enforced by `idx_goal_active`), `pending` (previously active, deferred by another goal), `blocked`, `achieved`, and `cancelled`. `achieved` and `cancelled` are terminal. `status_reason` explains non-active states: `Deferred for goal <id>` when `pending`, the most recent blocker's description when `blocked`, and the `--reason` text when `cancelled`; activating or achieving a goal clears it.

`0 proj goal create` requires at least one `--stage` (deduplicating repeated stages), fixes the goal's stage set permanently, and activates the goal in one transaction. No command constrains a goal-linked task's stage to match the goal's stage set. A `pending` goal reactivates via `0 proj goal activate`, and a `blocked` goal reactivates automatically when its final open goal-level blocker is resolved.

Activating a goal while another goal is active atomically returns any active task linked to the displaced goal to `pending`, appends a `handoff` log entry to that task, defers the displaced goal to `pending`, and activates the requested goal. An active goal-less task stays active. `goal create`, `goal activate`, and final-blocker recovery all perform this transition identically.

Achieving an `active` goal requires no `active` task anywhere in the project, no `open` goal-level blocker, `achieved_at >= started_at`, and at least one goal-linked evidence record where every goal-linked evidence record has a substantive `claim` and `captured_at <= achieved_at`. Blocking requires status `active` or `blocked`; cancelling requires status `active`, `pending`, or `blocked`. Blocking an `active` goal or cancelling any non-terminal goal is rejected while a linked task is `active`.

### Goal activation

Project goal commands mutate only the project database. When an agent runs under a harness, the project and the harness each hold a copy of the goal text, and activation is complete only when both planes match verbatim:

1. Create or activate the goal in the project and verify the project state it relies on.
2. Read the canonical text with `0 proj goal text NAME` and activate that exact text in the harness.
3. Inspect both copies and confirm they match before beginning goal work.

When the harness leaves activation to the operator, ask the operator to run `0 proj goal copy NAME` (or `0 proj goal copy NAME GOAL`) and activate the copied text ([command reference: output of each command](cli.md#output-of-each-command) documents what `goal copy` writes and its terminal requirements).

If the goal is missing from either plane or the texts differ, that is an **activation mismatch**. Stop goal work immediately—never silently prefer one copy or blend them:

1. If the harness's goal is wrong or the project's goal must be cancelled, end the harness goal through the harness or operator.
2. If the project's goal is wrong, end any active linked task, then cancel the project goal without claiming achievement. Tasks linked to the cancelled goal can start again only after `0 proj task update` assigns another `--goal` or clears it with `--no-goal`.
3. Establish the intended goal in the project, activate its exact text in the harness, and confirm the match.

If either plane cannot complete its update, keep goal work stopped and record the missing step as a blocker. Re-confirm the match whenever `goal create`, `goal activate`, or resolving a goal blocker changes the project's active goal.

## Blockers

A blocker records what halts a task or goal. Both `description` and `required` (the exact decision or capability needed) must be substantive; `impact` and `attempts` are optional. `0 proj task block` and `0 proj goal block` target a task or goal directly, while `0 proj blocker create` also accepts `--stage` for a goal blocker.

Blocker statuses are `open`, `resolved`, and `withdrawn` (`resolved` and `withdrawn` are terminal). Every blocker targets exactly one lifecycle entity:

- **Task blocker (`task_id IS NOT NULL`):** Targets a `pending`, `active`, or `blocked` task. The command snapshots the task's `stage_id` and `goal_id` onto the blocker and rejects conflicting explicit `--stage` or `--goal` values. While a task has an `open` blocker, `0 proj task update` rejects changing any non-null `stage_id` or `goal_id` recorded on that blocker (assigning a stage or goal when the open blocker recorded `NULL` is allowed).
- **Goal blocker (`task_id IS NULL`):** Targets an `active` or `blocked` goal (with no active linked task when `active`). Any explicit `--stage` must belong to the goal's stage set. Stage-only and targetless blockers are rejected.

Opening a blocker transitions its target to `blocked`. Resolving requires status `open` and a substantive `--resolution`. Resolving a task's final open blocker returns the `blocked` task to `pending` and appends an `unblocked` log entry; resolving a goal's final open goal-level blocker reactivates the `blocked` goal (displacing any active goal as described under [goals](#goals)).

Cancelling a task withdraws every `open` blocker targeting that task. Cancelling a goal withdraws only `open` **goal-level** blockers (`task_id IS NULL`) for that goal, leaving open blockers on tasks linked to the goal untouched.

## Decisions and evidence

A decision requires a substantive `summary` (optional `rationale`, `alternatives`, and `consequences`), and an evidence record requires a substantive `claim` (optional `source` and `result`). Either may be created at any time with any combination of `--task`, `--stage`, and `--goal` links. When `--task` is provided, the command snapshots the task's `stage_id` and `goal_id` onto the record and rejects conflicting explicit `--stage` or `--goal` arguments.

No command modifies or deletes a decision, an evidence record, or a task log entry.
