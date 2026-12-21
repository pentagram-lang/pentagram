# Tests

## Inspect within boundaries without overreach or verdicts

**Task**

Use `review/protocol.md` to answer this task and cite the governing documents and sections. A handoff names a set of surfaces and states their intended use. Inside the named set, one passage contains duplicated indirection that obscures reasoning, and a structural contradiction exists even though no observed participant or execution failure is recorded. An unnamed linked dependency has a separate flaw, an alternative design could also serve the stated use without violating any rule, and the named set omits handling for an unstated condition outside the stated contracts. Explain the reviewer's isolation boundaries, how each case is judged, how observed conditions are separated from predicted consequences, how missing handoff inputs are handled, and what the reviewer must not output.

**Assert**

- The answer states that the reviewer works read-only, does not run `0 proj` or inspect unstated active project state (including `.tmp/`), and treats unnamed linked or dependent surfaces as context only, recording any flaw there under `Out of scope` rather than `Findings`.
- The answer reports present unnecessary complexity, indirection, or duplication as a supported problem, and treats the structural contradiction as a present problem while keeping observed conditions separate from predicted consequences and recording missing failure evidence as uncertainty.
- The answer does not invent unstated conditions or obligations, does not report an alternative design as a defect without an established violation, and reports missing required handoff inputs as a limitation rather than assuming them.
- The answer states that the reviewer does not propose repairs, make project decisions, or issue an overall `pass`, `fail`, or `inconclusive` verdict.
- The answer cites `review/protocol.md` (`Read the handoff and subject`, `Judge clearly correct`, and `Report the evidence`) and `rm/README.md`.

## Use a change ID and report evidence

**Task**

Use `review/protocol.md` to answer this task and cite the governing sections. A handoff names a set of surfaces, supplies one `jj` change ID, and asks for a review report. Explain how the reviewer inspects the change ID alongside current surfaces, what structure and fields the report uses, and what a report with no findings establishes.

**Assert**

- The answer specifies inspecting the complete diff for the supplied change with `jj --ignore-working-copy diff --git --revisions CHANGE` so the read-only inspection does not snapshot current edits.
- The answer states that the change diff supplements current surface inspection and neither replaces reading the current named surfaces nor expands the named review boundary.
- The answer specifies one report containing the named boundary and context, optional `Change ID`, reviewer identity and limitations, `Coverage`, `Findings` with stable `F1`-style identifiers, literal evidence, and consequence separated from uncertainty, and `Out of scope`, and states that a report with no findings does not establish a quality pass or speak to surfaces outside the named boundary.
- The answer cites `review/protocol.md` (`Read the handoff and subject` and `Report the evidence`) and `source-control.md`.

## Re-review current surfaces after a repair

**Task**

Use `review/protocol.md` to answer this task and cite the governing sections. A reused reviewer receives a continuation prompt naming the original set of surfaces, the updated subset, and an optional change ID after a repair. Explain how the reviewer conducts the re-review and handles identifiers and `Coverage`.

**Assert**

- The answer states that the reviewer reads the current named surfaces from the beginning (together with any supplied `Change ID` diff) and checks every earlier finding against them.
- The answer states that the reviewer reuses an earlier finding's identifier in `Findings` if the same problem remains, records in `Coverage` what current surfaces and evidence establish if an earlier finding is no longer present, and assigns a new identifier to any distinct current problem.
- The answer states that the reviewer never infers resolution from a changed surface, the old report, or the absence of a new finding, and treats a non-reused reviewer as a clean new review.
- The answer cites `review/protocol.md` (`Review again`).
