# Description and guidance

Within [meaning](README.md), documentation builds verifiable understanding ([theory](theory.md)) through two distinct kinds of claim: **description**, which states what holds, and **guidance**, which directs what to do. Both do real work, yet they behave differently when readers try to check them or apply them in a new situation. A descriptive claim can be verified directly against the system or its governing contract. Guidance depends on assumed goals and conditions, which makes good guidance remarkably powerful—and bad guidance remarkably damaging.

[Claims](claims.md) governs how individual propositions stay inspectable, and [models](models.md) connects them into a coherent account. This document defines how description and guidance work together, what separates good guidance from bad guidance, and how both apply to diagnostics and required reading.

## Anchor reasoning in description

Description explains what a system is and how it behaves across its domain, including its governing boundaries, invariants, and failure modes. Because an accurate description gives humans and agents a truthful model of the subject, it transfers cleanly to unfamiliar cases and future changes the author never anticipated.

When readers understand what holds, they can often reason directly to a sound decision for their own goal without step-by-step steering. Description therefore forms the foundation of every documentation surface: even where guidance does the main work, it rests on an accurate account of the system it governs.

## Recognize the power and cost of guidance

Guidance directs action—for example, through style standards, design methods, workflows, or explicit rules. Good guidance is a high-leverage tool. It distills hard-won judgement into repeatable practice, aligns contributors on shared craft, and keeps readers from re-deriving settled conventions on every task.

That same leverage creates an asymmetric cost. Guidance is easy to write in reaction to a single episode, yet costly for readers to hold in mind, apply, and maintain as the system evolves. It also fails far worse than description under conflict: two contradictory descriptions expose a factual disagreement that a reader can check against reality or the governing owner, whereas two conflicting rules pull action in opposite directions with no factual check to settle them.

## Distinguish good guidance from bad guidance

Because guidance shapes behaviour directly, its quality depends on whether it strengthens judgement or replaces it:

- **Good guidance is deliberate, grounded, and scoped.** It captures durable craft, shared standards, proven methods, or genuine boundaries—for example, a house style guide, a code design discipline, or a project workflow—where a shared approach pays off across many encounters. It states the invariant, reason, or trade-off behind each rule so readers understand why it works and can recognize when its conditions stop applying. It lives at the scope where it is relevant, so readers reach it when doing that work rather than carrying it everywhere.

- **Bad guidance is reactive, ungrounded, or misplaced.** It accumulates piecemeal as patches against past mistakes instead of repairing the underlying system or clarifying the description. It prescribes fixed steps from unstated assumptions about the reader's goal or state, or pads the text with vague advice, hedged recommendations, and competing paraphrases of rules owned elsewhere.

Delete guidance that is not clearly correct across the situations its readers face rather than softening it into hedging advice. When a defect comes from unclear behaviour or a missing safeguard, repair the description or the system first; add guidance only where directing action genuinely earns its cost.

## Keep description and guidance distinct

Both kinds of claim lose their reliability when one is disguised as the other ([claims: state kind, status, and scope](claims.md#state-kind-status-and-scope)):

- **Guidance disguised as description** states a rule, precondition, or preference as though it were an enforced fact—for example, "callers validate input before invoking `run`" or "modules stay under 200 lines". Because it sounds declarative, it hides who bears the obligation, whether exceptions apply, and whether the system actually guarantees it. A reader who treats the sentence as fact builds on an assumption the code does not enforce.

- **Description disguised as guidance** buries a system fact or invariant inside a bare instruction—for example, "always restart the daemon after editing `routes.toml`" instead of stating that the daemon loads `routes.toml` only at startup. That turns reusable knowledge into a blind ritual: the reader never learns what holds, cannot tell when the same behaviour affects another workflow or test fixture, and carries an extra rule where plain description would let them decide.

If a claim states what holds in the system, write it plainly so a reader can verify it. If it directs behaviour, own it openly as guidance and anchor it to the fact or invariant behind it.

## Describe problems before offering diagnostic guidance

Error messages, deficiency reports, and other diagnostic surfaces make this trade-off acute. Begin with an accurate problem description that states what failed, which invariant or contract broke, and what state resulted.

A clear problem description is often enough on its own, because it lets the reader inspect the situation and choose a repair that fits their actual intent. When guidance on a failure is warranted, prefer **diagnostic guidance**—pointing to a safe, direct way to inspect state or verify a premise—over **fix guidance** that prescribes a repair. A prescribed fix assumes both the reader's goal and their surrounding state, and it actively misleads whenever either differs.

> **Example**
>
> A configuration check detects an unrecognized key in a manifest. A fix-prescribing message tells the reader to delete the key, which destroys a valid setting when the real fault is an outdated tool or a misspelled key name. A descriptive diagnostic names the file, the unrecognized key, and the accepted contract; where helpful, diagnostic guidance points to the inspection command that displays the active schema.

## Keep required reading disciplined

The cost of guidance scales with how broadly a surface is read. In [environment standards](../../env/README.md), surfaces placed directly in a reader's path as **required reading**—for example, entry surfaces, curated task reading, and runtime tool output—consume attention on every encounter, including unrelated steps. Keep required reading intentional, lean, and primarily descriptive, reserving its rules for genuine universal boundaries and letting readers open deeper style, design, and workflow guides on demand through the living map ([topology](../structure/topo.md)).
