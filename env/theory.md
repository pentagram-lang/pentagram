# Theory

Within [environment standards](README.md), theory explains how documentation, code, and execution feedback interact with human and agent reasoning. Documentation [meaning theory](../doc/meaning/theory.md) explains how written text builds verifiable understanding; environment theory explains how that text interacts with code, interfaces, channels, and execution feedback in live encounters. Understanding that combined system lets contributors design environments that leverage human and agent capabilities rather than fighting them.

Documentation and code express systems as text. Participants reason through those systems conceptually and carry them into effect through actual execution, whose results feed back into later reasoning. Because those loops interact, the combined environment can amplify capability or create failure modes that inspecting documentation or code alone misses.

This document supplies a practical working model rather than universal empirical laws. Its mechanisms support causal hypotheses; whether a specific environment achieves an intended effect remains an evidence question under the relevant conditions.

> **Conceptual and actual execution**
>
> Execution belongs to a system as a whole, not only to standalone programs. For example, a linter applies a lint rule, a type checker enforces a type declaration, and a CLI or API realizes its contract.
>
> **Conceptual execution** happens when a human or agent reasons through a system—for example, following its relationships, anticipating constraints, or predicting an outcome. It shapes decisions before anything runs.
>
> **Actual execution** happens when a human, agent, or machine carries the system into effect. Its results—for example, tool output, diagnostics, prevented actions, or changed state—become new information that confirms or corrects understanding.
>
> Participant actions and system results remain distinct even when one trace shows both: invoking a tool is an action, while what the tool permits, rejects, or changes is a system result.

## Environment and behaviour

An environment does not dictate behaviour mechanically; it shapes what participants can see, reason through, and act on with their own capability. Prior human experience, model parameters, and external context still matter.

In this model, a **participant** is an applicable human or agent, a **behaviour** is an action or output produced by a participant, and an **environmental effect** is a consequential condition or change that the environment produces or preserves in participant understanding, behaviour, or actual system results. An effect can take the form of an outcome, an invariant under named conditions, or a transition from a starting state. For system effects, distinguish what execution permits from what it actually produces.

Both execution modes work together to support reasoning. Accurate documentation and clear interfaces supply the model and affordances for conceptual execution; actual execution enforces invariants and returns honest observations that keep conception anchored to reality.

## Environmental encounter

The **total environment** is everything documentation and code put in place for one subject in one state: its readable text and interfaces together with the constraints, responses, and persistent state that execution produces. Its boundary follows causal reach rather than edited files—a dependency owned by another subject still enters the total environment when its effects cross the boundary, while its meaning stays with its local owner.

In any given encounter, a participant works from an **observed environment**: the slice of the total environment that actually reaches them. That slice is shaped by who the participant is (prior human knowledge or model tendencies), their **situation** (the task, location, and access conditions that govern what they encounter), any **encounter noise** (omission, substitution, or distortion before information reaches them), and the **channels** that select, order, or transform what appears.

Keep state created or preserved by documentation or code (such as configuration, versions, or persistent system state) inside the total environment, even when it is wrong or misleading. External factors enter through the participant, situation, or encounter noise. A situation or handoff can refer to environment state without duplicating it or changing what belongs to the total environment.

Channels reach participants in two fundamentally different ways:

- **Required reading** enters attention directly without the participant hunting for it—for example, always-loaded entry surfaces, curated task reading, and **runtime tool output** (such as help text, check output, and error messages). Because required reading consumes attention and context broadly, including during unrelated steps, every extra rule, noisy echo, or speculative fix carries high leverage and high cost.
- **Exploratory reading** is reached on demand as a participant follows the living map, inspects a reference, or reads code ([documentation topology](../doc/structure/topo.md)). When exploratory paths are clear and trustworthy, required reading can stay small, intentional, and focused on what truly belongs up front.

## LLM probability conditioning

For an autoregressive LLM, everything serialized into active context directly conditions the next token it generates, and each generated token conditions the rest of the response. Contextual influence therefore compounds across a response: compatible cues do not need to script a complex answer verbatim—they steer successive choices towards accurate concepts, boundaries, and actions.

That same mechanism explains why **description** and **guidance** behave differently in context ([description and guidance](../doc/meaning/guidance.md)). Accurate descriptions of how a system works and what state holds feed reasoning across unfamiliar situations. Deliberate, well-scoped guidance—such as a style guide or workflow opened for the task at hand—powerfully steers generation towards proven patterns, whereas excessive, unfocused, or conflicting guidance spikes brittle behaviour across edge cases, consumes finite context on unrelated steps, and degrades output sharply when rules pull in opposite directions.

## Human schema activation

Humans reason by activating learned **schemas**—mental structures that organize concepts, expectations, and action patterns—within bounded active working memory. Environmental cues activate relevant schemas: for example, examples establish prototypes, consistent terminology clarifies causal roles, and defaults signal the normal path while feedback frames outcomes as success, refusal, or failure.

Clear descriptions build durable mental models that transfer to new situations, and well-grounded guides reinforce shared craft and workflows. Excessive or conflicting guidance, however, creates rule fatigue, crowds working memory, and leads humans either to follow brittle scripts blindly or to ignore warnings altogether.

## Durable frame reconstruction

Across both human and agent mechanisms, each participant works from a temporary **frame**: a situation-relevant working configuration of concepts, expectations, and available actions. An adequate frame brings [meaning theory: verifiable and apparent understanding](../doc/meaning/theory.md#verifiable-and-apparent-understanding) into live action—preserving the concepts and boundaries that can change intended effects while letting irrelevant details vary.

No single prompt or introductory document can hold every frame a complex codebase needs. Instead, durable local documentation, code, and interfaces preserve the material from which participants reconstruct an adequate frame on demand—and rebuild it cleanly after an interruption or agent context compaction. Compatible cues across text, interfaces, and execution strengthen that reconstruction without duplicating authority.

## Frame distortion correction

A **frame distortion** is a defect in a participant's working frame—for example, an omitted boundary, a misleading default, or a competing assumption—that turns verifiable understanding into apparent understanding and steers conceptual execution off course. Keep participant mistakes, system failures, and frame distortions distinct when diagnosing a problem: either of the first two can cause or result from a distortion.

Small distortions rarely stay local. A single ambiguous flag or conflicting piece of guidance can activate the wrong prior and reinterpret surrounding cues, even when individual documents are factually true and code meets its local contract. Conflicting guidance is especially hazardous because unlike contradictory descriptions—which expose an inspectable disagreement—competing instructions actively pull behaviour in opposite directions.

A robust environment corrects distortions before they cause harm, grounding recovery in distinct authority and evidence ([meaning theory: grounds of knowledge](../doc/meaning/theory.md#grounds-of-knowledge)). Text, interfaces, and actual execution corroborate one canonical meaning so one surface reveals a misreading of another, while structural safeguards prevent invalid or irreversible actions during execution. When failures or disagreements still arise, truthful diagnostics let the participant recover an accurate frame and explicit conflict-resolution rules settle which meaning governs.

## Intervention theory

An **environmental intervention** is a deliberate change to documentation or code made to strengthen a desirable effect or prevent an important undesirable one. Interventions do not have to express the desired outcome as a direct instruction; often the highest-leverage move is structural or descriptive—for example, simplifying an interface, enforcing an invariant in code, or removing conflicting guidance.

[Intent](intent.md) names the effects and conditions that matter, and intervention theory turns that intent into a causal hypothesis across the system's levers:

| Lever                       | How it affects the encounter                                                                                                           |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Environmental text          | Clear descriptions, models, and readable code feed conceptual execution across both humans and agents.                                 |
| Channels                    | Required reading (such as entry surfaces and tool output) and exploratory paths govern what reaches attention and at what cost.        |
| Action surface              | Interfaces, affordances, and defaults shape which actions look normal and eliminate guesswork.                                         |
| Actual execution            | Static types, invariants, and runtime guards enforce boundaries directly instead of relying on memory.                                 |
| System response and state   | Truthful diagnostics, exit statuses, and honest persistent state keep conception aligned with reality.                                 |
| Cross-surface reinforcement | Compatible cues across text, interfaces, and execution help participants reconstruct and self-correct their frame without duplication. |

One change often acts through several levers at once—for example, source code supplies readable cues, defines an action surface, enforces invariants, and emits diagnostics. [Design](design/README.md) chooses the smallest set of interventions supported by a causal hypothesis, and [quality](quality/README.md) checks whether the combined result works in practice.
