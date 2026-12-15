# Tests

## Gate review value and prepare an isolated handoff

**Task**

Use `review/workflow.md` to answer this task and cite the governing sections. An author has changed files with passing static checks and wants to decide whether to run an independent review and, if warranted, prepare the handoff prompt. The author knows a likely root cause and keeps notes in `.tmp/` and `0 proj`. Explain how the author decides whether review adds evidence, what goes into the single handoff prompt, how the subagent is isolated, and how named scope, linked or imported context, optional `jj` change IDs, and author notes are handled.

**Assert**

- The answer states that review is not automatic, that cheaper checks and tests run before review, and that review is arranged only when inspecting the surfaces as written can add material evidence that justifies its cost.
- The answer states that the reviewer runs in a separate subagent with no inherited authoring conversation or project conclusions and receives one handoff prompt instructing it not to modify files, not to run `0 proj`, and not to read active project state or unstated `.tmp/` provisional artifacts.
- The answer states that the handoff names every surface under review, excludes private explanations or steering towards the author's suspected root cause, and treats unnamed linked, imported, or dependent surfaces as context only and out of scope for findings.
- The answer states that one optional `jj` change ID may be supplied for a change-focused review and neither replaces current surface inspection nor expands the named boundary.
- The answer cites `review/workflow.md` (`Decide whether review adds evidence` and `Prepare the handoff`).

## Evaluate a report and repair subtractively

**Task**

Use `review/workflow.md` to answer this task and cite the governing documents and sections. A reviewer returns a report containing one supported defect inside the named set, a suggestion to patch the passage with a defensive wrapper, a complaint about an unstated obligation outside the stated contracts, a preference for an alternative design with no established violation, and an observation on an unnamed dependency. Explain how the author evaluates each item, what a report with no findings establishes, and how any chosen repair is carried out.

**Assert**

- The answer treats the report as evidence rather than instructions or a project decision, checks each finding against the cited surface and governing standards, and ignores the repair suggestion.
- The answer declines findings based on out-of-scope conditions, unstated obligations, or an alternative design without an established violation, rather than making additive edits to satisfy unsupported findings.
- The answer evaluates the unnamed dependency observation separately through project context without folding it into the current review's judgement, and states that a report with no findings does not prove clear correctness.
- The answer derives any chosen repair from project context and governing standards and repairs the subject as a cohesive whole through subtraction and simplification rather than patching only the cited passage or accreting wrappers across rounds.
- The answer cites `review/workflow.md` (`Evaluate the report`) and `rm/README.md`.

## Arrange re-review and gate cross-domain reviews

**Task**

Use `review/workflow.md` to answer this task and cite the governing sections. After repairing one surface in a multi-surface named set, the author needs to arrange re-review and decide whether the work also warrants reviews in other quality domains. Explain how the author runs a re-review with and without reusing the subagent, what the continuation prompt includes and excludes, how resolution is confirmed, and how cross-domain reviews are decided.

**Assert**

- The answer states that the author reuses the same subagent by default at the author's discretion, restating the full original named set, the updated surfaces, any optional change ID, and the read-only, `0 proj`, active-project-state, and unstated `.tmp/` exclusions, without changing the named set or passing the author's repair argument or project decision.
- The answer states that if the author does not reuse the subagent, the author starts a clean review with the original handoff rather than passing old review context to a new subagent.
- The answer states that resolution is never inferred from a changed passage, old report, or author explanation, and must be confirmed from current surfaces in the re-review report.
- The answer states that review processes across quality domains are independent, none substitutes for another, and an additional domain review is arranged only when it adds material evidence justifying its cost rather than unconditionally.
- The answer cites `review/workflow.md` (`Review a repair` and `Relate to other review processes`).
