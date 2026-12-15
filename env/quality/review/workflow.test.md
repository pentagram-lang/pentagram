# Tests

## Gate review value and prepare an environmental handoff

**Task**

Use `env/quality/review/workflow.md` to answer this task. An author is deciding whether to run an independent review of a preview environment comprising a preview document, the implementing command, its target-selection interface, an in-scope dependency, and the state the command can change. The intended effect is a local preview with no remote change for humans and agents, and the design hypothesis says the document, interface, command, and feedback make that boundary clear and enforce it. An existing default currently leads participants to infer that remote synchronization is permitted, which the environment must counteract. Cheaper documentation and code checks pass, and existing environment-test records cover only recorded conditions. Explain how the author decides whether review adds enough evidence to run, how the reviewer subagent is isolated, what the single handoff prompt includes and excludes (including how `total-environment` state, dependencies, external encounter conditions, optional `jj` change IDs, and project state are handled), and what governing documents, sections, and reasoning support each part.

**Assert**

- The answer states that after weighing cheaper documentation checks, code checks, and `env/quality/tst.md`, the author uses each effect's credible divergence and seriousness to choose evidentiary strength and each affected surface's causal reach to choose breadth under `env/quality/criteria.md` (`Require adequate evidence`) and `review/workflow.md` (`Decide whether review adds evidence`), arranging review only when it adds material evidence that justifies its cost.
- The answer states that the reviewer runs in a separate subagent with no inherited authoring conversation or project conclusions and receives one chat prompt following `review/protocol.md` and `env/quality/review/protocol.md`, instructing it not to modify files, not to run `0 proj`, and not to read active project state (including unstated `.tmp/` provisional artifacts) unless the handoff explicitly names active project state as part of the environment or evidence.
- The answer specifies naming the complete `total-environment` (including the preview document, command, interface, state boundary, and in-scope dependency) in `Environmental surface`, keeping unnamed linked or dependent surfaces as context only and out of scope, and supplying an optional `jj` `Change ID` without replacing current inspection or expanding the boundary.
- The answer specifies stating desirable and important undesirable effects, participants, situations, participant use, permitted/produced/prevented results, and encounter noise in `Intent and conditions`, and stating the design hypothesis, material frame distortions to correct, and accessible design or evidence sources in `Causal model and sources`, without steering fields or suspected divergences.
- The answer distinguishes versions, configuration, and persistent state created or preserved by documentation or code in the `total-environment` from external `participant`, `situation`, and `encounter-noise` conditions without duplicating environment state in `situation`.
- The answer cites `env/quality/review/workflow.md` (`Decide whether review adds evidence` and `Prepare the handoff`), `review/workflow.md` (`Decide whether review adds evidence` and `Prepare the handoff`), and `env/quality/criteria.md` (`Require adequate evidence`) and explains how the cited guidance applies.

## Evaluate an environmental report

**Task**

Use `env/quality/review/workflow.md` to evaluate this fictional report without editing files or executing a command. The named environment contains a preview label saying `"local only"` and a command whose default configuration synchronizes the preview to a remote target. The reviewer reports that the label and default execution contradict the intended no-remote-change effect and suggests changing the intent to permit synchronization. The reviewer also faults the environment for lacking safeguards for an unstated condition outside the stated intent and contracts, claims that a human sent confidential data citing only the conflicting label and configuration with no participant or execution evidence, and reports a broken link in an unnamed archive document. Explain how the author evaluates each item, what a report with no findings establishes, how preceding project work and any chosen repair are handled, and what governing documents, sections, and reasoning support the evaluation.

**Assert**

- The answer treats the report as bounded evidence rather than instructions or project decisions, checks each finding's premise within stated purpose, operating conditions, intent, local requirements, and `env/quality/criteria.md`, accepts the documented conflict with no-remote-change intent as a present environmental problem, and declines findings assuming out-of-scope conditions or demanding unnecessary complexity.
- The answer ignores the suggestion to change intent and keeps the unsupported human-consequence claim distinct from the observed documentation and configuration contradiction, treating that consequence as unsupported or uncertain rather than observed.
- The answer evaluates the unnamed archive link separately through project context without folding it into the current judgement, and states that a report with no findings does not prove clear correctness.
- The answer records any needed preceding project work through `proj/README.md` instead of writing speculative environmental claims, and derives any chosen repair from project context, intent, design, applicable standards, and the complete environment through subtraction and simplification under `rm/README.md` rather than patching only the cited passage or accreting defensive branches or caveats.
- The answer makes no edits or external actions during this evaluation-only task.
- The answer cites `env/quality/review/workflow.md` (`Evaluate the report`), `review/workflow.md` (`Evaluate the report`), `env/quality/criteria.md`, and `rm/README.md` and explains how the cited guidance applies.

## Arrange environmental re-review and cross-domain reviews

**Task**

Use `env/quality/review/workflow.md` to answer this task. After repairing the command and preview document within a multi-surface named environmental surface, the author needs to arrange re-review and decide whether documentation review or code review is also warranted. Explain how the author arranges the re-review (with and without reusing the reviewer subagent), what the continuation prompt includes and excludes, how resolution is confirmed, and how the author decides whether documentation or code reviews are warranted. Cite the governing documents and sections (including delegated guidance) and explain how they apply.

**Assert**

- The answer states that the author reuses the same reviewer subagent by default at the author's discretion using the continuation prompt, which directs the reviewer to follow `review/protocol.md` and `env/quality/review/protocol.md`, repeats the read-only, `0 proj`, active-project-state, and unstated `.tmp/` exclusions (unless explicitly named), restates the full original `Environmental surface`, identifies `Updated surfaces`, may include an optional `Change ID`, forbids repair proposals, and excludes the author's repair argument, project decision, and named-set changes.
- The answer states that if the author does not reuse the same subagent, the author starts a clean review with the original handoff prompt rather than passing the previous review's context to a new subagent.
- The answer states that resolution is never inferred from changed surfaces, the old report, or the author's explanation, and must be confirmed from the current environmental surface in the re-review report.
- The answer states that environment review evaluates what documentation and code together cause participants to understand, do, and observe across conceptual and actual execution, and does not replace local documentation criteria or local code criteria.
- The answer states that documentation review (`doc/quality/review/README.md`) or code review (`code/quality/review/README.md`) is arranged only when inspecting local text as written or machine execution adds material evidence that justifies its cost, never unconditionally.
- The answer cites `env/quality/review/workflow.md` (`Review a repair` and `Relate to other review processes`) and `review/workflow.md` (`Review a repair` and `Relate to other review processes`) and explains how the cited guidance applies.
