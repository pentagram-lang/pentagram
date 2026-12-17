# Style

Within [coding standards](../README.md), style establishes structural and textual patterns that keep code legible, predictable, and safe to change. Style is not decoration applied after the design. It is the design's visible movement.

Code style governs low-level expression, functional data and effect design, privacy boundaries, and partition layout across modules and packages. The [documentation standards](../../doc/README.md) govern the meaning, structure, style, and quality of documentation written in or alongside code.

[Performance](../performance/README.md) and [quality](../quality/README.md) define their own standards; clean style cannot rescue incorrect computation or substantiate a performance claim.

## Expression style

[Expression style](expr.md) governs code at its smallest useful scale, keeping local names, control flow, ordering, and inline comments direct and workable.

## Functional programming

[Functional programming](fn.md) shapes code as explicit data transformations with contained effects and exclusive mutation so computations compose cleanly and change with high confidence.

## Partitioning

[Partitioning](part.md) organizes modules and packages around local ownership of data, invariants, and effects behind narrow APIs so code scales in both capability and safety.
