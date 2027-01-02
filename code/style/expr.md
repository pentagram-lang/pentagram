# Expression style

Within [style](README.md), this document describes the expression of code at its smallest useful scale. It governs names, statements, local ordering, and other local decisions.

Code must express its task directly so a reader can construct verifiable understanding line by line ([meaning theory](../../doc/meaning/theory.md)) and debug or change it with confidence.

Good expression supports the [manifesto's aims](../../manifesto.md) of ergonomics, determinism, and efficiency in low-level code—following execution directly from explicit terms without unnecessary abstraction or machine work.

[Subtractive design](../../rm/README.md) applies to every code expression so the code states what is needed and nothing else.

The rules here are shared defaults, not a demand that every unit of code sound the same.

## Lead to use

Begin with the task the code exists to perform. Let the first useful names and expressions establish what enters the computation, what changes, and what result leaves it. Do not make a reader pass through project setup, incidental machinery, or generic orchestration before they can see the task.

A local sequence should make its next useful step apparent. If the result matters, let the path towards that result remain visible. If a condition controls a task, put the condition where the task can be understood. If an effect crosses a boundary, show that boundary rather than hiding it in a helper whose name says little.

Code should lead to use in the same way prose does under [house style: lead to use](../../doc/style/house.md#lead-to-use). The reader should not have to begin with the author's history, the order in which the code was discovered, or everything the implementation happens to know.

## Preserve order of tasks

Arrange local code from input through transformation to result and effect. Put each value near the task that gives it meaning. Put a condition before the task it governs, keep related alternatives together where their distinction is made, and make a result visible where the computation establishes it.

When nesting hides that sequence, name the steps. Do not send the reader through distant mutable state, callbacks, or generic dispatch to discover a local task. Just as [house style: follow the thought](../../doc/style/house.md#follow-the-thought) orders prose for conceptual flow, source order should explain what the code does rather than recording how it was discovered.

## Name what happens

Code's reasoning lives in its names and choices. Under [terminology](../../doc/style/terminology.md), names are interfaces to concepts shared across documentation, code, and diagnostics, so source identifiers should carry the subject's governing vocabulary directly rather than forcing readers to translate between prose and code. Name the task that actually occurs: `resolve_module` says more than `process`, `advance_cursor` says more than `handle`, and `content_hash` says more than `data`.

Name a value after the concept it carries, not after its storage or temporary role. Name the actor when responsibility matters. Prefer singular, specific names, and preserve established identifiers, syntax, commands, and external terminology when they are exact parts of the interface ([terminology: map names across surfaces](../../doc/style/terminology.md#map-names-across-surfaces)). Otherwise, remove unexplained abbreviations and general verbs that leave readers guessing.

A short name is efficient only when the reader already has the right meaning for it. Do not flatten a precise task into neutral names or layers because a more direct shape feels less conventional.

## Remove development residue

Exploration is not a source feature. When an investigation ends, remove temporary scaffolding—for example, debug prints, trace variables, commented-out alternatives, and diagnostic branches that exist only to inspect a problem.

A diagnostic that belongs to the running system is not residue. Give it an ordinary name, a deliberate effect boundary, a documented contract where needed, and evidence that covers its behaviour. Do not preserve a temporary mechanism by disguising it as infrastructure.

Project context must not leak into implementation. Do not make a current source file depend on a task, draft, session, conversation, or discovery story that is not part of the code's subject. A contributor who reads the source later must be able to understand its current task without private project records or author memory. A clean repository checkout without temporary files must execute correctly.

## Document contracts and justify comments

The [documentation standards](../../doc/README.md) govern all documentation in or alongside code, including local governing documentation for both public and internal subsystems ([contributing: code and governing documentation](../../CONTRIBUTING.md#code-and-governing-documentation)). Keep one authority for each governing claim ([claims: give each governing claim one authority](../../doc/meaning/claims.md#give-each-governing-claim-one-authority)) so doc comments and local documentation reinforce each other without drifting into parallel contracts.

Public documentation in code states the contract callers may rely on—for example, behaviour, invariants, and preconditions. Do not expose internal implementation details in public documentation. When an internal detail changes a contract, state the contract; otherwise keep the detail private.

Inline comments serve a narrower purpose inside implementation code. Prefer clear names, explicit types, local ordering, and clean module structure first so the code itself builds verifiable understanding of what it does ([meaning theory](../../doc/meaning/theory.md)). Write an inline comment only when source code alone cannot encode a non-obvious constraint—for example, a subtle invariant, a hardware or protocol trade-off, or why an unusual order of operations is required—so readers do not fill that gap with false assumptions. Never write inline comments that narrate what the code already says—narrative paraphrase creates a second unverified description that drifts from execution—and never leak project, task, or session context into comments.

## Keep style local

These expression style rules are shared, but every code unit does not need the same shape. Choose the form, density, or notation that best serves the local code.

Keep that choice local to the code it serves. It must not silently change shared names, semantics, or the meaning of a common code pattern. Do not force unrelated code into the same shape.
