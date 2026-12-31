# Shared design

Within [environment design](README.md), shared design builds one coherent environment that leverages human and agent capabilities together. Good design for humans and good design for agents are synergistic by default: clear domain concepts and local context sharpen reasoning, while structural safeguards and honest feedback keep execution predictable for both human schema activation and LLM probability conditioning. Begin with shared design to build one strong shared surface, and reach for [human design](human.md) or [agent design](agent.md) only where human and agent mechanisms genuinely diverge.

This document separates mandatory design contracts, which every design must satisfy, from situational shared design principles. Each principle compresses many techniques into a causal relationship that guides the choice among interventions; it is not an inventory to reproduce. Apply the principles that can materially change an identified effect, then record one unified causal hypothesis for [environment quality](../quality/README.md) to evaluate. Marked examples illustrate application without prescribing an intent or intervention.

## Mandatory design contracts

### Account for the whole total environment

Design must account for the complete total environment within the identified causal boundary, including any material cause owned by another subject. Participants experience a task from its starting condition through its consequential result and recovery, not an isolated artifact. Documentation and executable systems succeed or fail as one path even when different subjects own them. An intervention may change only one surface, yet its causal hypothesis must explain how that change works with the rest of the environment.

### Benefit both participant classes

An environment **benefits a participant class** when it produces or preserves at least one desirable environmental effect for that class. Avoiding an important undesirable environmental effect is necessary, but avoidance alone is not a benefit.

The complete environment must benefit both humans and agents, though every individual cause need not benefit both.

### Keep participant paths compatible

Shared synergy is the default. When human and agent mechanisms genuinely diverge, design may introduce an explicit **scoped trade-off** that accepts a bounded cost—such as a separate projection, extra maintenance surface, or non-blocking friction—at the smallest scope where it changes the effect. Every participant-specific path must preserve one governing meaning, stay compatible in what the environment permits and produces, and introduce no contradiction, duplicated authority, quiet obstruction, or important undesirable environmental effect on the other class.

### Prevent cross-participant compensation

Every applicable effect and requirement must be satisfied across participant classes. A benefit for one participant class does not compensate for an important undesirable environmental effect on another.

## Shared design principles

### Keep context local and required reading intentional

An environment supports reasoning only through what enters the observed environment. Keep a subject's contracts and behaviour local so participants can work within bounded capacity—human working memory and agent context windows—without global search.

Structure local entry documentation as a living map that orients participants before leading into detail ([documentation topology](../../doc/structure/topo.md)). Keep durable authority at one canonical scope ([claims: give each governing claim one authority](../../doc/meaning/claims.md#give-each-governing-claim-one-authority)) and link to it instead of pasting competing copies across surfaces. Separate **required reading** (for example, always-loaded entry surfaces, curated task context, and runtime tool output) from exploratory reading reached on demand, keeping required reading intentionally lean and making the prose around each exploratory pointer state why the target matters. On runtime surfaces that check references dynamically, surface missing or stale optional references visibly as a live diagnostic without breaking unrelated reads, while gating admission fail-closed whenever a missing or stale target carries governing authority.

Protect the channel before an encounter begins as well. Where ambient external state or unverified configuration could silently compete with governing authority, gate admission fail-closed so the encounter cannot proceed under hidden instructions.

### Reinforce one conceptual model through consistency and repetition

Participants rarely encounter an environment linearly through one artifact; they enter piecemeal across documentation, interfaces, and runtime feedback while working within bounded attention. Present the same core concepts, terminology, and interaction patterns consistently across every surface ([models](../../doc/meaning/models.md) and [terminology](../../doc/style/terminology.md)) so participants never have to translate between parallel vocabularies or guess whether two labels name the same thing.

Use priming cues and purposeful repetition deliberately to strengthen that conceptual model. Concise orientation cues—such as overview blurbs, command summaries, or clear headers—frame the model before granular detail arrives, giving humans schema slots to attach specifics to and conditioning agents before deeper inspection. Restating a high-priority boundary or consequence at the point of decision aids recall for humans and reinforces context for agents, provided it stays lean and does not duplicate mutable guidance where copies can drift and conflict.

Keep purposeful reinforcement distinct from competing authorities. Every summary, cue, or local restatement must agree with—and, where applicable, point back to—one canonical meaning rather than drifting into contradiction or adding low-value noise.

### Keep descriptions accurate and guidance warranted

Documentation and runtime tool output both mix descriptions of what holds with guidance about what to do next, and [description and guidance](../../doc/meaning/guidance.md) governs that balance. Accurate descriptions leverage participant reasoning across unfamiliar cases, and deliberate, well-grounded guidance channels shared craft and workflows effectively; unnecessary or conflicting guidance, by contrast, is costly to follow, brittle under changing context, and disastrous when rules pull in opposite directions.

Apply that discipline with extra care on required-reading surfaces, where every extra rule or speculative suggestion conditions broad sets of encounters. Include guidance only when it is clearly correct for the situation the participant faces, delete guidance that assumes the participant's intent, and stop at clear description whenever description alone lets the participant decide.

### Design for durable frame reconstruction and conflict resolution

Participants reconstruct a temporary working frame in each encounter; no single prompt or introductory explanation serves as the durable authority. Lead with the required result, its success conditions, and the invariant behind each boundary so participants can generalize accurately to new cases instead of repeating fixed steps mechanically. Prescribe a rigid procedure only when following that exact sequence is itself part of the required effect.

Let documentation, interfaces, and actual execution corroborate one another around one canonical meaning so one surface can correct a distorted reading of another. Minimize self-conflicts across the environment. When two surfaces can still disagree, define explicit conflict-resolution rules that name the governing authority and tell the participant or system how to proceed.

When preventing a mistake requires stacking prose caveats and warnings around an interface, treat that accumulation as a design smell. Reshape or subtract the underlying hazard instead of adding more cautionary text.

### Make the safe path natural and prevent invalid action

Do not rely on participant memory or perfect attention when code can enforce a critical invariant. Make invalid states and unauthorized actions unrepresentable or structurally prevented, and pair that enforcement with ergonomic defaults so the safe path is also the easiest path to follow. When participants feel pressured to bypass a safeguard or punch holes in a constraint, treat that friction as a defect in safe-path ergonomics rather than a failure of discipline.

Eliminate uninformed usage. An interface must never require a participant to supply inputs, make decisions, or coordinate steps that they lack the local data to determine correctly. Move routine derivation and translation into the system, give each exposed action one specific purpose with exact inputs and failure semantics, and make the natural call express the intended boundary.

> **Example**
>
> A command that expects participants to copy internal identifiers from another tool invites guessing and silent mismatch. A safer design derives the target from live state, prints the resolved path before acting, and keeps an explicit override for exceptional cases.

### Anchor action boundaries to reversibility and phase

Define ordinary in-scope work alongside the consequential boundaries that require explicit authorization. Anchor those boundaries to reversibility and blast radius so local reversible edits stay smooth while irreversible or external effects remain deliberately gated. Make executable enforcement agree with textual authority wherever code can check the boundary.

Separate read-only discovery from state-changing mutation, and keep stable contracts distinct from replaceable execution methods. Enforce prerequisite readiness gates in code before a mutating action can proceed. Before committing a consequential or irreversible action, show the exact resolved target and its recovery consequence; during recovery, provide side-effect-free inspection paths so participants can verify live state without altering it.

### Deliver truthful and deterministic feedback

Actual execution corrects conception only when its observations are timely, honest, and deterministic. Pair fast local checks with deeper verification, keep automated feedback quiet on normal paths and free of recurring false alarms so participants do not habituate and ignore real failures, and disclose any coverage gap when a fast or partial check skips work that full verification performs.

Never degrade silently, swallow operational failures, or report partial execution as unqualified success. Translate internal failures into the emitting surface's domain vocabulary ([terminology](../../doc/style/terminology.md) and [house style: be exact, then stop](../../doc/style/house.md#be-exact-then-stop)) so the diagnostic names what failed, which invariant broke, and what state resulted. Because runtime diagnostics are required reading during troubleshooting, a clear problem description is often enough on its own; where guidance on a failure is warranted, prefer diagnostic guidance that helps inspect the situation over fix guidance ([description and guidance: describe problems before offering diagnostic guidance](../../doc/meaning/guidance.md#describe-problems-before-offering-diagnostic-guidance)).

Require factual and completion claims to follow direct observation of the relevant surface and applicable checks, leaving any remaining uncertainty visible.

> **Example**
>
> Deleting cached state fails partway through. Printing `done` hides the broken invariant and corrupts the next step; reporting what was removed and what remains lets the participant understand and repair the state accurately.

### Keep separate state planes honest and handoffs bounded

When work spans separate state planes that cannot update atomically—such as recorded planning state and live repository or system state—keep each plane's authority explicit, surface mismatches directly, and never silently blend or overwrite one plane from the other.

When an environment compresses state into a bounded handoff across sessions or encounters, preserve active scope and authorization boundaries intact. Disclose explicit omission counts whenever a collection is truncated, and pair each truncated view with the exact follow-up inspection path or command needed to inspect the omitted detail.

## Produce a unified design hypothesis

State one causal hypothesis for the complete total environment. Name the intended effects, the environmental causes the intervention changes, the predicted path through conceptual and actual execution across human and agent encounters, and the expected outcomes under the applicable participant, situation, and encounter-noise conditions. When an effect depends on correcting a frame distortion, name the material distortion and explain how the combined environment corrects it.

Record any scoped participant trade-off and mark unsupported beliefs about humans, models, or external harnesses as assumptions. [Environment quality](../quality/README.md) uses this unified hypothesis to select proportionate evidence and judge the implemented environment without treating assumptions as established fact.
