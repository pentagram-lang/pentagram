# Review workflow

Within [review](README.md), the author asks an independent reviewer to inspect a named set of code surfaces as written and report every supported problem present that makes the code unclear or incorrect for its intended use. This workflow specifies the code-specific inputs and authorities on top of the [shared review workflow](../../../review/workflow.md), while the [review protocol](protocol.md) governs the reviewer.

## Decide whether review adds evidence

Follow [shared review workflow: decide whether review adds evidence](../../../review/workflow.md#decide-whether-review-adds-evidence) using [code criteria](../criteria.md). Stage verification into tiered evidence: apply inexpensive static checks ([lint](../lint.md) and [type](../type.md)) and local [test](../tst/README.md) suites before arranging an independent review.

## Prepare the handoff

Follow [shared review workflow: prepare the handoff](../../../review/workflow.md#prepare-the-handoff) using this single-prompt template:

```text
Read `review/protocol.md` and `code/quality/review/protocol.md` and follow them. Do not modify files, do not read active project state (including unstated `.tmp/` provisional artifacts), and do not run `0 proj`. Read the code surfaces below as written against their local governing documentation. Report every problem present that makes the code unclear or incorrect for its intended use. Do not propose any repairs.

Code surfaces to review:
<each file, module, or package path>

Local governing documentation:
<paths to the local documents, specifications, or interface contracts the code must express>

Change ID (optional):
<jj change ID, if the review focuses on a specific change>

Contributor and developer use:
<who the code serves, how it is used, its public contract, invariants, and operational expectations>
```

Name every file, module, or package under review, and name the local governing documentation paths required by [contributing: code and governing documentation](../../../CONTRIBUTING.md#code-and-governing-documentation) rather than substituting chat summaries. Imported files, dependencies, and unnamed local governing documents serve as context for judging conformance and remain out of scope for code findings unless named.

## Evaluate the report

Follow [shared review workflow: evaluate the report](../../../review/workflow.md#evaluate-the-report) using [code criteria](../criteria.md), [contributing: code and governing documentation](../../../CONTRIBUTING.md#code-and-governing-documentation), local contracts, [subtractive design](../../../rm/README.md), and applicable code standards—covering [performance](../../performance/README.md), [style](../../style/README.md), [type](../type.md), [error handling](../err.md), [test](../tst/README.md), and [lint](../lint.md). Record any needed preceding architectural or governing-documentation work through the [project system](../../../proj/README.md) instead of writing speculative implementations.

## Review a repair

Follow [shared review workflow: review a repair](../../../review/workflow.md#review-a-repair) using this continuation prompt when reusing the reviewer subagent:

```text
Re-review the current named code surfaces using `review/protocol.md` and `code/quality/review/protocol.md`. Do not modify files, do not read active project state (including unstated `.tmp/` provisional artifacts), and do not run `0 proj`.

Code surfaces to review:
<the full set of code surfaces from the original handoff>

Updated surfaces:
<the named files, modules, or packages updated by the repair>

Change ID (optional):
<jj change ID>

Read the current code as written. Check the findings from the previous review against the current code and report every problem currently present that makes the code unclear or incorrect. Do not propose any repairs.
```

## Relate to other review processes

Under [shared review workflow: relate to other review processes](../../../review/workflow.md#relate-to-other-review-processes), a passing code review establishes only that the inspected code satisfies code criteria; it establishes nothing about documentation or environmental quality. When a change also introduces or modifies documentation or shapes participant interaction or execution state, arrange [documentation review](../../../doc/quality/review/README.md) or [environment review](../../../env/quality/review/README.md) when inspecting that domain adds material evidence that justifies its cost.
