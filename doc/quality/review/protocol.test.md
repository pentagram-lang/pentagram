# Tests

## Inspect named documents without overreach

**Task**

Use `doc/quality/review/protocol.md` to answer this task. A handoff names a set of documents, may include one `jj` change ID, and states `Reader and use`. Inside the named set, the main document's central claim is accurate, but a deviation from an applicable house-style rule makes a critical condition hard to follow, and repeated procedural rules across sections create unnecessary volume and indirection. The document omits detail for an unstated condition outside the stated reader use and governing contracts, and links to an unnamed document that has a separate style problem. Another design could also express the claim without violating any standard. This summary omits exact document paths and literal passages.

Explain the reviewer's isolation boundaries, how each case (including reading path, sentence flow, voice, omissions, and missing paths or literal passages) is judged, what `# Documentation review report` records and excludes, and what governing documents, sections, and reasoning support the inspection.

**Assert**

- The answer states that the reviewer works read-only without modifying files, does not run `0 proj`, and does not inspect active project state or unstated `.tmp/` provisional artifacts, treating unnamed linked documents as context only and recording any problem noticed there under `Out of scope` rather than `Findings`.
- The answer inspects every named document as written against `doc/quality/criteria.md`, `doc/meaning/README.md`, `doc/structure/README.md`, `doc/style/README.md`, `rm/README.md`, and local documentation, treating reading path (`doc/structure/topology.md`), sentence flow (`doc/style/house.md`), and voice (`doc/style/house.md`) as part of the complete criteria rather than a narrow checklist.
- The answer reports the house-style deviation as a correctness problem with its reader consequence, and reports present unnecessary complexity, volume, indirection, or duplication as a supported problem under `rm/README.md`.
- The answer judges within stated purpose, operating conditions, and governing contracts without inventing unstated conditions or obligations, does not report the alternative design as a defect without an established violation, and reports missing required handoff inputs or unprovided literal locations as limitations rather than fabricating paths or quotations.
- The answer uses the `# Documentation review report` form (`Documents`, `Reader and use`, `Change ID (if supplied)`, `Reviewer`, `Coverage`, `Findings` with `F1`-style entries, and `Out of scope`), keeps observed text separate from predicted reader consequence and uncertainty, proposes no repairs, makes no project decisions, and issues no `pass`, `fail`, or `inconclusive` verdict.
- The answer cites `doc/quality/review/protocol.md` (`Read the handoff and documentation`, `Judge documentation`, and `Report the evidence`), `review/protocol.md` (`Read the handoff and subject`, `Judge clearly correct`, and `Report the evidence`), `doc/quality/criteria.md`, and `rm/README.md` and explains how the cited guidance applies.

## Review changed documents

**Task**

Use `doc/quality/review/protocol.md` to answer this task. A handoff names a set of documents, gives one `jj` change ID, and states `Reader and use`. The current documents add a clear explanation while removing a condition required by the governing standard. Explain how the reviewer uses the change ID alongside current inspection, what `# Documentation review report` records (including what the added explanation or absence of other findings establishes), and what governing documents, sections, and reasoning support the review.

**Assert**

- The answer specifies reading the current named documents as written and inspecting the complete diff for the supplied change with `jj --ignore-working-copy diff --git --revisions CHANGE` so the read-only inspection does not snapshot current edits.
- The answer states that the diff supplements current surface inspection and neither replaces reading the current named documents nor expands the named boundary.
- The answer reports the removed required condition as a supported problem with exact location, literal text, `Standard and evidence`, and `Reader consequence and uncertainty` in `# Documentation review report`.
- The answer records the supplied `Change ID` and any evidence limitation, and does not treat the new explanation, a likely repair, or the absence of another finding as establishing a quality pass.
- The answer cites `doc/quality/review/protocol.md` (`Read the handoff and documentation`, `Judge documentation`, and `Report the evidence`), `review/protocol.md` (`Read the handoff and subject`, `Judge clearly correct`, and `Report the evidence`), and `source-control.md` (`Working copy`) and explains how the cited guidance applies.

## Re-review current documents after a repair

**Task**

Use `doc/quality/review/protocol.md` to answer this task. After a repair, a reused reviewer receives a continuation prompt restating the full named document set, identifying the updated documents, and optionally supplying a `jj` change ID. Explain how the reviewer conducts the re-review, updates `Findings` identifiers and `Coverage`, handles non-reused reviewers and resolution claims, and what governing documents, sections, and reasoning support the re-review.

**Assert**

- The answer states that the reviewer reads the current named documents from the beginning (together with any supplied `Change ID` diff) and checks every earlier finding against the current text.
- The answer states that the reviewer reuses an earlier finding's identifier in `Findings` if the same problem remains, records in `Coverage` what the current text and evidence establish if it is no longer present, and assigns a new identifier to any distinct current problem.
- The answer states that the reviewer never infers resolution merely because a passage changed, because the old report says so, or because no new finding was reported, and does not decide whether the repair succeeded.
- The answer states that if a new reviewer conducts the re-review, it is treated as a clean new review rather than carrying earlier review context into it.
- The answer cites `doc/quality/review/protocol.md` (`Report the evidence`) and `review/protocol.md` (`Review again`) and explains how the cited guidance applies.
