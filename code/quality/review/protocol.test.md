# Tests

## Inspect named code without overreach

**Task**

Use `code/quality/review/protocol.md` to answer this task. A handoff names a set of code surfaces and their `Local governing documentation`, may include one `jj` change ID, and states `Contributor and developer use`. Inside the named code, a function computes expected results on typical inputs, but an unchecked boundary condition panics on untrusted external input, a hot loop uses scattered heap allocations across a large workload scale regime (`n`), and duplicated wrapper indirection impedes reasoning. One behaviour required by `Local governing documentation` is unimplemented. An unstated condition outside the stated use and governing contracts is unhandled. An unnamed imported utility has a separate performance inefficiency, and another architectural pattern could also express the logic without violating any standard. This summary omits exact file paths and literal code.

Explain the reviewer's isolation boundaries, how each case (including `Local governing documentation` conformance, failure handling, workload-proportional mechanical sympathy, unnecessary complexity, out-of-scope dependencies, alternative design, and missing file paths or literal code) is judged, what `# Code review report` records and excludes, and what governing documents, sections, and reasoning support the inspection.

**Assert**

- The answer states that the reviewer works read-only without modifying files, does not run `0 proj`, and does not inspect active project state or unstated `.tmp/` provisional artifacts, treating unnamed imported files, dependencies, and unnamed local governing documents as context only and recording any flaw noticed outside the named code surfaces under `Out of scope` rather than `Findings`.
- The answer inspects every named code surface alongside `Local governing documentation` against `code/quality/criteria.md`, `CONTRIBUTING.md` (`Code and governing documentation`), `code/performance/README.md`, `code/style/README.md`, `code/quality/type.md`, `code/quality/err.md`, `code/quality/tst/README.md`, `code/quality/lint.md`, and `rm/README.md`, without filling gaps in code or missing governing documentation from private assumptions.
- The answer reports the panic on untrusted external input (`code/quality/err.md`), the unimplemented behaviour required by `Local governing documentation`, the unaddressed workload-regime memory-layout issue where `n` warrants contiguous layout, and present unnecessary complexity, indirection, or duplication under `rm/README.md` as supported problems with their execution or maintenance consequences.
- The answer judges within stated purpose, operating conditions, and governing contracts without inventing unstated conditions or obligations, does not report the alternative architectural pattern as a defect without an established violation, and reports missing required handoff inputs or unprovided literal locations as limitations rather than fabricating paths or code.
- The answer uses the `# Code review report` form (`Code surfaces`, `Local governing documentation`, `Contributor and developer use`, `Change ID (if supplied)`, `Reviewer`, `Coverage`, `Findings` with `F1`-style entries, and `Out of scope`), keeps observed code separate from predicted consequences and uncertainty, proposes no repairs, makes no project decisions, and issues no `pass`, `fail`, or `inconclusive` verdict.
- The answer cites `code/quality/review/protocol.md` (`Read the handoff and code`, `Judge code`, and `Report the evidence`), `review/protocol.md` (`Read the handoff and subject`, `Judge clearly correct`, and `Report the evidence`), `code/quality/criteria.md`, and `rm/README.md` and explains how the cited guidance applies.

## Review changed code

**Task**

Use `code/quality/review/protocol.md` to answer this task. A handoff names a set of code surfaces and their `Local governing documentation`, gives one `jj` change ID, and states `Contributor and developer use`. The current code adds a faster path for common inputs while removing an invariant check required by `Local governing documentation` and the public contract. Explain how the reviewer uses the change ID alongside current inspection, what `# Code review report` records (including what the faster path or absence of other findings establishes), and what governing documents, sections, and reasoning support the review.

**Assert**

- The answer specifies inspecting the current named code surfaces as written alongside `Local governing documentation` and inspecting the complete diff for the supplied change with `jj --ignore-working-copy diff --git --revisions CHANGE` so the read-only inspection does not snapshot current edits.
- The answer states that the diff supplements current code inspection and neither replaces reading the current named code surfaces nor expands the named boundary.
- The answer reports the removed invariant check as a supported defect with exact location, literal code, `Standard and evidence`, and `Execution or maintenance consequence and uncertainty` in `# Code review report`.
- The answer records the supplied `Change ID` and any evidence limitation, and does not treat the faster path, a likely repair, or the absence of another finding as establishing a quality pass.
- The answer cites `code/quality/review/protocol.md` (`Read the handoff and code`, `Judge code`, and `Report the evidence`), `review/protocol.md` (`Read the handoff and subject`, `Judge clearly correct`, and `Report the evidence`), and `source-control.md` (`Working copy`) and explains how the cited guidance applies.

## Re-review current code after a repair

**Task**

Use `code/quality/review/protocol.md` to answer this task. After a repair, a reused reviewer receives a continuation prompt restating the full named code surface set, identifying the updated surfaces, and optionally supplying a `jj` change ID. Explain how the reviewer conducts the re-review, updates `Findings` identifiers and `Coverage`, handles non-reused reviewers and resolution claims, and what governing documents, sections, and reasoning support the re-review.

**Assert**

- The answer states that the reviewer reads the current named code surfaces from the beginning (together with any supplied `Change ID` diff) and checks every earlier finding against the current code and `Local governing documentation`.
- The answer states that the reviewer reuses an earlier finding's identifier in `Findings` if the same problem remains, records in `Coverage` what the current code and evidence establish if it is no longer present, and assigns a new identifier to any distinct current problem.
- The answer states that the reviewer never infers resolution merely because a surface changed, because the old report says so, or because no new finding was reported, and does not decide whether the repair succeeded.
- The answer states that if a new reviewer conducts the re-review, it is treated as a clean new review rather than carrying earlier review context into it.
- The answer cites `code/quality/review/protocol.md` (`Report the evidence`) and `review/protocol.md` (`Review again`) and explains how the cited guidance applies.
