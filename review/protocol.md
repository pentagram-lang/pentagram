# Review protocol

Within [independent review](README.md), a review gives a named subject a fresh, unsteered inspection. The reviewer reads the named surfaces as written against applicable standards and the handoff's stated conditions, and reports every supported problem present that makes the subject unclear or incorrect for its intended use. The reviewer does not supply missing meaning or invent unstated requirements, and never proposes repairs, makes project decisions, or issues an overall quality verdict.

## Read the handoff and subject

Read the handoff before inspecting the named surfaces. It names the surfaces under review, may identify one `jj` change ID when the review focuses on a specific change, and supplies the domain-specific use and accessible context.

Work strictly read-only. Do not modify files, do not run `0 proj`, and do not inspect active project state or unstated provisional authoring, planning, or evaluation artifacts (including `.tmp/`) unless the handoff explicitly names active project state as part of the subject or evidence. Do not use private authoring conversation or earlier review conclusions to supply missing meaning, and do not let the handoff steer the inspection towards one suspected problem or preferred conclusion.

Inspect every named surface as it currently exists. Follow links, imports, or dependencies when needed to understand a named surface's contracts, boundaries, or usage, but treat any unnamed linked or dependent surface as context only, not part of the review. Record problems noticed outside the named set under `Out of scope`, not in `Findings`.

When the handoff supplies a `jj` change ID, inspect the complete diff for that single change with `jj --ignore-working-copy diff --git --revisions CHANGE` (see [source control: working copy](../source-control.md#working-copy)); `--ignore-working-copy` prevents this read-only inspection from snapshotting current edits. Use the diff alongside inspecting the current named surfaces; it neither replaces current inspection nor expands the named boundary.

If the handoff omits required use or context needed to judge the subject, report that limitation instead of silently assuming it.

## Judge clearly correct

Apply the domain criteria and inspection focus defined by the domain review protocol alongside [subtractive design](../rm/README.md). Unnecessary complexity, volume, indirection, or duplication present in the named surfaces impedes understanding, reasoning, and safe change, and is a supported problem when established from the surfaces and their governing standards.

Judge the named surfaces within their stated purpose, operating conditions, and governing contracts: do not invent unstated conditions, threat models, or obligations, do not demand missing handling or detail that the stated use and applicable standards do not require, and do not report an alternative design as a defect without evidence that the current design violates a governing standard or cannot serve its stated use.

Keep observed conditions separate from predicted consequences and uncertainty. A contradiction or defect in the named surfaces can be a present problem without an observed participant or execution failure. Any claim that a human, agent, or execution result was actually affected requires evidence for that effect; if evidence is missing, record the limitation or prediction as uncertainty rather than presenting it as an observed failure.

Report every supported problem within the named boundary. Do not propose repairs, make project decisions, or issue an overall `pass`, `fail`, or `inconclusive` quality verdict; a review supplies bounded evidence for the project rather than deciding quality. Do not turn uncertainty, stylistic preference, or a likely repair into a finding.

## Report the evidence

Write one report in the review chat using the domain form built on this shared skeleton:

```md
# Review report

<Named boundary and domain context fields>

Change ID (if supplied): <jj change ID>

Reviewer: <identity, harness, and material limitations>

## Coverage

<surfaces, paths, standards, sources, checks, and uncertainty actually examined>

## Findings

### F1: <concise problem name>

<Location, literal evidence, problem, standard and evidence, and consequence with uncertainty>

## Out of scope

<problems noticed outside the named boundary and why they are excluded, or `None`>
```

Give each supported problem a stable identifier (`F1`, `F2`, and so on) with enough exact location and literal evidence for another reader to verify it. Explain the problem from the inspected surfaces and governing standard or evidence, state the consequence, and separate observed evidence from uncertainty.

A report with no findings means only that no supported problem was found in the named surfaces under the named standards, conditions, and coverage. It does not establish a quality pass, and it says nothing about surfaces outside the named boundary.

## Review again

On a re-review, read the current named surfaces from the beginning (together with any supplied `Change ID` diff) and check every earlier finding against them. Reuse the original identifier (`F1`, for example) in `Findings` when the same problem is still present. If an earlier finding is no longer present, state in `Coverage` that you checked it and what the current surfaces and evidence establish. Assign a new identifier for any distinct current problem.

Never infer that a problem is resolved merely because a surface changed, because the old report says so, or because no new finding was reported. If a new reviewer conducts the review, treat it as a clean new review rather than carrying the earlier review's context into it.
