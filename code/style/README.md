# Style

Within [coding standards](../README.md), style governs how written code encodes meaning directly in its text and structure so readers build verifiable understanding ([meaning theory](../../doc/meaning/theory.md)). Style is not decoration applied after the design. It is the design's visible movement.

Across local expression, functional dataflow, and partition layout, code style realizes the same conceptual spine that governing documentation establishes ([models](../../doc/meaning/models.md)). Prose written in or alongside code remains governed by the [documentation standards](../../doc/README.md).

[Performance](../performance/README.md) and [quality](../quality/README.md) define their own standards; clean style cannot rescue incorrect computation or substantiate a performance claim.

## Expression style

[Expression style](expr.md) governs code at its smallest useful scale, keeping local names, control flow, ordering, and inline comments direct and workable.

## Functional programming

[Functional programming](fn.md) shapes code as explicit data transformations with contained effects and exclusive mutation so computations compose cleanly and change with high confidence.

## Partitioning

[Partitioning](part.md) organizes modules and packages around local ownership of data, invariants, and effects behind narrow APIs so code scales in both capability and safety.
