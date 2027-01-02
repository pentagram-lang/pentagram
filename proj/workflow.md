# Workflow

A project is a durable, external memory and a self-constructed workflow guide for its remaining work—documented well enough for a fresh reader to continue precisely, without re-deriving what was learned or re-litigating what was settled.

Like any reliable environment, a well-run project pairs truthful descriptions (`evidence`, `log`, blockers, `reading`, and `ref`) with deliberate, grounded guidance (`charter`, `stage` strategy, rationale-backed `decision`, `task`, and `goal`; see [description and guidance](../doc/meaning/guidance.md)). That pairing explains the whole discipline: exploration earns guidance before build work begins, stale claims or conflicting decisions poison later sessions just like bad guidance, `handoff` stays lean as required reading, and a finished project archives once no remaining work exists.

Read the project to decide what comes next. When the plan changes, update the project first, then do the work.

This guide is opinionated and stricter than what `0 proj` enforces in code. For everyday operations, this guide and `0 proj <command> --help` are enough. Consult [project storage](storage/README.md) for `.tmp/` lifecycle, archiving, schema, and task-kind configuration, [project records](records/README.md) for record fields, limits, and enforced invariants, [project views](views/README.md) for ordering, path resolution, and handoff contracts, and [project CLI](cli/README.md) for command structure, `--json`, and error reporting.

## Decide with the project

Settle decisions by reasoning directly from the project:

> I need to decide A. What is the project? The project is B, therefore C.

Suppose you are adding trigonometric functions (`sin`, `cos`, and `tan`) to a calculator program. The math library expects radians, so accepting only radians would avoid conversion code. Should the calculator switch all inputs to radians? The project is to add trig functions to a calculator whose inputs default to degrees. Therefore keep degrees as the default mode and convert to radians inside the evaluator.

`B` is the entire project, not only its charter. A constraint, a stage strategy, an earlier decision, or a verified piece of evidence can each supply the answer. When existing claims do not narrow a detail and any reasonable option satisfies the charter and active task with low, easily reversed consequence, treat it as a routine local choice. When a missing or false governing claim—or a non-obvious choice that shapes later work—leaves the project unable to settle the question, update the project first (by repairing the stale claim or recording a decision) and reason from the updated state.

## Start with the charter

Put an idea into a project early, because sharpening what the idea should become is part of the work. Creating a project requires only a name; optional `--details`, `--reading`, and `--ref` seed its singleton **charter**:

```sh
0 proj create trig \
  --details "Objective: The calculator supports sin, cos, and tan in degrees and radians, so trigonometric calculations stay in one tool."
```

Before starting the first task, flesh out the charter's `--details` to state five things clearly—**objective** (what changes and why), **scope** (what the project may change), **non-goals** (related work deliberately left alone), **constraints** (conditions the work must respect), and **acceptance** (the checks that prove the objective is met):

```sh
0 proj charter update trig \
  --details "Objective: The calculator supports sin, cos, and tan in degrees and radians, so trigonometric calculations stay in one tool.
Scope: The calculator's parser, evaluator, and CLI help.
Non-goals: Inverse or hyperbolic functions.
Constraints: Existing arithmetic and error reporting keep their current behaviour.
Acceptance: Automated tests cover sin, cos, and tan in both angle modes and undefined inputs such as tan(90 deg)."
```

Describe the required result in the charter and leave out the method—better methods surface as the work progresses. Because every record edit is automatically versioned in audit history, refine the charter anytime with `0 proj charter update`. Whenever a changed or narrowed charter affects work already planned or completed, inspect the existing stages and tasks and update or queue rework before continuing.

## Plan in stages

Break the project into **stages**, each with a short name and `--details` stating its independently worthwhile **outcome** and the **exit evidence** that proves the outcome holds:

```sh
0 proj stage create trig \
  --name "Core trig functions" \
  --details "Outcome: The evaluator computes sin, cos, and tan in degrees and radians and reports undefined inputs cleanly.
Exit evidence: Evaluator tests pass for common angles, both modes, and undefined inputs."
```

Lay out all stages upfront so ordering and gaps stay visible, placing the riskiest or most plan-changing work first. Record stage prerequisites with `--depends-on` on `stage create` or `stage update` (for example, `--depends-on 1` makes stage 2 wait until stage 1 is `completed`). Neither a dependent stage nor any task inside it can activate until every prerequisite stage is `completed`.

Plan the current stage in detail and keep later stages light, because what one stage teaches reshapes the next. Open each stage with an `explore` task to test assumptions through reading, experiments, or checks until a realistic plan emerges. Capture the stage's broad approach in its `--details` as a **strategy** with `0 proj stage update`, then plan the rest of the stage's tasks from that strategy.

## Work in tasks

Give each task one kind of change and one checkable result. If a single task deletes old helpers, renames parser modules, and adds `sin`, `cos`, and `tan`, a failing test hides which change caused the failure. Split into separate tasks, each boundary is verified before the next begins.

Design integration directly into the task sequence as a corollary of putting the riskiest or most plan-changing work first: start from a thin, verified integrated core rather than building disconnected horizontal layers that defer real integration, and include each `build` task's own verified integration inside that task so every boundary stays honest as work progresses.

`.tmp/.proj.sqlite3` seeds eight default task kinds ([project storage: local task-kind configuration](storage/README.md#local-task-kind-configuration)). Treat `explore` and `prototype` as the tasks that establish a stage's strategy, and use the remaining six once that strategy is settled:

- **`explore`:** find out what is not yet known before committing to a strategy.
- **`prototype`:** run a throwaway experiment; keep what it teaches and discard the rest.
- **`remove`:** delete what is no longer essential, along with its references.
- **`move`:** change names or locations while leaving behaviour and meaning unchanged.
- **`refactor`:** improve internal structure while leaving external behaviour unchanged.
- **`build`:** create or extend one bounded capability or document together with its verified integration and tests.
- **`reconcile`:** bring drifted documentation and code back into agreement.
- **`verify`:** check the work of one or more tasks as a whole (for example, through review, tests, or stage-exit checks).

Order tasks with `--depends-on` on `task create` or `task update`. Every `active` or `completed` task requires all transitive dependencies to be `completed` (a `cancelled` task never satisfies a dependency), and any change that would break a downstream `active` or `completed` dependent is rejected rather than cascading silently. Use `0 proj task list NAME --ready` (or `stage list NAME --ready`) to see what is eligible to start.

Document a task's `--details` before activating it, stating its **purpose**, **scope**, **exclusions**, **required result**, and **completion evidence**. A few concrete lines are enough. The first stage and the first task in a project both receive ID `1`:

```sh
0 proj task create trig --stage 1 --kind explore \
  --name "Inspect unary parsing and angle-mode handling" \
  --details "Purpose: Adding trig functions safely depends on how unary calls and CLI modes already work.
Scope: The calculator's parser, evaluator dispatch table, and CLI flags.
Exclusions: Code changes or new tests.
Result: A short note naming the exact parser, evaluator, and flag seams.
Completion evidence: Every seam cited in the note matches the current source files."
0 proj task activate trig 1
```

At most one stage and one task can be `active` at a time. Activating a task automatically activates its stage and displaces any previously active stage or task to `queued`, reporting each secondary transition explicitly. Stay inside the active task: operator questions, mistakes, local repairs, and resuming unfinished work across sessions all belong to the same task—do not complete a task merely because a question was answered or a session ended. When work starts pulling away from the task, stop and reread it with `0 proj task show`. If the required result genuinely needs wider coverage, update `--details` first with `0 proj task update`; put unrelated work into a separate task.

When a task cannot proceed, block it with a single concise `--reason` naming the missing decision or prerequisite (repeating `task block` edits the reason). Once unblocked, transition directly back to `active` or `queued`, which clears the blocker reason while preserving it in history:

```sh
0 proj task block trig 1 \
  --reason "CLI flag for switching angle modes is unsettled: choose between --rad and --mode deg|rad."
0 proj task activate trig 1
```

Before completing a task, check its completion evidence and fix any defects those checks expose until the evidence holds. Then complete the task so the project stays synchronized with the work:

```sh
0 proj task complete trig 1
```

Statuses map one-to-one to verbs (`queue`, `activate`, `block`, `complete`, `cancel`), so any valid direct transition works without extra commands: return a mistaken `completed` or `cancelled` task to `queued` with `0 proj task queue`, cancel unneeded work with `0 proj task cancel`, and add new tasks when gaps appear. During a review, keep one task open for small corrections and re-run every check a fix could affect.

## Record what was hard to learn

Keep brief work **logs** against the relevant task ID as you go; writing a finding down often surfaces what is still unclear. Save hard-won facts as **evidence** (`--process` and `--result`) and non-obvious choices as **decisions** (`--result` and `--rationale`):

```sh
0 proj log create trig --task 1 \
  --details "Unary operators already bind tighter than binary operators in parse_expr."
0 proj evidence create trig \
  --process "Inspected calc/parse.py and calc/parse_test.py." \
  --result "parse_expr dispatches named unary calls through a single operator table."
0 proj decision create trig \
  --result "Keep degrees as the default angle mode and convert to radians inside the evaluator." \
  --rationale "Preserves the calculator's default without leaking math-library conventions into input."
```

`decision` and `evidence` are unowned project-wide ledger records; cite stage or task IDs in their prose whenever context helps. Routine choices need no decision record—whether existing project claims already dictate the answer or any reasonable option satisfies the charter and active task with low, easily reversed consequence. Record a decision when a non-obvious choice shapes later work so a fresh reader will not re-derive or re-litigate it.

When notes, design sketches, or scans outgrow record details, keep them under `.tmp/<name>/` (or `.tmp/<name>/stage-<id>/`). Attach both working files and relevant repository paths directly to `charter`, `stage`, or `task` with repeatable `--reading PATH REASON` (upfront required reading) and `--ref PATH REASON` (supporting reference). Append `#<section>` or `#L10-L20` directly to `PATH` when narrowing a large file. Attach a `--reading` or `--ref` entry only when there is a clearly correct reason for a future reader to open it, omit universal baseline documents, state why the path applies rather than summarizing it, and place `--reading` at the narrowest level (`task` before `stage` before `charter`) so required reading stays lean:

```sh
0 proj task update trig 1 \
  --reading .tmp/trig/stage-1/parser-notes.md "Parser and evaluator seams found during exploration"
```

Consult recorded history whenever work builds on or revisits earlier findings: `0 proj log list NAME` (optionally `--task ID`) shows recent work logs, `0 proj decision list NAME` and `0 proj decision show NAME ID` surface settled choices and their rationales, and `0 proj evidence list NAME` and `0 proj evidence show NAME ID` surface established verification facts and how they were checked.

## Keep the project true

A project is built from [claims](../doc/meaning/claims.md)—its charter, stage contracts and strategies, task details, decisions, logs, and evidence. Because all subsequent work reasons from those claims, a single stale or false claim corrupts what follows.

Give each claim one home. When work invalidates a claim, correct it and every dependent record immediately. Put point-in-time observations (such as benchmark timings or check runs) in `log` or `evidence`, which record timestamps automatically, rather than in `charter`, `stage`, or `task` `details`.

Every one of the seven core records can be edited with `update` and automatically keeps backward-delta audit rows inspectable via `0 proj <record> history NAME [ID]`. No-op updates and transitions leave `updated_at` untouched, write zero audit rows, and append `(unchanged)` in text output (`"changed": false` in `--json`). When a `log`, `decision`, or `evidence` entry is superseded or mistaken, either `update` it directly or `cancel` it (`cancelled` ledger entries are excluded from `handoff` and `task show` active logs while remaining inspectable via `list` and `history`).

Lossless structured text is the default surface for both humans and agents; `--json` remains available for scripts and tests. Keeping claims truthful across the project makes `0 proj handoff NAME` accurate for resuming work or choosing the next task: `handoff` prints the full charter, highest-priority open goal, active stage and active task, resolved `charter -> stage -> task` `Required reading` and `References`, blocked tasks in the active stage, next ready work (when no active task or open goal exists), and recent active ledger slices—without mid-field truncation, placing inline notices with the exact follow-up command whenever a slice is capped or a detail field (`rationale`, `process`) is omitted.

## Finish each stage and archive

Every task in a stage serves that stage's outcome, and a stage is done only when its exit evidence holds. After completing the stage's tasks (a stage cannot complete or cancel while `queued`, `active`, or `blocked` tasks remain), inspect the stage contract with `0 proj stage show NAME ID` and run the verification described by its exit evidence. If checks fail, add tasks for the remaining work.

Once the check passes, record the verification in `evidence` and complete the stage:

```sh
0 proj evidence create trig \
  --process "Ran evaluator tests for sin, cos, and tan in degrees and radians plus undefined tan(90 deg)." \
  --result "All trig and existing arithmetic tests pass."
0 proj stage complete trig 1
```

The project is finished when every non-cancelled stage is `completed` and the charter's acceptance checks pass. Once no remaining work exists, archive the finished project so `.tmp/` holds only active work:

```sh
0 proj archive trig
```

## Goals for agents

A **goal** preserves harness-level instructions so an agent keeps driving towards a verifiable result without step-by-step prompting. Ordinary project work does not require a goal, and `goal` records carry no structural foreign keys to stages, tasks, or evidence.

The **operator** typically states what they want briefly. The agent translates that request and surrounding conversation into [clearly correct](../CONTRIBUTING.md#acceptance-criteria) goal instructions naming the verifiable result, the project and stages covered, and any governing limits. Resolve open questions before creating the goal so the agent can complete it without further operator input.

Goal text serves both the agent and the **harness** (the program running the agent). The harness decides whether the run continues and may see only the goal text and the agent's report. Make the text self-contained:

> Work using project `trig` until stage 1 is completed. Keep existing arithmetic behaviour unchanged. **Continue until the goal is complete. Mark it blocked only if critical prerequisites for project work are missing and you cannot resolve them.**

End every goal with the final bolded sentences so both the agent and harness share an explicit stopping condition.

The project database and the harness each hold a copy of the goal text, and `0 proj goal` mutates only the project plane. `0 proj goal create` creates a `queued` goal; activating a goal takes both planes:

1. Create or update the goal in the project, verify the project state it relies on, and mark it `active` with `0 proj goal activate NAME ID` (which displaces any prior active goal to `queued` without touching tasks or stages).
2. Read the canonical text with `0 proj goal text NAME ID` and activate that exact text in the harness. When the harness cannot activate a goal directly from the agent, use `0 proj goal copy NAME ID`, which writes an OSC 52 escape sequence (`\x1b]52;c;<base64>\x07`) to standard output for OSC 52-capable terminals so the operator can paste it cleanly.
3. Confirm both copies match before starting goal work.

If a resumed session exposes any difference between the project's active goal and the harness's active goal, treat it as an **activation mismatch**—never silently prefer one copy or blend both. Stop goal work immediately, end the harness goal through the harness or operator when the harness copy is wrong or the project goal is being cancelled, update or cancel the project goal (`0 proj goal update` or `0 proj goal cancel`) without claiming completion, then establish the intended project goal, activate its exact text in the harness, and confirm the match. If either plane cannot complete its update, keep goal work stopped and record the missing step with `0 proj goal block NAME ID --reason "..."`.

When the goal's result is verified, mark it completed with `0 proj goal complete NAME ID`.

## Commands

`0 proj list` discovers active projects under `.tmp/` without a `<project>` argument. Container commands (`create`, `handoff`, `archive`) take `<project>` directly (`0 proj handoff trig`). Every record command follows `<record> <verb> <project> [ID]`:

```sh
0 proj task show trig 1
```

Pass `--root PATH` before the subcommand when targeting another repository root, and pass `--json` on the subcommand for structured output (except `goal text` and `goal copy`). Every targeted record command requires an explicit positive integer ID (except the singleton `charter` group).

Shared verbs keep consistent meaning across all seven records (`charter`, `stage`, `task`, `goal`, `log`, `decision`, `evidence`): `create` adds a record, `list` prints compact tables (defaulting to the newest `16` for ledger records, adjustable via `--limit`), `show` prints one record in full, `update` modifies only named fields, `queue`/`activate`/`block`/`complete`/`cancel` transition status one-to-one, and `history` prints newest-first backward-delta audit rows.

Add `--help` to any command or group (`0 proj --help`, `0 proj task --help`, `0 proj task update --help`) for exact options, limits, gates, and side effects. Consult [project CLI](cli/README.md) and [project views](views/README.md) for full CLI and rendering contracts.
