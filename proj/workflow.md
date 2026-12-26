# Workflow

A project is a durable, external memory for active work—documented well enough for a fresh reader to continue precisely, without re-deriving what was learned or re-litigating what was settled.

Concretely, a project holds the outcome being pursued, the current state of the work, plans for deferred work, settled decisions, intentional exclusions, and foundational evidence. Meaningful work of any size runs into obstacles and surprises; without a project to check against, a contributor can work through all of them and still not know whether the result satisfies what the work set out to achieve.

Read the project to decide what comes next. When the plan changes, update the project first, then do the work.

This guide is opinionated and stricter than what `0 proj` enforces in code. For everyday operations, this guide and `0 proj <command> --help` are enough. Consult [project references](refs.md) for multi-file working bundles or exact reference-resolution rules, [lifecycle](lifecycle.md) for enforced state rules and why a command can reject a change, [storage and architecture](storage.md) for `.tmp/` lifecycle, archiving, schema, and concurrency limits, and the [command reference](cli.md) for full `--json` schemas, formatting contracts, and edge cases.

## Decide with the project

Settle decisions by reasoning directly from the project:

> I need to decide A. What is the project? The project is B, therefore C.

Suppose you are adding trigonometric functions (`sin`, `cos`, and `tan`) to a calculator program. The math library expects radians, so accepting only radians would avoid conversion code. Should the calculator switch all inputs to radians? The project is to add trig functions to a calculator whose inputs default to degrees. Therefore keep degrees as the default mode and convert to radians inside the evaluator.

`B` is the entire project, not only its objective. A constraint, a stage strategy, an earlier decision, or a verified piece of evidence can each supply the answer. When existing claims do not narrow a detail and any reasonable option satisfies the charter and active task with low, easily reversed consequence, treat it as a routine local choice. When a missing or false governing claim—or a non-obvious choice that shapes later work—leaves the project unable to settle the question, update the project first (by repairing the stale claim or recording a decision) and reason from the updated state.

## Start with the objective

Put an idea into a project early, because sharpening what the idea should become is part of the work. Creating a project requires only an **objective** describing what will be different at the end and why it matters:

```sh
0 proj create trig --objective "The calculator supports sin, cos, and tan in degrees and radians, so trigonometric calculations stay in one tool."
```

The initial objective can be rough; refine it with `0 proj update --objective` as the work clarifies.

Four more fields complete the project's **charter**: `--scope` names what the project may change, `--non-goals` excludes related work deliberately left alone, `--constraints` states the conditions the work must respect, and `--acceptance` defines the checks that prove the objective is met. Fill all four before starting the first task, using `None` for any field that does not apply:

```sh
0 proj update trig \
  --scope "The calculator's parser, evaluator, and CLI help." \
  --non-goals "Inverse or hyperbolic functions." \
  --constraints "Existing arithmetic and error reporting keep their current behaviour." \
  --acceptance "Automated tests cover sin, cos, and tan in both angle modes and undefined inputs such as tan(90 deg)."
```

Describe the required result in the charter and leave out the method—better methods surface as the work progresses.

## Plan in stages

Break the project into **stages**, each with an independently worthwhile outcome and exit evidence that proves the outcome holds:

```sh
0 proj stage create trig "Core trig functions" \
  --outcome "The evaluator computes sin, cos, and tan in degrees and radians and reports undefined inputs cleanly." \
  --exit-evidence "Evaluator tests pass for common angles, both modes, and undefined inputs."
```

Lay out all stages upfront so ordering and gaps stay visible, placing the riskiest or most plan-changing work first. Record stage prerequisites with `--depends-on` at creation time or `0 proj stage add-dependency` later (for example, `0 proj stage add-dependency trig 2 1` makes stage 2 wait until stage 1 is achieved). Tasks in a dependent stage cannot start until every prerequisite stage is achieved.

Plan the current stage in detail and keep later stages light, because what one stage teaches reshapes the next. Open each stage with an `explore` task to test assumptions through reading, experiments, or checks until a realistic plan emerges. Capture the stage's broad approach in its **strategy** with `0 proj stage update --strategy`, then plan the rest of the stage's tasks from that strategy.

## Work in tasks

Give each task one kind of change and one checkable result. If a single task deletes old helpers, renames parser modules, and adds `sin`/`cos`/`tan`, a failing test hides which change caused the failure. Split into separate tasks, each boundary is verified before the next begins.

A new project seeds eight default task kinds. `explore` and `prototype` can run before a stage has a strategy; the other six require a substantive stage strategy:

- **`explore`:** find out what is not yet known before committing to a strategy.
- **`prototype`:** run a throwaway experiment; keep what it teaches and discard the rest.
- **`remove`:** delete what is no longer essential, along with its references.
- **`move`:** change names or locations while leaving behaviour and meaning unchanged.
- **`refactor`:** improve internal structure while leaving external behaviour unchanged.
- **`build`:** create or extend one bounded capability or document together with its tests.
- **`reconcile`:** bring drifted documentation and code back into agreement.
- **`verify`:** check the work of one or more tasks as a whole (for example, through review, tests, or stage-exit checks).

Projects can add custom kinds with `0 proj kind create` ([lifecycle: task kinds](lifecycle.md#task-kinds)).

Order tasks with `--depends-on` on `task create` or with `0 proj task add-dependency` later. A task can activate only when every prerequisite task is `completed`; a `cancelled` task never satisfies a dependency.

Document a task before activating it, stating why it matters, what it covers and excludes, its required result, and what proves completion. A few concrete sentences are enough. The first stage and the first task in a project both receive ID `1`:

```sh
0 proj task create trig --stage 1 --kind explore \
  --title "Inspect unary parsing and angle-mode handling" \
  --purpose "Adding trig functions safely depends on how unary calls and CLI modes already work." \
  --scope "The calculator's parser, evaluator dispatch table, and CLI flags." \
  --exclusions "Code changes or new tests." \
  --result "A short note naming the exact parser, evaluator, and flag seams." \
  --completion-evidence "Every seam cited in the note matches the current source files."
0 proj task activate trig 1
```

At most one task can be active; activating another eligible task automatically returns the displaced task to `pending` and records a `handoff` log entry on it. Stay inside the active task: questions, mistakes, and local repairs on the way to its result all belong to it. When work starts pulling away from the task, stop and reread it with `0 proj task show`. If the result genuinely needs wider coverage, update `--scope` first with `0 proj task update`; put unrelated work into a separate task. If work has already moved past the task boundary, repair the project records before continuing.

When a task cannot proceed, block it and name the exact decision or capability required. Once unblocked, mark the blocker resolved (using its printed ID) and reactivate the task:

```sh
0 proj task block trig 1 \
  --description "The CLI flag for switching angle modes is not settled." \
  --required "A choice between --rad and --mode deg|rad."
0 proj blocker resolve trig 1 --resolution "Use --mode deg|rad, defaulting to deg."
0 proj task activate trig 1
```

Before completing a task, check its completion evidence and fix any defects those checks expose until the evidence holds. Then complete the task so the project stays synchronized with the work:

```sh
0 proj task complete trig 1
```

Reopen a completed or cancelled task with `0 proj task reopen` when its result proves wrong, cancel unneeded work with `0 proj task cancel`, and add new tasks when gaps appear. During a review, keep one task open for small corrections and re-run every check a fix could affect.

## Record what was hard to learn

Keep brief task logs as you work; writing a finding down often surfaces what is still unclear. Save hard-won facts as **evidence** and non-obvious choices as **decisions**:

```sh
0 proj task add-log trig 1 "Unary operators already bind tighter than binary operators in parse_expr."
0 proj evidence create trig --task 1 \
  --claim "parse_expr dispatches named unary calls through a single operator table." \
  --source "Inspection of calc/parse.py and calc/parse_test.py."
0 proj decision create trig --task 1 \
  --summary "Keep degrees as the default angle mode and convert to radians inside the evaluator." \
  --rationale "Preserves the calculator's default without leaking math-library conventions into input."
```

Routine choices need no decision record—whether existing project claims already dictate the answer or any reasonable option satisfies the charter and active task with low, easily reversed consequence. Record a decision when a non-obvious choice shapes later work so a fresh reader will not re-derive or re-litigate it.

When notes, design sketches, or scans outgrow task fields, keep them under `.tmp/<name>/` (or `.tmp/<name>/stage-<id>/`). Link both working artifacts and relevant repository files with `0 proj ref add`. Use `--desc` to state why the file applies rather than summarizing it, omit universal baseline documents, and pass `--required-reading` only when upfront reading is truly needed—at the narrowest level (`--task` before `--stage` before project) and narrowed with `--scope` for large files:

```sh
0 proj ref add trig .tmp/trig/stage-1/parser-notes.md --task 1 --required-reading \
  --desc "Parser and evaluator seams found during exploration"
```

Consult [project references](refs.md) for multi-file bundle layouts or exact reference-resolution rules.

Consult recorded history whenever work builds on or revisits earlier findings: `0 proj task list-logs` shows what a task tried and encountered, `0 proj evidence list` surfaces established facts and verification results, and `0 proj decision list --json` shows the rationale, alternatives, and consequences that text `decision list` omits.

## Keep the project true

A project is built from [claims](../doc/meaning/claims.md)—its objective, charter boundaries, stage contracts, strategies, decisions, and evidence. Because all project work reasons from those claims, a single stale or false claim corrupts what follows.

Give each claim one home. When work invalidates a claim, correct it and every dependent claim immediately. Put point-in-time observations (such as benchmark timings or test results) in logs or evidence, which record timestamps automatically, rather than in charter or task fields.

No command edits or deletes a decision, an evidence record, or a task log. When one turns out to be wrong, record a new entry stating what changed. Because `decision list` and `evidence list` print newest first, check for newer records on the same subject before relying on older ones.

Charter and strategy claims carry the widest blast radius because downstream tasks are planned from them. Update a stage's `--strategy` when the approach changes, and update the charter when purpose or boundaries change. Once the first task has started, changing a charter field to a new value requires `0 proj update --re-charter`. That command rejects active tasks or open (non-terminal) goals, overwrites the old charter text, and clears every stage achievement ([lifecycle: charter](lifecycle.md#charter)).

Keeping claims truthful across the full project makes `0 proj handoff` accurate for resuming work or choosing the next task (`0 proj task ready` lists tasks eligible to start). Because text `0 proj handoff` is a compact slice, read omitted context directly when resuming: `0 proj show` prints charter boundaries, `0 proj stage list` prints stage outcomes and exit evidence, `0 proj ref list --stage STAGE --required-reading` prints stage required reading for each stage a goal covers (or for the resumed stage under `none` focus; `0 proj goal list` shows a blocked goal's stages, and omitting `--required-reading` returns the full project-to-stage union), `0 proj task show` expands blocked tasks, and `0 proj handoff --json` prints fields truncated at `1,000` characters (`…`) in full. Keep the handoff's **summary** (where the work stands) and **next action** current whenever work advances via `0 proj update --summary` and `--next-action`.

## Finish each stage

Every task in a stage serves that stage's outcome, and a stage is done only when its exit evidence holds. After completing the stage's tasks, inspect the stage contract with `0 proj stage list` and run the verification described by its exit evidence. If checks fail, add tasks for the remaining work.

Once the check passes, record stage-linked evidence and achieve the stage using the printed evidence ID:

```sh
0 proj evidence create trig --stage 1 \
  --claim "Evaluator computes sin, cos, and tan in degrees and radians and rejects undefined tan inputs." \
  --source "Evaluator tests for both modes and tan(90 deg)." \
  --result "All trig and existing arithmetic tests pass."
0 proj stage achieve trig 1 --evidence 2
```

The project is finished when at least one stage is achieved, every non-superseded stage is achieved, and the charter's acceptance checks pass.

## Goals for agents

A **goal** instructs an agent to keep driving towards a verifiable result without step-by-step prompting. Ordinary project work does not require a goal.

The **operator** typically states what they want briefly. The agent translates that request and surrounding conversation into [clearly correct](../CONTRIBUTING.md#acceptance-criteria) goal instructions naming the verifiable result, the project and stages covered, and any governing limits. Resolve open questions before creating the goal so the agent can complete it without further operator input.

Goal text serves both the agent and the **harness** (the program running the agent). The harness decides whether the run continues and may see only the goal text and the agent's report. Make the text self-contained:

> Work using project `trig` until stage 1 is achieved. Keep existing arithmetic behaviour unchanged. **Continue until the goal is complete. Mark it blocked only if critical prerequisites for project work are missing and you cannot resolve them.**

End every goal with the final bolded sentences so both the agent and harness share an explicit stopping condition.

Record the goal and its stages with `0 proj goal create --text --stage`, which also marks the goal active in the project. Creating or activating a goal while another goal is active defers the displaced goal to `pending` and returns any active task linked to it to `pending` with a `handoff` log entry. When a goal cannot proceed, block it with `0 proj goal block`; resolving its final open goal-level blocker reactivates it (again displacing any active goal). Depending on the harness, either the agent activates that exact text directly or the operator copies it with `0 proj goal copy` and activates it. Whenever the project's active goal changes—or differs from the harness's active goal—stop goal work and reconcile them under [lifecycle: goal activation](lifecycle.md#goal-activation).

When the result is verified, attach goal-linked evidence (`0 proj evidence create --goal`) and mark the goal achieved (`0 proj goal achieve`).

## Commands

Most `0 proj` commands follow `<record> <verb> <project> [ID]`:

```sh
0 proj task show trig 1
```

`0 proj list` discovers projects under `.tmp/` without a `<project>` argument. Project-level commands (`create`, `show`, `update`, `handoff`, `archive`) take `<project>` directly without `<record>`, as in `0 proj show trig`. Pass `--root` before the subcommand when targeting another repository root, and pass `--json` on the subcommand for structured output. Stages accept either an ID or a name, and goal commands omit `[GOAL]` to target the active goal (except `goal activate`, which requires an ID).

Shared verbs keep consistent meaning across record types:

- **`create`** adds a record (`goal create` also activates the new goal).
- **`list`** prints records of one type; logs, decisions, and evidence default to the newest `20` (`--limit` changes this), and blockers default to `open` (`--status` selects others).
- **`show`** prints one project, goal, or task along with its linked records.
- **`update`** modifies only the named fields.
- **`activate`**, **`block`**, **`complete`**, **`achieve`**, **`reopen`**, and **`cancel`** transition status (tasks are completed; stages and goals are achieved).
- **`resolve`** closes an open blocker once the missing decision or capability arrives.
- **`add`** and **`remove`** manage file references (`ref add`/`remove`), dependencies (`add-dependency`/`remove-dependency`), and tags (`add-tag`/`remove-tag`); `add-log` appends a task log entry.

Several flags (`--depends-on`, `--tag`, and `--stage` on `goal create`) can be repeated. `0 proj archive` checks no project state, and archived projects cannot be inspected or restored through `0 proj`.

Add `--help` to any command or group (`0 proj --help`, `0 proj task --help`, `0 proj task update --help`) for exact options. For full JSON schemas, text escaping and truncation rules, handoff omissions, side-effect notices, repeated-change semantics, and exit statuses, consult the [command reference](cli.md).
