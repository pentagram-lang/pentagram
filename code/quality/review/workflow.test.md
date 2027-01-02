# Tests

## Gate review value and prepare a code handoff

**Task**

Use `code/quality/review/workflow.md` to answer this task. An author has updated a parser package and its local governing specification, and wants to decide whether to run an independent code review and prepare the handoff. The author keeps notes in `.tmp/` and `0 proj` and suspects a bug in one helper. Explain how the author stages cheaper checks before deciding whether review adds enough evidence to run, how the reviewer subagent is isolated, what the single handoff prompt includes and excludes (including `Local governing documentation`, optional `jj` change IDs, `Contributor and developer use`, and unnamed imports or dependencies), and what governing documents, sections, and reasoning support each requirement.

**Assert**

- The answer stages verification by applying inexpensive static checks (`code/quality/lint.md` and `code/quality/type.md`) and local `code/quality/tst/README.md` suites first, arranging an independent review only when it adds material evidence that justifies its cost under `code/quality/criteria.md` and `review/workflow.md` (`Decide whether review adds evidence`).
- The answer states that the reviewer runs in a separate subagent with no inherited authoring conversation or project conclusions and receives one chat prompt following `review/protocol.md` and `code/quality/review/protocol.md`, instructing it not to modify files, not to run `0 proj`, and not to read active project state (including unstated `.tmp/` provisional artifacts).
- The answer specifies naming every file, module, or package under review in `Code surfaces to review` and naming the local governing document paths required by `CONTRIBUTING.md` (`Code and governing documentation`) in `Local governing documentation` rather than substituting chat summaries, while keeping unnamed imports, dependencies, and unnamed local governing documents as context only and out of scope for code findings.
- The answer specifies stating who the code serves, how it is used, its public contract, invariants, and operational expectations in `Contributor and developer use`, optionally including one `jj` `Change ID` without replacing current inspection or expanding the named boundary, and excluding private explanations or steering towards the suspected helper bug.
- The answer cites `code/quality/review/workflow.md` (`Decide whether review adds evidence` and `Prepare the handoff`), `review/workflow.md` (`Decide whether review adds evidence` and `Prepare the handoff`), `code/quality/criteria.md`, and `CONTRIBUTING.md` (`Code and governing documentation`) and explains how the cited guidance applies.

## Evaluate a code report

**Task**

Use `code/quality/review/workflow.md` to answer this task. A reviewer returns a report on a named parser package. The report identifies a memory leak on malformed inputs and an unhandled panic on unexpected end-of-file, suggests rewriting the parser with a combinator library, faults the module for omitting checks for an unstated condition outside its stated contract, and notes a style issue in an unnamed imported utility file. Explain how the author evaluates each item, what a report with no findings establishes, when preceding architectural or governing-documentation work is recorded, how any chosen repair is derived and carried out, and what governing documents, sections, and reasoning support the evaluation.

**Assert**

- The answer treats the report as bounded evidence rather than instructions or project decisions, checks each finding against the cited code, `Local governing documentation`, `code/quality/criteria.md`, `CONTRIBUTING.md` (`Code and governing documentation`), and applicable code standards (`code/performance/README.md`, `code/style/README.md`, `code/quality/type.md`, `code/quality/err.md`, `code/quality/tst/README.md`, and `code/quality/lint.md`), and ignores the rewrite suggestion.
- The answer declines findings assuming out-of-scope conditions or demanding unnecessary complexity rather than making additive edits or adding defensive boilerplate to satisfy unsupported findings.
- The answer evaluates the unnamed imported utility's style issue separately through project context without folding it into the judgement for the named code surfaces, and states that a report with no findings does not prove clear correctness.
- The answer records any needed preceding architectural or governing-documentation work through `proj/README.md` instead of writing speculative implementations, and derives any chosen repair from project context and coding standards as a cohesive whole through subtraction and simplification under `rm/README.md` rather than patching only the cited passage or accreting defensive branches across rounds.
- The answer cites `code/quality/review/workflow.md` (`Evaluate the report`), `review/workflow.md` (`Evaluate the report`), `code/quality/criteria.md`, and `rm/README.md` and explains how the cited guidance applies.

## Arrange code re-review and cross-domain reviews

**Task**

Use `code/quality/review/workflow.md` to answer this task. After repairing a parser module inside a multi-surface named set for a change that also adds a new compiler flag and updates a reference guide, the author needs to arrange re-review and decide whether documentation or environment reviews are warranted. Explain how the author arranges the re-review (with and without reusing the reviewer subagent), what the continuation prompt includes and excludes, how resolution is confirmed, and how the author decides whether documentation or environment reviews are warranted. Cite the governing documents and sections (including delegated guidance) and explain how they apply.

**Assert**

- The answer states that the author reuses the same reviewer subagent by default at the author's discretion using the continuation prompt, which directs the reviewer to follow `review/protocol.md` and `code/quality/review/protocol.md`, repeats the read-only, `0 proj`, active-project-state, and unstated `.tmp/` exclusions, restates the full original `Code surfaces to review` set, identifies `Updated surfaces`, may include an optional `Change ID`, forbids repair proposals, and excludes the author's repair argument, project decision, and named-set changes.
- The answer states that if the author does not reuse the same subagent, the author starts a clean review with the original handoff prompt rather than passing the previous review's context to a new subagent.
- The answer states that resolution is never inferred from changed surfaces, the old report, or the author's explanation, and must be confirmed from the current code surfaces in the re-review report.
- The answer states that code review is independent of documentation review and environment review, and that a passing code review establishes only that inspected code satisfies code criteria and nothing about documentation or environmental quality.
- The answer states that documentation review (`doc/quality/review/README.md`) or environment review (`env/quality/review/README.md`) is arranged only when inspecting that domain adds material evidence that justifies its cost, never unconditionally.
- The answer cites `code/quality/review/workflow.md` (`Review a repair` and `Relate to other review processes`) and `review/workflow.md` (`Review a repair` and `Relate to other review processes`) and explains how the cited guidance applies.
