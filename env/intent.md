# Intent

Within [environment standards](README.md), **intent** is the author's statement of how an environment should support its participants for a given subject. Within the governing authority for the work, the author identifies that intent without overriding operator instructions, project decisions, or the subject's existing contract.

[Theory: environment and behaviour](theory.md#environment-and-behaviour) explains how documentation and code produce or preserve environmental effects. Intent names which effects to support and which important failures to prevent before design or evaluation begins.

## Identify the intended effects

State the desirable environmental effects to produce or preserve and the important undesirable environmental effects to avoid. Express each effect as a concrete outcome, invariant, or transition; for system effects, distinguish what execution may permit from what it must produce. Because [shared design](design/shared.md) builds one environment that leverages human and agent capabilities together, a single effect often serves both classes when its conditions apply to both. Every intent must still include at least one desirable effect for humans and one for agents under [shared design: benefit both participant classes](design/shared.md#benefit-both-participant-classes), separating them only where mechanisms or encounter conditions genuinely diverge.

Bound the subject by causal reach as defined in [theory: environmental encounter](theory.md#environmental-encounter), naming the affected total environment (including relevant state and cross-boundary dependencies) alongside the external conditions under which the environment must hold: the applicable participants, their situations (including which surfaces reach them as required reading versus exploratory reading), and any material encounter noise. Refine the boundary whenever tracing an effect reveals another material cause.

Keep everything created or preserved by documentation and code inside the total environment rather than duplicating it as an external situation input. When an effect depends on correcting a material frame distortion, identify the distortion, how it enters the observed environment, and the adequate frame or protected result the environment must restore.

## Give design a target

State the intended effects rather than prescribing a mechanism. For example, "an unsafe change does not reach publication" states an intent; "add a pre-push check" chooses a design.

Design combines those effects and encounter conditions with theory to form a causal hypothesis—how changing specific environmental causes should achieve the desirable effects and avoid the undesirable ones—and selects the smallest set of documentation and code changes to realize it.

## Give quality a basis

[Quality](quality/README.md) evaluates the implemented environment across those effects and conditions, choosing evidence proportionate to each effect's risk and each surface's leverage; intent does not prescribe a specific test or metric. When evidence shows that the intent is incomplete, conflicting, or no longer fits the governing contract, reconcile the intent before continuing design or evaluation.

## Record intent when needed

Intent need not become repository text. Record it with the subject only when another reader, system, or future decision must rely on it.
