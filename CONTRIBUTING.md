# Contributing

Thanks for reading about how to contribute to Pentagram!

Start from the [root README](README.md) for orientation across the repository. This guide explains how to use [the manifesto](#using-the-manifesto) and [subtractive design](#subtractive-design) when designing and building a contribution, and [what a contribution needs to be accepted](#acceptance-criteria).

## Using the manifesto

Use the [manifesto](manifesto.md) to guide almost every decision about your contribution. It has three connected aims:

- **Ergonomics:** reduce friction in reading, using, and changing the system.
- **Determinism:** make meaning and behaviour predictable from explicit conditions.
- **Efficiency:** avoid unnecessary manual and automatic work.

These aims describe the kind of programming language Pentagram is trying to build. Ergonomics makes reasoning easier, determinism makes it dependable, and efficiency makes it useful in practice. They belong together: a contribution should not improve one by sacrificing another.

The goal is for every change to embody and support each aim, to the extent applicable and practical:

- **Embody.** Put the aim into practice in the system you are changing.
- **Support.** Help realize the aim across Pentagram.

## Subtractive design

Apply [subtractive design](rm/README.md) as the primary design discipline across code and documentation (as well as any other surfaces, e.g. configuration). Keep only what the current system requires, remove what is not required, and repair defects by simplifying or removing what supports them rather than accreting workarounds.

## Acceptance criteria

**Every contribution must be clearly correct: it must do what it is supposed to do, and be easy to understand.**

Your contribution must meet all its requirements, not just produce the expected output. The work itself must be easy to understand. A proof of correctness cannot make up for unclear work; clear presentation cannot make up for unmet obligations.

The subject matter and your resources set the practical limits. Within those limits, a contribution will not be accepted while anything remains unclear or incorrect.

There is no substitute for clearly correct. Probably correct or barely correct is not enough. Nor is work that readers can understand only after a struggle.

### Why it matters

Incorrect work adds defects or hazards to the repository, directly affecting contributors.

Unclear work risks future defects and hazards, because difficulty in understanding makes all later changes more likely to be unclear or incorrect.

By keeping every incremental change clear and correct, Pentagram itself incrementally becomes a better programming language.

Accepted work becomes part of the repository's future. A contribution must preserve or improve the conditions for later contributions to be clearly correct. Other contributors learn from accepted work and its examples; a defect in accepted work is not permission to repeat it in yours.

### Code and governing documentation

Code accepted into the repository must be a clearly correct expression of clearly correct governing documentation.

Governing documentation acts as a single authority for what a system is and must uphold, rather than duplicating implementation as a second specification. Code expresses that documentation by staying aligned with every explicit requirement while filling in implicit implementation details. Code without clear and correct governing documentation, or code that deviates from what its documentation requires, cannot be accepted. Neither can code so complex or opaque that readers cannot tell clearly whether it expresses its governing documentation.

Documentation is far better to review than raw implementation across working memory, speed, accuracy, and leverage. Keeping code faithful to its governing documentation—and reinforcing key concepts consistently across both—turns local documentation into a trustworthy living map, letting readers understand a system and locate the implementation they need without tracing an entire codebase.

This rule establishes semantic authority and acceptance, not a fixed work order. Exploration, prototyping, tests, code, and documentation can lead discovery in any useful order during development, provided the code and its governing documentation agree and are both clearly correct before acceptance.

### Examples

These examples show qualities that contributions might have. They are not a checklist or a preferred design. Clarity and correctness are separate. Each label says which qualities the example demonstrates; an omitted quality is not assessed.

#### Documentation

- **Clear:** A concise introduction makes the subject and next path apparent.
- **Unclear:** A procedure contains the needed facts, but its conditions and consequences are scattered.
- **Correct:** A reference accurately states the current contract and its limits.
- **Incorrect:** A document describes planned behaviour as current behaviour.
- **Clear but incorrect:** A document plainly states the wrong contract.
- **Correct but unclear:** A document accurately describes behaviour, but readers must reconstruct how its parts relate.

#### Code

- **Clear:** A small operation's purpose and data flow are apparent from its local structure.
- **Unclear:** An operation's meaning depends on hidden state.
- **Correct:** An implementation behaves as its contract describes across the cases that contract covers.
- **Incorrect:** An implementation works in familiar cases but violates a required case or changes unrelated behaviour.
- **Clear but incorrect:** Readable code produces the wrong result.
- **Correct but unclear:** Code satisfies its contract, but its behaviour is difficult to reconstruct.

Match the repair to the problem. More explanation, more checks, or a different design are not enough by themselves. Different designs can both be clearly correct; a preference for another design does not by itself show a problem with yours.

### Quality standards

What qualifies as clearly correct is grounded in repository standards, not intuition. Violating an applicable repository standard is a correctness defect, not optional polish; conforming to applicable standards is necessary for correctness, yet does not by itself establish clarity.

Pentagram has specific quality guides that apply depending on what a contribution includes:

- [Documentation quality](doc/quality/README.md) judges whether a documentation surface accurately describes its subject and gives meaning a durable, navigable, usable form.
- [Code quality](code/quality/README.md) judges whether code is a clearly correct, performant, maintainable expression of clearly correct governing documentation across its complete execution surface, with practical assurance against defects.
- [Environment quality](env/quality/README.md) judges whether documentation and code work together as a clearly correct environment that leverages human and agent capabilities across what participants understand, do, and observe, including results that actual execution permits or produces.

Other local documentation that intersects with the contribution also informs what is clearly correct.
