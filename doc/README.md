# Documentation standards

Documentation is Pentagram's primary semantic authority. For any **subject**—a system, interface, process, standard, or question—documentation states what that subject means, how it behaves, how to use or change it, and what readers may rely on.

A documentation surface starts at its subject's local entry document (typically its `README.md`) and includes every document, section, and link that its reading path presents, along with any bound companions that support or validate the surface without becoming another authority. A surface stands on its own when a reader can recover its subject, scope, status, and reading path from the surface and the subject itself; project records, private conversation, and author memory are not part of that explanation. The `doc/` directory defines the shared standards for how documentation carries meaning, takes shape, uses language, and is judged—not a warehouse for individual subjects, each of which owns its claims at the smallest complete scope.

When a subject is implemented in code, documentation governs that code as well: implementation and tests realize or validate the documented meaning according to [coding standards](../code/README.md), and the code is acceptable when it is a clearly correct expression of clearly correct governing documentation (see [contributing: code and governing documentation](../CONTRIBUTING.md#code-and-governing-documentation)). Absent, unclear, or incorrect documentation breaks that authority—a working implementation cannot repair missing or misleading documentation after the fact—though this governs semantic authority rather than prescribing a fixed development order during iteration.

Documentation quality belongs to the complete surface, not to a change record or an authoring process. Documentation must be clearly correct: it must accurately describe its subject within its stated scope and status, and its intended readers must be able to find, understand, and use the information without reconstructing missing context. These conditions belong together, and neither guarantees the other; [quality](quality/README.md) explains how to judge both across the complete surface.

The [manifesto's three aims](../manifesto.md) guide these standards:

- **Ergonomics:** give readers a short, understandable path.
- **Determinism:** make meaning, status, and links predictable.
- **Efficiency:** carry the needed information without avoidable reading or maintenance work.

The aims improve the documentation system. They do not make unclear or incorrect documentation acceptable.

## Meaning

[Meaning](meaning/README.md) describes the claims, concepts, relationships, and notation that documentation carries.

## Structure

[Structure](structure/README.md) describes where documentation lives and how readers move through files, sections, links, and companions.

## Style

[Style](style/README.md) describes how documentation expresses its meaning clearly and consistently.

## Quality

[Quality](quality/README.md) judges a complete documentation surface for accuracy, reader use, and the applicable standards. Its evidence comes from mechanical checks, reader trials, and independent review where those methods add useful information.
