# Review workflow

Within [review](README.md), the author asks an independent reviewer to read a named set of documents as written and report every supported problem present that makes them unclear or incorrect. This workflow specifies the documentation-specific inputs and authorities on top of the [shared review workflow](../../../review/workflow.md), while the [review protocol](protocol.md) governs the reviewer.

## Decide whether review adds evidence

Follow [shared review workflow: decide whether review adds evidence](../../../review/workflow.md#decide-whether-review-adds-evidence), using [documentation criteria: weigh adequate evidence](../criteria.md#weigh-adequate-evidence) to judge whether documentation review adds material evidence beyond cheaper mechanical lint and direct inspection.

## Prepare the handoff

Follow [shared review workflow: prepare the handoff](../../../review/workflow.md#prepare-the-handoff) using this single-prompt template:

```text
Read `review/protocol.md` and `doc/quality/review/protocol.md` and follow them. Do not modify files, do not read active project state (including unstated `.tmp/` provisional artifacts), and do not run `0 proj`. Read the documents below as written. Report every problem present in those documents that makes them unclear or incorrect. Do not propose any repairs.

Documents to review:
<each document path>

Change ID (optional):
<jj change ID>

Reader and use:
<who the documentation serves and what they need to understand or do>
```

Name every document under review by path; linked documents serve as context only and remain out of scope unless named. State who the documentation serves, what those readers need to understand or do, and any accessible context needed to judge that use.

## Evaluate the report

Follow [shared review workflow: evaluate the report](../../../review/workflow.md#evaluate-the-report) using [documentation criteria](../criteria.md), the surface's local documentation contracts, and [subtractive design](../../../rm/README.md). Record any needed preceding project work through the [project workflow](../../../proj/README.md) instead of writing speculative documentation.

## Review a repair

Follow [shared review workflow: review a repair](../../../review/workflow.md#review-a-repair) using this continuation prompt when reusing the reviewer subagent:

```text
Re-review the current named documents using `review/protocol.md` and `doc/quality/review/protocol.md`. Do not modify files, do not read active project state (including unstated `.tmp/` provisional artifacts), and do not run `0 proj`.

Documents to review:
<the full set of documents from the original handoff>

Updated documents:
<the named documents updated by the repair>

Change ID (optional):
<jj change ID>

Read the current documents as written. Check the findings from the previous review against the current text and report every problem currently present that makes the documents unclear or incorrect. Do not propose any repairs.
```

## Relate to other review processes

Under [shared review workflow: relate to other review processes](../../../review/workflow.md#relate-to-other-review-processes), a passing documentation review establishes only that the inspected text satisfies documentation criteria; it establishes nothing about code execution or environmental effects. When a change also introduces or modifies code or shapes participant interaction and system state, arrange [code review](../../../code/quality/review/README.md) or [environment review](../../../env/quality/review/README.md) when inspecting that domain adds material evidence that justifies its cost.
