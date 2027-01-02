# Theory

Within [meaning](README.md), theory explains how documentation encodes meaning and how a reader constructs verifiable understanding from that text. Written text does not ship the author's mental model intact; it supplies explicit symbols from which a human or agent must rebuild a working model of the subject. Everything else in [meaning](README.md)—inspectable claims, the balance between description and guidance, coherent models, and exact equations—exists to make that reconstruction reliable.

## Text and understanding

Meaning happens across two halves: what the text encodes and what the reader constructs in their own mind. Because a fresh reader brings only the text and their own prior knowledge, every omitted boundary or ambiguous term becomes a gap that the reader fills with assumptions.

An author reading their own writing rarely notices those gaps because memory quietly supplies what the text left out. Documentation closes that divide by encoding concepts, conditions, and boundaries explicitly in text so a reader can reconstruct the subject without author memory or conversation history.

## Verifiable and apparent understanding

Smooth prose can produce **apparent understanding**: a reader feels oriented or follows a familiar script, yet cannot check whether their interpretation still holds or predict what happens when conditions shift.

**Verifiable understanding** sets a higher bar. A reader genuinely understands a documented subject when they can tell what holds under named conditions, trace what grounds it, and derive sound conclusions for cases the text did not enumerate.

Documentation aims for verifiable understanding rather than fluent reassurance. Vague qualifiers and smoothed-over disagreements undermine understanding even when the writing reads effortlessly.

## Grounds of knowledge

Understanding stays reliable only when a reader can tell what grounds a proposition, what kind of check could overturn it, and where grounding stops. Rather than blurring different bases of trust into one flat voice, documentation keeps key epistemic distinctions explicit—for example:

- **Authority versus evidence:** **Semantic authority** states what a governed system is required to be or uphold, belonging to one owning document at the smallest complete scope; repetition, formal tone, or working code does not quietly become a second authority. **Evidence** records what direct observation, testing, or measurement establishes about reality, confirming whether a factual claim holds or an implementation conforms without deciding which requirement governs.
- **Premises versus derivation:** Primary definitions, root claims, primary state, or root equations form the governing basis. A **derivation** shows that a conclusion follows from that basis, inheriting every limit and status of its premises rather than creating an independent source.
- **Established versus provisional:** Settled facts and accepted contracts carry different force from provisional material—for example, assumptions, hypotheses, estimates, rationale, proposals, and aspirations—which remain open to verification, trade-off review, or revision.
- **Known versus unknown or conflicted:** Exposing where knowledge stops or where claims and observations disagree preserves honest understanding; smoothing over an unknown or a conflict fabricates false certainty.

## From epistemology to documentation

Each leaf in [meaning](README.md) answers one requirement of building verifiable understanding from text:

- [Claims](claims.md) makes individual propositions inspectable so a reader can verify what is asserted, its scope and authority, and its relationship to evidence.
- [Description and guidance](guidance.md) separates verifiable claims about what holds from action-directing guidance, explaining how accurate description grounds reasoning and what makes deliberate, well-scoped guidance powerful while reactive or conflicting rules degrade it.
- [Models](models.md) connects claims into a working mental model—selecting essential concepts, relationships, and limits so a reader can reason through unfamiliar cases.
- [Equations](equations.md) gives selected relationships exact mathematical form when prose leaves ambiguity and checkable derivations pay off.

In [coding standards](../../code/README.md), written code applies this same basis to executable text—encoding concepts directly in checked structure and stable names so readers build verifiable understanding alongside the machine, while governing documentation remains the single semantic authority. In [environment standards](../../env/README.md), [environment theory](../../env/theory.md) builds on both to explain how documented meaning and written code interact with interfaces, required and exploratory channels, and execution feedback across human and agent encounters.
