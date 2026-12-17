# Criteria

Within [quality](README.md), environment quality is one judgement over the affected `total-environment`. A clearly correct environment does what its intent and applicable requirements require. Participants in scope must be able to understand what the environment means and use it as intended under the named conditions. The environment must not require them to supply unstated meaning, reconcile contradictions, or perform avoidable work that it could perform itself. The author's [identified intent](../intent.md) supplies the effects and encounter conditions. [Design](../design/README.md) supplies the intervention and causal hypothesis. Documentation, code, and local subject standards supply their own requirements. Evidence determines whether the complete result meets them.

## Use the governing inputs

Use intent for the desirable environmental effects and important undesirable environmental effects and their applicable `participant`, `situation`, and `encounter-noise` conditions. Use the [theory: environmental encounter model](../theory.md#environmental-encounter) to identify the affected `total-environment`. Use the design hypothesis for the environmental causes and predicted path to each effect.

Apply the requirements owned by the affected documentation, code, interfaces, and systems, together with [subtractive design](../../rm/README.md) so the environment stays limited to what its intended effects require rather than retaining unnecessary complexity, indirection, or duplication. Environment quality judges their combined effects; it does not replace their local authority.

## Require the whole environment

The complete environment must produce or preserve every desirable environmental effect and avoid every important undesirable environmental effect across the applicable encounter conditions. The design hypothesis identifies a causal path to examine; it is not an additional outcome that the environment must realize. Conceptual and actual execution must agree where their relationship affects the result.

Human and agent paths may differ, provided they preserve the same governing meaning and remain compatible as required by [shared design: keep participant paths compatible](../design/shared.md#keep-participant-paths-compatible). The complete environment must produce or preserve at least one desirable environmental effect for each participant class ([shared design: benefit both participant classes](../design/shared.md#benefit-both-participant-classes)) and correct every material frame distortion identified by intent and design.

Every applicable effect and requirement must be satisfied. A clear explanation cannot compensate for an unsafe action surface, and under [shared design: prevent cross-participant compensation](../design/shared.md#prevent-cross-participant-compensation), a benefit for one participant class cannot compensate for an important undesirable environmental effect on the other.

## Require adequate evidence

Evidence adequacy is proportional to the risk of each effect in scope and the leverage of affected environmental surfaces across all effects. Identify the credible material ways each scoped effect can diverge from intent and how seriously those divergences matter; more credible or more serious failure modes require stronger evidence for that effect. Positive evidence does not itself assess risk: state the material divergence and seriousness even when existing evidence later makes the effect well supported. Group effects only when the same divergence, seriousness, and evidentiary strength apply. Follow each affected surface through every plausible causal path by which it can materially change another effect; broader causal reach requires broader evidence. Stop expanding the boundary when no further material effect can change through such a path.

Formal environment testing and review are not default evidence. Include one only when the material evidence it can add, relative to the evidence already available, justifies its authoring, maintenance, context, compute, and system cost. Choose the smallest set that can make the complete evidence adequate, and stop when further work cannot materially change the judgement.

Evidence must address the effect or requirement and the conditions it judges. A check, environment test, existing record of human use, or review supports only the properties, conditions, and coverage it observes.

The environment passes when adequate evidence establishes every applicable effect and requirement. It fails when evidence establishes that any is violated. The result is inconclusive when material evidence is missing, contradictory, or too weak to decide.
