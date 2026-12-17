# Environment engineering

Environment engineering studies and designs what documentation and code together cause humans and agents to understand, do, and observe. In this directory, an **environment** means the information available to a participant, the actions the system makes available, the results its execution permits or produces, and the feedback and state that follow.

Documentation can describe its subject accurately, and code can satisfy its own contract, while their combination still gives a reader the wrong idea, makes an unsafe action seem normal, or reports an outcome misleadingly. Environment engineering follows those interactions across the smallest boundary that can change the effect being considered. It does not replace the subject's documentation or code contract.

Use this method when the interaction between documentation and code matters. The [quality guide](quality/README.md) judges the combined result; the [documentation standards](../doc/README.md) and [coding standards](../code/README.md) still govern their own surfaces.

The [manifesto's aims](../manifesto.md) guide environment design:

- **Ergonomics:** make understanding and action easier.
- **Determinism:** make the path to a result explicit and predictable.
- **Efficiency:** avoid moving unnecessary work to participants or systems.

## Theory

[Theory](theory.md) defines the environment model, participants, encounters, effects, execution, and causal boundaries used by the other documents.

## Intent

[Intent](intent.md) explains how an author specifies the effects an environment should produce, preserve, or avoid. It also defines how to bound the affected environment and encounter conditions before design or quality evaluation.

## Design

[Design](design/README.md) turns intent into changes to documentation, code, or both and states why those changes should work.

## Quality

The [quality guide](quality/README.md) judges whether the complete environment is clearly correct for its intended use, against its intent and with evidence proportionate to risk and causal reach.
