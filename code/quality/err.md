# Error handling

Within [quality](README.md), error handling governs how code represents, propagates, contains, recovers from, and reports failures during execution. Code is clearly correct only when its failure paths are designed with the same rigour as its success paths, ensuring that the system exhibits well-defined, predictable, and positive behaviour when operations fail.

Error handling must embody and support the aims defined in the [Pentagram manifesto](../../manifesto.md):

- **Ergonomics:** Make failure contracts visible at every signature and call site, and present errors and recovery outcomes clearly so participants can inspect failures and decide without guesswork.
- **Determinism:** Distinguish branching domain data from operational errors and invariant crashes, ensuring that failures never corrupt state or jump through hidden control flow.
- **Efficiency:** Isolate and resolve failures at partition boundaries rather than wrapping execution in defensive try-catch pyramids or propagating low-level errors blindly through unrelated layers.

This document states both Pentagram's target failure architecture and the rules for current repository code. Current Rust and Python implementations apply these contracts through host-language primitives—explicit `Result` returns in Rust, explicit typed return values or typed domain exceptions (such as `ProjectError` and `WatchmanError`) caught and formatted at outer command boundaries in Python, explicit structured context attachment, and thread or process termination for invariant crashes. Language-checked call-site error confrontation, automatic lexical-scope context capture, and task-level supervision boundaries describe target Pentagram language and runtime machinery rather than existing host-language features.

## Data, errors, and crashes

Clear reasoning about failure starts by separating outcomes into three distinct categories—domain data, operational errors, and invariant crashes—building failure into the same working model as normal behaviour ([models: construct a working model](../../doc/meaning/models.md#construct-a-working-model)). Confusing these categories either forces callers to write dead recovery code for bugs or disguises normal branching logic as exceptional failure.

### Domain data

When a caller must inspect an outcome to choose the next conditional control-flow path, that outcome is normal domain data, not an error. Represent expected branching outcomes—such as a missing lookup key, an exhausted iterator, or a validation mismatch that guides interactive branching—explicitly in the return type using [type: sum types](type.md#sum-types), or an optional value only when absence carries a single unmistakable meaning. Avoid unlabelled stock optionals when callers must distinguish multiple reasons for absence or non-primary outcomes (see [type: weak-typing hazards](type.md#weak-typing-hazards)).

Never inspect an error to drive conditional domain control flow. If a caller needs to branch domain logic on why an operation did not produce a primary value, promote that distinction into the function's return data so the compiler enforces exhaustive handling as ordinary logic. Inspecting error values is valid only for three narrow operational purposes: promoting foreign error codes at an external adapter boundary, reading coarse operational metadata (such as retryability or cancellation) to execute a generic boundary recovery policy, and formatting structured diagnostics at an external presentation boundary.

### Errors

An error represents an operational failure where a function cannot complete its contract—such as an unavailable external resource, a rejected input at a boundary, or a cancelled operation—while program invariants and memory safety remain intact. Because state has not been corrupted, the calling program can safely recover and continue reusing existing memory and resources.

Functions that can fail with an operational error must make that possibility explicit in their contract. Silent error drops and untyped or arbitrary nonlocal exception jumps are forbidden. In current Rust code, fallible functions return explicit typed `Result` values so every call site propagates or handles the error directly. In current Python code, fallible functions must use explicit typed return values or typed domain exception hierarchies (such as `ProjectError` and `WatchmanError`) caught and handled at the owning boundary rather than raw framework or stock exceptions. In the target Pentagram language, the compiler enforces declared failure signatures and mandatory call-site confrontation directly. Because callers do not branch domain logic on specific error variants, error values remain lightweight rather than growing into sprawling, nested type hierarchies.

### Crashes

A crash represents a bug or a violated internal invariant—such as a failed precondition, postcondition, or data-structure assertion (see [test techniques: internal invariant assertions](tst/techniques.md#internal-invariant-assertions)). When an internal invariant fails, the program's reasoning foundation is broken: local assumptions no longer hold, state may be corrupted, and no state within the failing unit can be trusted or reused.

Do not route invariant violations through normal error return paths. Instead, terminate the failing isolation unit immediately so corrupted state cannot propagate or persist. In current Rust and Python implementations, an invariant crash terminates the active thread, test, or process immediately with diagnostic context; in the target Pentagram runtime, a crash tears down the enclosing task or isolated memory arena so a supervision boundary can restart from a known-good state while capturing diagnostic context for telemetry. Conversely, library and production code must never crash on untrusted external inputs or expected operational failures; those must be handled as domain data or declared errors.

## Partitioning and recovery

Containing errors requires clearly correct, well-partitioned code (see [partitioning](../style/part.md)). Just as recursive partition layers encapsulate lower-level effects and mutable state behind simpler computation-based APIs ([partitioning: principles](../style/part.md#principles)), each partition boundary contains failures at the scale where local context and authority exist to resolve them. When partition boundaries and invariants are unclear, contributors cannot determine locally how to resolve a failure and instead let every low-level error propagate across every layer of the stack.

Effective error isolation requires intentional design on both sides of a partition boundary:

- **The inner partition:** A partition must own and recover from every failure that it has the local context and authority to resolve. If an internal step fails in a way that the partition can retry, fall back from, or prevent through earlier input validation, the partition resolves that failure internally. It declares in its public API only the errors that genuinely cannot be resolved within its own boundary.

- **The outer partition:** When calling a fallible API, the outer partition intentionally decides whether and how to recover from the declared error. Because errors never drive domain-specific branching, recovery at a partition boundary stays generic: the outer partition may abort a bounded unit of work, roll back transient state, retry a transient failure under a bounded policy (consulting only coarse operational metadata such as retryability or cancellation), substitute a safe fallback, or propagate the error upward as part of its own declared contract.

When both the inner and outer sides of every boundary act intentionally, stacking partitions recursively across the program produces a system with predictable, positive failure behaviour. Low-level implementation failures never leak outward, and each boundary absorbs the failures appropriate to its scale.

## Context, telemetry, and presentation

Because error values do not drive domain control flow, diagnostic richness belongs in structured execution context rather than in sprawling error-variant hierarchies. In the target Pentagram runtime, code attaches structured, typed context—such as scoped marks, operation parameters, and trace spans—to the active lexical scope so the runtime captures that context automatically along any failure path. In current Rust and Python code, contributors attach structured context explicitly when wrapping, surfacing, or reporting an error at meaningful boundaries rather than emitting scattershot defensive logs at every intermediate propagation step.

When an outer partition captures an error (or when a supervision or process boundary handles a crash) to perform generic recovery, it pairs that recovery with detailed telemetry drawn from the captured context. Structured failure context gives contributors and operators exact visibility into where and why a failure occurred without turning intermediate propagation into logging noise.

When an error or recovery action crosses an external boundary to a human or agent (see [environment standards](../../env/README.md)), its presentation must be truthful, transparent, and grounded in accurate problem description:

- **State the problem in domain terms:** Read the declared error and its captured diagnostic context at the external boundary to translate internal failure mechanics into the vocabulary of the boundary's contract ([terminology: map names across surfaces](../../doc/style/terminology.md#map-names-across-surfaces)), stating what failed, which invariant broke, and what state resulted while preserving detailed internal context in telemetry or diagnostic views. Prefer diagnostic guidance over fix guidance when any further guidance is warranted (see [description and guidance: describe problems before offering diagnostic guidance](../../doc/meaning/guidance.md#describe-problems-before-offering-diagnostic-guidance) and [shared design: deliver truthful and deterministic feedback](../../env/design/shared.md#deliver-truthful-and-deterministic-feedback)).

- **Report state and recovery truthfully:** Never leave a participant guessing what changed before the failure occurred. Make recovery atomic where practical, and state plainly whether changes were rolled back cleanly, partially applied, or retried.

- **Fail closed and avoid silent degradation:** Do not hide operational errors behind silent fallbacks that alter semantics or behind unbounded retry loops that appear as stalls; enforce explicit retry and work bounds under [performance: bound work (quantity)](../performance/README.md#bound-work-quantity). Likewise, boundary checks must fail closed: when a required precondition, root path, or verification input is missing or cannot be evaluated, never fabricate an affirmative default result (such as reporting "ok" or "valid"); require the input statically, return an explicit unchecked state, or surface a declared operational error ([type: parsing raw data at boundaries](type.md#parsing-raw-data-at-boundaries)). When a partition recovers by degrading capability or retrying across a noticeable delay, surface that recovery behaviour explicitly.

## Adapting external code

Operating-system interfaces, third-party libraries, and external runtimes rarely separate domain data, operational errors, and invariant crashes. External code frequently overloads error returns or unchecked exceptions to signal routine branching conditions (such as end-of-stream or a missing entry), embeds diagnostics inside external error payloads, or returns error codes when caller preconditions were violated.

Never allow external error types, unchecked exceptions, or external error conventions to leak across internal partitions. Isolate external dependencies behind a thin adapter boundary that immediately transforms their outcomes to match this error model:

- **Promote branching conditions to domain data:** Inspect the external error or status code once inside the adapter to separate expected branching cases from genuine failures, returning those cases as [type: sum types](type.md#sum-types) (or an optional value when absence has one unambiguous meaning). This adapter boundary is the only place where inspecting an error value to drive domain branching is valid, because it repairs an external interface that encoded normal data as an error.

- **Convert operational failures and extract context:** Capture external error payloads or exceptions at the adapter boundary, attach their relevant diagnostic details as structured failure context (explicitly in current host languages, or to the active lexical scope in Pentagram), and either recover locally or surface a clean declared error.

- **Crash on violated invariants:** When an external interface returns an error code that indicates corrupted internal or external state, terminate the failing isolation unit immediately at the boundary rather than propagating the bug as a recoverable error.
