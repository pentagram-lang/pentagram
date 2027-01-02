# Tests

## Judge the named environment

**Task**

Use `env/quality/review/protocol.md` to review this named environment summary. The handoff names a preview document, implementing command, target-selection interface, and changeable state in `Environmental surface`, supplies one `jj` change ID, and supplies `Intent and conditions` (local preview with no remote change for humans and agents) and `Causal model and sources`. The document says `"local only"`, the command's default configuration synchronizes the preview to a remote target, and redundant wrapper options and duplicated guidance impede reasoning and safe use. The environment lacks handling for an unstated condition outside the stated intent and contracts. No evidence shows that a participant followed the instruction or that execution changed remote state. An unnamed linked document has a separate issue.

Explain the reviewer's isolation boundaries, how the change ID and encounter conditions are inspected, how each case and any omitted required handoff input are judged, what `# Environment review report` records and excludes, and what governing documents, sections, and reasoning support the review.

**Assert**

- The answer states that the reviewer works read-only without modifying files, does not run `0 proj`, and inspects active project state or unstated `.tmp/` provisional artifacts only when the handoff explicitly names active project state as part of the environment or evidence, treating unnamed linked or dependent surfaces as context only and recording any issue there under `Out of scope`.
- The answer distinguishes state created or preserved by documentation or code in the total environment from external participant, situation, and encounter-noise conditions using `env/theory.md` (`Environmental encounter`), and traces the causal path from each participant's situation through exposed required and exploratory reading, actions, constraints, feedback, and state across conceptual and actual execution.
- The answer inspects the complete diff for the supplied change ID with `jj --ignore-working-copy diff --git --revisions CHANGE` so read-only inspection does not snapshot current edits, noting that the diff supplements current inspection without replacing current surfaces or expanding the named boundary.
- The answer treats the document-and-default contradiction as a present environmental problem without observed failure evidence, reports present unnecessary complexity, indirection, or duplication under `rm/README.md`, declines inventing unstated conditions or obligations outside the stated intent and contracts, and reports missing required handoff inputs as a limitation rather than assuming them.
- The answer uses the `# Environment review report` form (`Environmental surface`, `Intent and conditions`, `Change ID (if supplied)`, `Reviewer`, `Coverage`, `Findings` with `F1` fields, and `Out of scope`), keeps observed conditions separate from predicted participant or system consequences and uncertainty, proposes no repairs, makes no project decisions, and issues no `pass`, `fail`, or `inconclusive` verdict.
- The answer cites `env/quality/review/protocol.md` (`Read the handoff and environment`, `Judge the environment`, and `Report the evidence`), `review/protocol.md` (`Read the handoff and subject`, `Judge clearly correct`, and `Report the evidence`), `env/quality/criteria.md`, `env/theory.md` (`Environmental encounter`), `rm/README.md`, and `source-control.md` (`Working copy`) and explains how the cited guidance applies.

## Review current evidence again

**Task**

Use `env/quality/review/protocol.md` to answer this task. After a repair, a reused reviewer receives a continuation prompt restating the full original `Environmental surface`, identifying the command and preview document as `Updated surfaces`, and optionally supplying a `jj` change ID. The previous report found a document-and-execution contradiction and also claimed an unsupported human consequence. Explain how the reviewer conducts the re-review, updates `Findings` identifiers and `Coverage`, handles unsupported consequences, resolution claims, and non-reused reviewers, and cite the governing documents and sections (including delegated guidance) while explaining how they apply.

**Assert**

- The answer states that the reviewer reads the current named environmental surface from the beginning (together with any supplied `Change ID` diff) and checks every earlier finding against it.
- The answer states that the reviewer reuses the earlier identifier in `Findings` if the same contradiction remains, records in `Coverage` what the current environment and evidence establish if it is no longer present, and assigns a new identifier to any distinct current problem.
- The answer keeps unsupported participant or execution consequences distinct from observed conditions and records missing evidence as uncertainty.
- The answer never infers resolution merely because surfaces changed, because the old report says so, or because no new finding was reported, does not propose repairs or issue a verdict, and treats a non-reused reviewer as a clean new review.
- The answer cites `env/quality/review/protocol.md` (`Report the evidence`) and `review/protocol.md` (`Review again`) and explains how the cited guidance applies.
