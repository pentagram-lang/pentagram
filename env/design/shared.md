# Shared design

Within [environment design](README.md), shared design governs the single `total-environment` across human and agent encounters. High-quality design for humans and high-quality design for agents are synergistic by default: clear domain concepts and local context sharpen reasoning, while structural safeguards and honest feedback keep execution predictable for both human schema activation and LLM probability conditioning. Begin with shared design to build one coherent environment, and reach for [human design](human.md) or [agent design](agent.md) only where human and agent mechanisms genuinely diverge.

Each design method compresses many techniques into a small set of causal principles. A principle states a relationship the design must preserve and guides the choice among interventions; it is not an inventory to reproduce. Apply the principles that can materially change an identified effect, then record one causal hypothesis for [environment quality](../quality/README.md) to evaluate. Marked examples illustrate application without prescribing an intent or intervention.

## Account for the whole total environment

Design must account for the complete `total-environment` within the identified causal boundary, including any material cause owned by another subject. Participants experience a task from its starting condition through its consequential result and recovery, not an isolated artifact. Documentation and executable systems succeed or fail as one path even when different subjects own them. An intervention may change only one surface, yet its causal hypothesis must explain how that change works with the rest of the environment.

## Benefit both participant classes

An environment **benefits a participant class** when it produces or preserves at least one desirable environmental effect for that class. Avoiding an important undesirable environmental effect is necessary, but avoidance alone is not a benefit.

The complete environment must benefit both humans and agents, though every individual cause need not benefit both.

## Keep participant paths compatible

Shared synergy is the default. When human and agent mechanisms genuinely diverge, design may introduce an explicit scoped trade-off, provided it stays bounded to the smallest scope where it changes the effect and preserves one governing meaning. Participant-specific expressions or paths must remain compatible in what the environment permits and produces; a cause aimed at one class cannot contradict the shared system, duplicate authority, or quietly obstruct the other class.

## Prevent cross-participant compensation

Every applicable effect and requirement must be satisfied across participant classes. A benefit for one participant class does not compensate for an important undesirable environmental effect on another.

## Keep context local and channel disclosure deliberate

An environment shapes cognition only through what enters the `observed-environment`. Keep a subject's contracts and behaviour local so participants can reason within bounded capacity—human working memory and agent context windows—without global search.

Structure local entry documentation as a working index that orients participants before leading into detail. Keep durable authority at one canonical scope and link to it instead of pasting competing copies across surfaces. When a condition, warning, or consequence governs an action, state it locally at the point of use rather than hiding it behind remote links.

Separate upfront required context from progressive-disclosure references so routine encounters stay lean. Make the text surrounding each pointer explain why the target matters to the current scope. When a reference target becomes missing or stale, surface that staleness visibly as a live diagnostic without breaking unrelated reads.

Protect the channel before an encounter begins as well. Where ambient external state or unverified configuration could silently compete with governing authority, gate admission fail-closed so the encounter cannot proceed under hidden instructions.

## Design for durable frame reconstruction and conflict resolution

Participants reconstruct a temporary working frame in each encounter; no single prompt or introductory explanation serves as the durable authority. Lead with the required result, its success conditions, and the invariant behind each rule so participants can generalize accurately to new cases instead of repeating fixed steps mechanically. Prescribe a rigid procedure only when following that exact sequence is itself part of the required effect.

Let documentation, interfaces, and actual execution reinforce one another around one canonical meaning so one surface can correct a distorted reading of another. Minimize self-conflicts across the environment. When two surfaces can still disagree, define explicit conflict-resolution rules that name the governing authority and tell the participant or system how to proceed.

When preventing a mistake requires stacking prose caveats and warnings around an interface, treat that accumulation as a design smell. Reshape or subtract the underlying hazard instead of adding more cautionary text.

## Make the safe path natural and prevent invalid action

Do not rely on participant memory or perfect attention when code can enforce a critical invariant. Make invalid states and unauthorized actions unrepresentable or structurally prevented, and pair that enforcement with ergonomic defaults so the safe path is also the easiest path to follow. When participants feel pressured to bypass a safeguard or punch holes in a constraint, treat that friction as a defect in safe-path ergonomics rather than a failure of discipline.

Eliminate uninformed usage. An interface must never require a participant to supply inputs, make decisions, or coordinate steps that they lack the local data to determine correctly. Move routine derivation and translation into the system, give each exposed action one specific purpose with exact inputs and failure semantics, and make the natural call express the intended boundary.

> **Example**
>
> A command that expects participants to copy internal identifiers from another tool invites guessing and silent mismatch. A safer design derives the target from live state, prints the resolved path before acting, and keeps an explicit override for exceptional cases.

## Anchor action boundaries to reversibility and phase

Define ordinary in-scope work alongside the consequential boundaries that require explicit authorization. Anchor those boundaries to reversibility and blast radius so local reversible edits stay smooth while irreversible or external effects remain deliberately gated. Make executable enforcement agree with textual authority wherever code can check the boundary.

Separate read-only discovery from state-changing mutation, and keep stable contracts distinct from mutable execution methods. Enforce prerequisite readiness gates in code before a mutating action can proceed. Before commitment, show the exact resolved target and its recovery consequence; during recovery, provide side-effect-free inspection paths so participants can verify live state without altering it.

## Deliver truthful, deterministic, and bounded feedback

Actual execution corrects conception only when its observations are timely, honest, and legible. Pair fast local checks with deeper verification, and keep automated feedback deterministic and free of recurring false alarms so participants do not habituate and ignore real failures.

Translate internal failures into the emitting surface's domain vocabulary, naming what failed and which invariant broke alongside the resulting state and the remediation that can resolve it. Never degrade silently, swallow operational failures, or report partial execution as unqualified success. When a fast or partial feedback loop skips checks that full verification performs, disclose that coverage delta explicitly so a partial pass is never mistaken for complete verification.

Require factual and completion claims to follow direct observation of the relevant surface and applicable checks, leaving any remaining uncertainty visible.

> **Example**
>
> Deleting cached state fails partway through. Printing `done` hides the broken invariant and corrupts the next step; reporting what was removed, what remains, and the safe recovery command lets the participant repair the state accurately.

## Keep separate state planes honest and handoffs bounded

Derive active scope and identity from live environment state instead of expecting participants to remember or restate them. When work spans separate state planes that cannot update atomically—such as recorded planning state and live repository or system state—keep each plane's authority explicit, surface mismatches directly, and never silently blend or overwrite one plane from the other.

When an environment compresses state into a bounded handoff across sessions or encounters, preserve active scope and authorization boundaries intact. Disclose explicit omission counts whenever a collection is truncated, and pair each truncated view with the exact follow-up command needed to inspect the omitted detail.

## Produce a unified design hypothesis

State one causal hypothesis for the complete `total-environment`. Name the intended effects, the environmental causes the intervention changes, the predicted path through conceptual and actual execution across human and agent encounters, and the expected outcomes under the applicable `participant`, `situation`, and `encounter-noise` conditions. When an effect depends on correcting a frame distortion, name the material distortion and explain how the combined environment corrects it.

Record any scoped participant trade-off and mark unsupported beliefs about humans, models, or external harnesses as assumptions. [Environment quality](../quality/README.md) uses this unified hypothesis to select proportionate evidence and judge the implemented environment without treating assumptions as established fact.
