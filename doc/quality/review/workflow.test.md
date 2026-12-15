# Tests

## Gate review value and prepare a handoff

**Task**

Use `doc/quality/review/workflow.md` to answer this task. An author updates a recovery guide, and mechanical lint passes. The author keeps notes in `.tmp/` and `0 proj` and suspects a specific wording flaw. Explain how the author decides whether a documentation review adds enough evidence to run, how the reviewer subagent is isolated, what the single handoff prompt includes and excludes (including optional `jj` change IDs, `Reader and use`, accessible context, and linked documents), and what governing documents, sections, and reasoning support each requirement.

**Assert**

- The answer states that the author exhausts cheaper mechanical lint and direct inspection first and arranges a documentation review only when it adds material evidence that justifies its cost under `doc/quality/criteria.md` (`Weigh adequate evidence`) and `review/workflow.md` (`Decide whether review adds evidence`).
- The answer states that the reviewer runs in a separate subagent with no inherited authoring conversation or project conclusions and receives one prompt built from the handoff template rather than private explanations or steering towards the suspected wording flaw.
- The answer specifies that the prompt instructs the reviewer to follow `review/protocol.md` and `doc/quality/review/protocol.md`, not to modify files, not to run `0 proj`, and not to read active project state (including unstated `.tmp/` provisional artifacts).
- The answer specifies that the handoff names every document path under review in `Documents to review`, states who the documentation serves and what those readers need to understand or do in `Reader and use` along with accessible context, and optionally includes one `jj` `Change ID` without replacing current inspection or expanding the named boundary.
- The answer states that unnamed linked documents serve as context only and remain out of scope for findings.
- The answer cites `doc/quality/review/workflow.md` (`Decide whether review adds evidence` and `Prepare the handoff`), `review/workflow.md` (`Decide whether review adds evidence` and `Prepare the handoff`), and `doc/quality/criteria.md` (`Weigh adequate evidence`) and explains how the cited guidance applies.

## Evaluate a documentation report

**Task**

Use `doc/quality/review/workflow.md` to answer this task. A reviewer returns a report on a named recovery guide. The report identifies one supported false condition, suggests a patch for that passage, faults the guide for omitting an unstated condition outside its stated reader use and governing contracts, and notes an issue in an unnamed linked document. Explain how the author evaluates each item, what a report with no findings establishes, how preceding project work and any chosen repair are handled, and what governing documents, sections, and reasoning support the evaluation.

**Assert**

- The answer treats the report as bounded evidence rather than instructions or project decisions, checks each finding against the cited text, `doc/quality/criteria.md`, and local documentation contracts, and ignores the repair suggestion.
- The answer declines findings based on out-of-scope conditions or unnecessary complexity rather than making additive edits to satisfy unsupported findings.
- The answer evaluates the unnamed linked document's issue separately through project context without folding it into the judgement for the named documents, and states that a report with no findings does not prove clear correctness.
- The answer records any needed preceding project work through `proj/README.md` instead of writing speculative documentation, and derives any chosen repair from project context and documentation standards as a cohesive whole through subtraction and simplification under `rm/README.md` rather than patching only the cited passage or accreting caveats across rounds.
- The answer cites `doc/quality/review/workflow.md` (`Evaluate the report`), `review/workflow.md` (`Evaluate the report`), `doc/quality/criteria.md`, and `rm/README.md` and explains how the cited guidance applies.

## Arrange re-review and cross-domain reviews

**Task**

Use `doc/quality/review/workflow.md` to answer this task. After repairing one document in a multi-document named set that documents executable shell commands, the author needs to arrange re-review and decide whether code or environment reviews are warranted. Explain how the author arranges the re-review (with and without reusing the reviewer subagent), what the continuation prompt includes and excludes, how resolution is confirmed, and how the author decides whether to arrange code or environment reviews. Cite the governing documents and sections (including delegated guidance) and explain how they apply.

**Assert**

- The answer states that the author reuses the same reviewer subagent by default at the author's discretion using the continuation prompt, which directs the reviewer to follow `review/protocol.md` and `doc/quality/review/protocol.md`, repeats the read-only, `0 proj`, active-project-state, and unstated `.tmp/` exclusions, restates the full original `Documents to review` set, identifies `Updated documents`, may include an optional `Change ID`, forbids repair proposals, and excludes the author's repair argument, project decision, and named-set changes.
- The answer states that if the author does not reuse the same subagent, the author starts a clean review with the original handoff prompt rather than passing the previous review's context to a new subagent.
- The answer states that resolution is never inferred from a changed passage, the old report, or the author's explanation, and must be confirmed from the current documents in the re-review report.
- The answer states that documentation review is independent of code review and environment review, and that a passing documentation review establishes only that inspected text satisfies documentation criteria and nothing about code execution or environmental effects.
- The answer states that code review (`code/quality/review/README.md`) or environment review (`env/quality/review/README.md`) is arranged only when inspecting that domain adds material evidence that justifies its cost, never unconditionally.
- The answer cites `doc/quality/review/workflow.md` (`Review a repair` and `Relate to other review processes`) and `review/workflow.md` (`Review a repair` and `Relate to other review processes`) and explains how the cited guidance applies.
