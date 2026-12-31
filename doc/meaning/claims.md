# Claims

Within [meaning](README.md), a claim is the atomic proposition through which text builds verifiable understanding ([theory](theory.md)). A reader builds trustworthy understanding only when each proposition is inspectable—clear in what it asserts, its scope and authority, and what evidence could confirm or contradict it.

[Description and guidance](guidance.md) defines when to state what holds versus when to direct behaviour. [Models](models.md) governs how claims connect into a coherent account, and [equations](equations.md) gives selected claims an exact mathematical form. Local documentation decides which claims its subject requires.

## Write one assessable proposition

State the subject, what is asserted about that subject, and any condition that changes the assertion. Split a sentence when its parts have different scope, status, authority, or evidence. A reviewer should be able to ask what would confirm or contradict the claim.

Give a consequential claim the details needed to assess it. A behaviour claim identifies the observer, conditions, and result. A requirement identifies the responsible actor and obligation. An invariant identifies the domain in which it holds. A resource claim identifies the bounded resource and its unit for a named operation, input scale, and applicable conditions, and distinguishes a binding contract from provisional or empirical statuses (such as a target, design expectation, measurement, estimate, or unknown). A contract is a bounded set of such claims.

Use labels, identifiers, or metadata only when consequence, reuse, or traceability repays their maintenance cost.

## State kind, status, and scope

Make clear whether a claim is a definition, fact, requirement, recommendation, aspiration, proposal, rationale, or example. An example presents one instance; it does not establish the whole rule. Requirements and recommendations direct action rather than merely describing what holds, so include them only when warranted under [description and guidance](guidance.md).

For a descriptive claim, distinguish established fact, inference, conflict, and unknown. For a requirement, distinguish proposed and accepted authority, and track implementation conformance separately. Present existing behaviour, accepted requirements, and aspirations or proposals with distinct force.

State the smallest complete scope in which the claim applies. Name relevant versions, environments, actors, inputs, modes, times, and preconditions when they affect the conclusion. Silence does not establish permission, prohibition, compatibility, or a default.

Keep each claim about the subject the document governs. Do not present an active project, conversation, draft, or session as part of another subject. Project records may describe active project state because the project is their subject.

## Give each governing claim one authority

Documentation is the primary semantic authority for the systems it governs. Give each governing claim one owning document at the smallest scope where the claim is fully true. A shared claim belongs to the system or interface that defines it, not to whichever consumer describes it first.

Every governing claim must hold for its declared scope. If active claims compete within that scope, the governed design is incoherent. Repair the design until the claims can be made jointly true or one claim governs; do not preserve the conflict as parallel documentation authorities.

Use repository history for former claims and change history. Do not carry either in active claim text.

Delegate authority with a direct link and words that name the relationship. Dependent documentation can repeat the local consequence needed for correct use, but it must not create another apparent definition. Formal tone, repetition, code, and tests do not silently acquire semantic authority.

Prefer one governing basis to repeated independent claims. When a proposition follows from that basis, identify it as derived and preserve a direct path to its premises rather than restating the proposition as another authority. The derived proposition draws its authority from those premises. A change to the basis requires reconciliation of every dependent conclusion.

A derived proposition inherits every limiting condition and scope from its premises and cannot have stronger authority than the premises support. A proposed or unestablished premise remains visible as a condition on the conclusion; derivation cannot turn that premise into unconditional accepted authority. The derived proposition can have a different claim kind. For example, definitions can support a derived fact or law. State claim kind separately from authority.

## Relate evidence without confusing it for authority

Evidence supports or challenges a factual claim, shows whether implementation conforms, or tests whether a requirement produces its intended result. Evidence does not decide which claim governs.

A derivation shows that a conclusion follows from stated premises. It does not establish that the premises are true, authoritative, or appropriate for the system. Keep logical dependence and supporting evidence distinct so a valid derivation cannot conceal a defective premise.

Use the most direct evidence available and state the conditions needed to interpret it; for a resource measurement, name every condition that affects the result, such as the workload, runtime, hardware, and cache state. Distinguish established results from inference, and expose contradictory or inconclusive evidence instead of smoothing disagreement into confident prose.

## State system condition directly

A benefit names a property to preserve, the conditions that produce it, and the consequence that matters. A deficiency names an existing gap, its scope, and its consequence; omit speculative fix prescriptions, adding diagnostic guidance only when it helps inspect the gap ([description and guidance: describe problems before offering diagnostic guidance](guidance.md#describe-problems-before-offering-diagnostic-guidance)). A conflict names competing claims or contradictory evidence that cannot all be accepted. An unknown states the open question or unresolved decision, how misunderstanding or a wrong answer would affect the system or decision, and what could resolve it.

Do not turn benefits into praise, deficiencies into blame, unknowns into guesses, or disagreement into plausible prose. Distinguish an unknown from adjacent categories—such as an assumption, estimate, conflict, intentionally unspecified behaviour, or an unsupported claim.
