# Review workflow

Within [independent review](README.md), the author asks an independent reviewer to inspect a named subject as written and report every supported problem present that makes it unclear or incorrect for its intended use. This workflow governs the author's responsibilities—gating whether review adds evidence, isolating the handoff, evaluating reports, and arranging follow-up or cross-domain reviews—while the [review protocol](protocol.md) governs the reviewer.

## Decide whether review adds evidence

Review is not automatic for every change. Exhaust cheaper checks and direct verification—such as linters, type checks, and automated tests—before investing compute and attention in an independent review.

Arrange review when inspecting the named surfaces as written can reveal material problems that available checks, tests, or records do not establish. Weigh the material evidence a review can add against the cost of preparing and running it, using the domain quality criteria to choose the smallest set of reviews that makes the complete evidence adequate.

## Prepare the handoff

Start every review in a separate subagent that has no inherited authoring conversation or project conclusions, and invoke it with a single chat prompt built from the domain template. Never pass authoring conversation, private explanations, repair arguments, or earlier review conclusions, and never steer the reviewer towards a suspected problem or preferred conclusion. If a surface needs a private explanation to make sense, the review should discover that problem.

Instruct the reviewer in the prompt not to modify files, not to run `0 proj`, and not to read active project state or unstated provisional artifacts (including `.tmp/`), unless the domain handoff explicitly names active project state as part of the subject or evidence.

Name every surface under review by path or boundary. The reviewer may follow links, imports, or dependencies to understand a named surface, but any unnamed surface is context only and out of scope for findings. Supply the intended use and accessible domain context required by the domain workflow.

When the review focuses on a specific change, supply one optional `jj` `Change ID` in the handoff so the reviewer can inspect its complete diff with `jj --ignore-working-copy diff --git --revision CHANGE` (see [source control: working copy](../source-control.md#working-copy)). The diff adds change evidence alongside inspecting the current named surfaces; it neither replaces current inspection nor expands the named boundary.

## Evaluate the report

The reviewer returns one report in the review chat. Treat its findings as bounded evidence, not instructions or project decisions, and ignore any repair suggestions.

Read each finding against the cited surface, evidence, and governing standards. Check whether the finding's premise holds within the subject's stated purpose, operating conditions, and governing contracts. Decline findings that assume out-of-scope conditions, demand obligations that would add unnecessary complexity under [subtractive design](../rm/README.md), or fault an alternative design without an established violation; do not treat a report with no findings as a required gate or make additive edits merely to satisfy unsupported findings.

A finding outside the named boundary is out of scope for the current review. Evaluate it separately using project context without adding it to the quality judgement for the named surfaces.

Use the report as evidence in the complete quality judgement. A report with no findings means only that the reviewer found no supported problem under the review's conditions and coverage; it does not prove clear correctness. Decide next steps through the [project workflow](../proj/README.md). When findings show that preceding project work is needed before clearly correct surfaces can be produced, record that work through the project workflow instead of repairing from an unsupported conclusion or writing speculative claims.

If the project chooses a repair, derive it from project context and governing standards rather than from a reviewer suggestion. Under [subtractive design: repair what supports the defect](../rm/README.md#repair-what-supports-the-defect), repair the subject as a cohesive whole through subtraction and simplification where possible rather than patching only the cited passage or accreting incremental workarounds (such as defensive branches, caveats, or wrappers) across rounds.

## Review a repair

After a repair, reuse the same reviewer subagent by default, at the author's discretion, when its investigative context helps re-check prior findings. Use the domain continuation prompt to restate the full named set from the original handoff, identify which surfaces in that set were updated, supply an optional `Change ID` when focusing on a specific change, repeat the read-only (`do not modify files`), `0 proj`, active-project-state, and unstated `.tmp/` exclusions, and forbid repair proposals. Do not change the set of surfaces under review unless starting a new review, and do not pass the author's repair argument or project decision.

Never infer that a problem is resolved merely because a passage changed, because the old report says so, or because the author explains the repair. Require the re-review report to confirm from the current surfaces whether each earlier finding remains present (reusing its identifier in `Findings`) or is resolved (recorded with current evidence in `Coverage`), and to assign new identifiers to distinct current problems.

If the author does not reuse the same subagent, start a clean review with the domain handoff prompt rather than passing the previous review's context to a new subagent.

## Relate to other review processes

Each review process evaluates its subject against its own quality criteria, and no review type replaces or substitutes for another. A report with no findings in one domain establishes nothing about quality in another.

When a change spans quality domains—such as documentation, code, and environment quality—arrange a review in another domain only when inspecting that domain can add material evidence beyond cheaper checks and existing records that justifies its cost. Never treat cross-domain reviews as unconditional obligations.
