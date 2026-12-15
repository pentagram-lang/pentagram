# Review workflow

Within [review](README.md), the author asks an independent reviewer to inspect a named environmental surface and report every supported problem present that makes the environment unclear or incorrect for its intended use. This workflow specifies the environment-specific inputs and authorities on top of the [shared review workflow](../../../review/workflow.md), while the [review protocol](protocol.md) governs the reviewer.

## Decide whether review adds evidence

Follow [shared review workflow: decide whether review adds evidence](../../../review/workflow.md#decide-whether-review-adds-evidence) using [environment criteria](../criteria.md). Use each effect's credible divergence and seriousness to choose evidentiary strength, and each affected surface's causal reach to choose breadth, after weighing cheaper documentation checks, code checks, and [environment tests](../tst.md).

## Prepare the handoff

Follow [shared review workflow: prepare the handoff](../../../review/workflow.md#prepare-the-handoff) using this single-prompt template:

```text
Read `review/protocol.md` and `env/quality/review/protocol.md` and follow them. Do not modify files, do not read active project state (including unstated `.tmp/` provisional artifacts), and do not run `0 proj` unless the handoff explicitly names active project state as part of the environment or evidence. Inspect the environmental surface below as it currently exists. Report every problem present that makes the environment unclear or incorrect for its intended use. Do not propose any repairs.

Environmental surface:
<the complete `total-environment`, with each document, code path, interface, state boundary, and dependency in scope>

Change ID (optional):
<jj change ID, if the review focuses on a specific change>

Intent and conditions:
<desirable and important undesirable effects, participants, situations, participant use, permitted/produced/prevented results, and encounter noise in scope>

Causal model and sources:
<design hypothesis, any material frame distortions it must correct, and accessible design or evidence sources>
```

Name the complete `total-environment` following causal reach rather than only edited files, keeping all in-scope dependencies in `Environmental surface`; unnamed linked or dependent surfaces remain context only and out of scope. State intent, conditions, participant use, and accessible design or evidence sources without steering the reviewer towards suspected divergences or preferred conclusions.

Keep versions, configuration, and persistent facts created or preserved by documentation or code in the `total-environment`. Use `participant`, `situation`, and `encounter-noise` for external encounter conditions; a situation may select or refer to environment state without duplicating it.

## Evaluate the report

Follow [shared review workflow: evaluate the report](../../../review/workflow.md#evaluate-the-report) using [environment criteria](../criteria.md), the governing intent and design, local requirements of affected documentation, code, and systems, and [subtractive design](../../../rm/README.md). Record any needed preceding project work through the [project workflow](../../../proj/README.md) instead of writing speculative environmental claims.

## Review a repair

Follow [shared review workflow: review a repair](../../../review/workflow.md#review-a-repair) using this continuation prompt when reusing the reviewer subagent:

```text
Re-review the current named environmental surface using `review/protocol.md` and `env/quality/review/protocol.md`. Do not modify files, do not read active project state (including unstated `.tmp/` provisional artifacts), and do not run `0 proj` unless the handoff explicitly names active project state as part of the environment or evidence.

Environmental surface:
<the full set of surfaces from the original handoff>

Updated surfaces:
<the named documents, code paths, interfaces, or state boundaries updated by the repair>

Change ID (optional):
<jj change ID>

Read the current environmental surface as it exists. Check the findings from the previous review against the current surface and report every problem currently present that makes the environment unclear or incorrect. Do not propose any repairs.
```

## Relate to other review processes

Under [shared review workflow: relate to other review processes](../../../review/workflow.md#relate-to-other-review-processes), environment review evaluates what documentation and code together cause participants to understand, do, and observe across conceptual and actual execution, and does not replace local documentation criteria or local code criteria. When inspecting local text as written or machine execution adds material evidence that justifies its cost, arrange [documentation review](../../../doc/quality/review/README.md) or [code review](../../../code/quality/review/README.md).
