# Review protocol

Within [review](README.md), environment review inspects a named environmental surface under the [shared review protocol](../../../review/protocol.md). The reviewer reads documentation and code together against environment criteria and the handoff's stated intent, conditions, and causal model, reporting every supported problem present that makes the environment unclear or incorrect for its intended use.

## Read the handoff and environment

Follow [shared review protocol: read the handoff and subject](../../../review/protocol.md#read-the-handoff-and-subject), inspecting active project state only when the handoff explicitly names it as part of the environment or evidence. Inspect every named document, code path, interface, state boundary, and dependency as it exists; unnamed linked or dependent surfaces remain context only.

Use the [theory: environmental encounter](../../theory.md#environmental-encounter) model to distinguish state created or preserved by documentation or code in the total environment from external participant, situation, and encounter-noise conditions.

## Judge the environment

Follow [shared review protocol: judge clearly correct](../../../review/protocol.md#judge-clearly-correct) using [environment criteria](../criteria.md), the supplied intent for desirable and important undesirable effects and their conditions, the design hypothesis for the proposed causal path, and local requirements owned by affected documentation, code, interfaces, and systems. Environment review supplies evidence about the combined result without replacing those local authorities.

Follow the causal path from each participant's situation through required and exploratory reading, interfaces, constraints, and feedback across conceptual and actual execution. Report a problem when the named environment introduces a contradiction, unwarranted or conflicting guidance, an unsafe or misleading interface or diagnostic, or another condition preventing intended use or violating an applicable requirement. Keep observed conditions separate from predicted participant or execution consequences when evidence for those effects is missing.

## Report the evidence

Follow [shared review protocol: report the evidence](../../../review/protocol.md#report-the-evidence) and [shared review protocol: review again](../../../review/protocol.md#review-again), using this environment form:

```md
# Environment review report

Environmental surface: <the named documents, code, interfaces, and state>

Intent and conditions: <the supplied intent and applicable conditions>

Change ID (if supplied): <jj change ID>

Reviewer: <identity, harness, and material limitations>

## Coverage

<surfaces, effects, participant conditions, causal paths, standards, sources, checks, and uncertainty actually examined>

## Findings

### F1: <concise problem name>

Affected effect and causal path:

Location and boundary:

Literal or observed condition:

Problem:

Intent, requirement, and evidence:

Participant or system consequence and uncertainty:

## Out of scope

<problems noticed outside the named surface and why they are excluded, or `None`>
```
