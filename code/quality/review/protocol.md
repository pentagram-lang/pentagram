# Review protocol

Within [review](README.md), code review inspects a named set of code surfaces under the [shared review protocol](../../../review/protocol.md). The reviewer inspects those surfaces as written against their local governing documentation, code standards, and stated contributor and developer use, reporting every supported problem present that makes the code unclear or incorrect.

## Read the handoff and code

Follow [shared review protocol: read the handoff and subject](../../../review/protocol.md#read-the-handoff-and-subject). Inspect every named file, module, or package alongside the handoff's `Local governing documentation`. Follow imports and dependencies when needed to understand contracts, types, and boundaries; unnamed imported files, dependencies, and unnamed governing documents are context only, not part of the review's findings.

Do not fill gaps in code or missing governing documentation from private assumptions. Use `Contributor and developer use` to understand expectations without letting it replace the complete quality judgement.

## Judge code

Follow [shared review protocol: judge clearly correct](../../../review/protocol.md#judge-clearly-correct) using [code criteria](../criteria.md), [contributing: code and governing documentation](../../../CONTRIBUTING.md#code-and-governing-documentation), local contracts, [subtractive design](../../../rm/README.md), and applicable code standards—covering [performance](../../performance/README.md), [style](../../style/README.md), [type](../type.md), [error handling](../err.md), [test](../tst/README.md), and [lint](../lint.md). Judge correctness and clarity together across the complete execution surface, tracing execution paths from inputs and invariants through state transitions, resource lifecycles, and side effects.

Check mechanical sympathy and work management against the workload and scale regimes (`n`) the code encounters, keeping worst-case execution and resource consumption bounded and verifying contiguous memory layouts where the workload and scale regime warrant them. Check type safety, data representation, and modular boundaries: verify that strong types exclude invalid states where practical, invariants stay sealed behind [type: opaque types](../type.md#opaque-types) or invariant-preserving data-API methods where needed, and [partitioning](../../style/part.md) isolates ownership. Check failure paths against [error handling](../err.md): verify explicit separation of branching domain data, declared operational errors, and immediate crashes on violated internal invariants, with no silent error drops, crashes on untrusted external input, or resource leaks.

Report an omission when an invariant goes unenforced, an error path or failure mode remains unhandled, local governing documentation is missing or violated, the stated contributor or developer use cannot be carried out safely, or an applicable standard requires it.

## Report the evidence

Follow [shared review protocol: report the evidence](../../../review/protocol.md#report-the-evidence) and [shared review protocol: review again](../../../review/protocol.md#review-again), using this code form:

```md
# Code review report

Code surfaces: <the named files, modules, or packages>

Local governing documentation: <paths to the local governing documents examined>

Contributor and developer use: <how the code is used, its public contract, invariants, and operational expectations>

Change ID (if supplied): <jj change ID>

Reviewer: <identity, harness, and material limitations>

## Coverage

<code surfaces, local governing documentation, execution paths, standards, invariants, tests, and uncertainty actually examined>

## Findings

### F1: <concise problem name>

Location:

Literal code:

Problem:

Standard and evidence:

Execution or maintenance consequence and uncertainty:

## Out of scope

<problems noticed outside the named code surfaces and why they are excluded, or `None`>
```
