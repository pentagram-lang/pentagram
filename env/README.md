# Environment standards

The environment standards govern how documentation and code work together to leverage human and agent capabilities. Here, an **environment** is everything a subject puts in front of its participants: documentation and interfaces alongside the constraints, feedback, and persistent state that execution produces.

Accurate documentation and working code can still fight the humans and agents using them. For example, a command whose defaults conflict with its documentation, an error message that prescribes a wrong fix, or an entry document overloaded with competing rules wastes attention and undermines reasoning even when each piece looks reasonable alone. Conversely, clear local context, well-shaped interfaces, and honest feedback reinforce one another so humans and agents can apply their full judgement on one shared surface.

Humans and agents reason best when an environment gives them truthful descriptions instead of excessive prescriptive guidance ([description and guidance](../doc/meaning/guidance.md)), keeps **required reading** (for example, entry surfaces, curated task context, and runtime tool output) intentional and lean, and lets them explore deeper documentation on demand ([documentation standards](../doc/README.md)). Environment standards trace those interactions across the smallest boundary that can change the result without replacing the local authority of documentation or [coding standards](../code/README.md).

Every environment must be clearly correct for its intended use in service of the [manifesto's aims](../manifesto.md) of ergonomics, determinism, and efficiency.

## Theory

[Theory](theory.md) explains how documentation, code, and execution feedback interact with human and agent reasoning across required and exploratory channels.

## Intent

[Intent](intent.md) explains how an author specifies the effects an environment should produce, preserve, or avoid and bounds the affected surfaces before design or evaluation.

## Design

[Design](design/README.md) turns intent into changes to documentation, code, or both—starting from shared human-and-agent capability before handling genuine divergences.

## Quality

The [quality guide](quality/README.md) judges whether the complete environment works clearly and correctly for its intended use, with evidence proportionate to risk and causal reach.
