# Review protocol

Within [review](README.md), documentation review gives a named set of documents a fresh reading under the [shared review protocol](../../../review/protocol.md). The reviewer inspects those documents as written against documentation standards and the handoff's stated reader and use, reporting every supported problem present that makes them unclear or incorrect.

## Read the handoff and documentation

Follow [shared review protocol: read the handoff and subject](../../../review/protocol.md#read-the-handoff-and-subject). Read every named document as written, following links when needed to understand purpose, reading path, claims, instructions, and boundaries; linked documents remain context only unless named. Let the words establish what the documentation says without filling gaps from private assumptions, and use `Reader and use` without letting it replace the complete quality judgement.

## Judge documentation

Follow [shared review protocol: judge clearly correct](../../../review/protocol.md#judge-clearly-correct) using [documentation criteria](../criteria.md) and its delegation to [meaning](../../meaning/README.md), [structure](../../structure/README.md), [style](../../style/README.md), [subtractive design](../../../rm/README.md), and local documentation. Correct meaning cannot rescue a path readers cannot follow, and fluent prose cannot make a false claim correct.

Inspect the reading path ([topology: exercise the reading path](../../structure/topology.md#exercise-the-reading-path)), how each paragraph carries its thought ([house style: follow the thought](../../style/house.md#follow-the-thought)), and whether tone and confidence fit authority and use ([house style: use the correct voice](../../style/house.md#use-the-correct-voice)) as part of the complete criteria. Report an omission when the stated reader use cannot be understood or carried out without it, or when an applicable standard requires it.

## Report the evidence

Follow [shared review protocol: report the evidence](../../../review/protocol.md#report-the-evidence) and [shared review protocol: review again](../../../review/protocol.md#review-again), using this documentation form:

```md
# Documentation review report

Documents: <the named documents>

Reader and use: <who the documentation serves and what they need to understand or do>

Change ID (if supplied): <jj change ID>

Reviewer: <identity, harness, and material limitations>

## Coverage

<documents, standards, sources, checks, and uncertainty actually examined>

## Findings

### F1: <concise problem name>

Location:

Literal text:

Problem:

Standard and evidence:

Reader consequence and uncertainty:

## Out of scope

<problems noticed outside the named documents and why they are excluded, or `None`>
```
