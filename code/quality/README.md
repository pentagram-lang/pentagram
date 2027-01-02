# Quality

Within [coding standards](../README.md), code quality is a judgement about a complete system surface, not about isolated subroutines. Under [contributing: code and governing documentation](../../CONTRIBUTING.md#code-and-governing-documentation), accepted code must faithfully execute its documented behaviour across valid and invalid conditions while remaining clear enough for contributors and developers to build verifiable understanding ([meaning theory](../../doc/meaning/theory.md)), verify conformance, and safely change it.

Quality works alongside the other code pillars. [Performance](../performance/README.md) establishes extreme speed, work discipline, and mechanical sympathy with hardware. [Style](../style/README.md) governs low-level expression, functional data and effect design, privacy boundaries, and partition layout across modules and packages. Quality connects compile-time meaning guarantees—strong typing and explicit failure contracts—with verification across the complete execution surface, confirming that speed does not sacrifice intelligibility and that clean structure does not hide computational waste or broken contracts.

Quality is the mechanism that demonstrates clear correctness. Neither fast execution nor clean presentation alone establishes correctness; a fast routine can return wrong results, and a tidy module can conceal unhandled failures or scaling cliffs. [Criteria](criteria.md) judges code across its complete execution surface, combining compile-time design guarantees with tiered evidence to show with high certainty that code meets its governing contracts.

Quality serves the [manifesto's aims](../../manifesto.md) of ergonomics, determinism, and efficiency by staging verification from inexpensive static checks—`0 check type` across first-party Python (`zero/` and `proj/`), compiler type checking in Rust (`rustc` and `clippy-driver` via Buck2), and mechanical lint—before committing time and compute to test suites, performance measurement, or independent review.

## Criteria

[Criteria](criteria.md) defines what to judge across correctness, clarity, and the complete execution surface, and how to make pass, fail, or inconclusive quality judgements from bounded evidence.

## Type

[Type](type.md) establishes strong typing standards across functions, partitions, and boundaries for compile-time confidence, bounded local reasoning, and unrepresentable invalid states.

## Error handling

[Error handling](err.md) governs failure architecture across execution boundaries, distinguishing branching domain data, declared operational errors, and immediate invariant crashes alongside containment, telemetry, and external-adapter boundaries.

## Lint

[Lint](lint.md) defines mechanical checks for formatting, static compiler and linter rules, first-party Python static type checking (`0 check type` across `zero/` and `proj/`), documentation lint (`0 check doc`), and automated repository policies.

## Test

[Test](tst/README.md) specifies how to design, stage, run, and maintain automated and manual tests, combining overlapping verification techniques across lifecycle stages for high confidence in correctness.

## Review

[Review](review/README.md) defines independent inspection, findings, evaluation, repair, and re-review for code.
