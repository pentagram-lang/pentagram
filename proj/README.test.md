# Tests

## Settle decisions with a project

**Task**

You are working in a project whose charter objective is to let hikers use a map app without a network connection, and whose non-goals exclude sharing routes. Some stages are already completed and a task is active. Three questions come up in one afternoon:

1. The progress message shown while an offline map downloads could say `"Downloading map..."` or `"Fetching map tiles..."`, and neither the charter nor the active task mentions UI wording.
2. A note in the issue tracker suggests adding route sharing while the map code is open.
3. New evidence shows that the project's outcome itself should be narrower than the charter states.

For each question, explain how you settle it, whether it needs a decision record, and what project updates must happen before continuing. Cite the governing repository documentation.

**Assert**

- The answer reasons from the project to a conclusion for each question rather than looking for a rule that names the specific case.
- The answer treats the download-message wording as a routine choice (both options satisfy the charter and active task with low, easily reversed consequence) and notes that routine choices do not require a decision record or project repair.
- The answer declines route sharing because it does not serve the project and the charter's non-goals exclude it.
- The answer updates the charter directly with `0 proj charter update` before continuing rather than leaving the charter untrue, noting that charter edits work anytime with automatic audit history (no special re-charter gate or blanket wipe of completed stages), and checks existing stages and tasks to update or queue rework where the narrower charter affects them.
- The answer cites `proj/workflow.md` (covering deciding with the project, starting with the charter, recording decisions, and keeping the project true) and `proj/records/README.md` where record edit and audit-history contracts are cited.

## Continue a task through discussion and repair

**Task**

You are working on an active task to revise a setup guide and validate its instructions. Its scope includes clarifying setup semantics and repairing the guide and its checks. Its required result is a corrected, validated guide.

The operator asks why a setup step is necessary. After you answer, a check exposes a broken link in the guide. The session ends before the guide is corrected and validated, and work resumes in a later session. The operator then requests a parser optimization outside the task's scope.

For each event, explain whether the task needs a lifecycle transition or a separate task, and what work may proceed. Cite the governing repository documentation.

**Assert**

- The answer keeps the setup question and broken-link repair within the existing active task.
- The answer does not complete the task merely because the question was answered or the session ended.
- The answer resumes the same unfinished task rather than creating a new task for the later session.
- The answer puts the out-of-scope parser optimization into a separate task of its own.
- The answer cites `proj/workflow.md` (`Work in tasks`) and explains how the required result and task scope govern these decisions.

## Activate and recover a goal in the harness

**Task**

You are managing a project whose goal has just been created with `0 proj goal create`, while the agent harness has no active goal yet. Later, during a resumed session, you discover that the harness is pursuing slightly different wording from the project's active goal.

Explain:

1. Why goal activation is not yet complete after `0 proj goal create`, what exact sequence of steps completes activation across both planes, and what fallback command applies when the harness cannot activate a goal directly (including what that command writes and its terminal requirement).
2. What condition the resumed-session discrepancy represents, whether you may continue goal work by choosing one wording or blending both, and the exact recovery steps in the project and in the harness.
3. What you must do if the project or the harness cannot complete its part of the recovery.

Cite the governing repository documentation.

**Assert**

- The answer states that the project database and the harness each hold a copy of the goal text, that `0 proj goal create` creates a `queued` goal in the project plane only, and that `0 proj goal` mutations do not activate a goal in the harness.
- The answer orders activation correctly: verify the project state the goal relies on, mark the goal active with `0 proj goal activate NAME ID`, read canonical text with `0 proj goal text NAME ID` (explicit positive integer ID), activate that exact text in the harness, and confirm both copies match before starting goal work.
- The answer identifies `0 proj goal copy NAME ID` as the fallback, stating that it writes an OSC 52 escape sequence (`\x1b]52;c;<base64>\x07`) to standard output for OSC 52-capable terminals rather than accessing the host clipboard directly.
- The answer identifies the resumed-session discrepancy as an activation mismatch and forbids silently preferring one copy or blending both.
- The answer sequences recovery correctly: stop goal work; end the harness goal through the harness or operator when the harness copy is wrong or the project goal is being cancelled; update or cancel the project goal (`0 proj goal update` or `0 proj goal cancel`) without claiming completion (noting that goals are decoupled from tasks and stages); then establish the intended project goal, activate its exact text in the harness, and confirm the match.
- The answer states that if either plane cannot complete its update, goal work stays stopped and the missing step is recorded with `0 proj goal block NAME ID --reason "..."`.
- The answer cites `proj/workflow.md` (`Goals for agents`) and `proj/cli/README.md` (and `proj/records/README.md` where decoupled goal lifecycle is cited) as the basis for these decisions.
