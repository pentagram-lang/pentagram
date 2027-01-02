# Documentation standards

Documentation is the living map and primary semantic authority of a codebase. Rather than going stale beside growing code, local documentation drives day-to-day understanding: contributors start from a subject's nearby `README.md` to grasp its purpose and governing contract, then move directly to the exact code they need. Because readers rely on it to reason across unfamiliar cases, documentation anchors every surface in clear description and uses guidance deliberately where shared craft, workflows, or boundaries earn its weight ([meaning: description and guidance](meaning/guidance.md)).

When a subject is implemented in code, compact, clearly correct governing documentation establishes the explicit design and invariants as a single authority while accepted implementation and tests realize and validate it ([coding standards](../code/README.md) and [contributing: code and governing documentation](../CONTRIBUTING.md#code-and-governing-documentation)), keeping the living map trustworthy.

Each subject owns its documentation surface at the smallest complete scope and stands on its own without project records or author memory; `doc/` defines the shared standards rather than housing individual subjects. Every surface must be clearly correct—accurate within its scope and easy for readers to find, understand, and use, since neither guarantees the other—in service of the [manifesto's aims](../manifesto.md) of ergonomics, determinism, and efficiency.

## Meaning

[Meaning](meaning/README.md) defines how documentation builds verifiable understanding from written text. It grounds inspectable claims, the balance between description and guidance, coherent models, and exact equations in one shared epistemological basis.

## Structure

[Structure](structure/README.md) describes where documentation lives and how readers move through files, sections, links, and companions.

## Style

[Style](style/README.md) governs how documentation expresses ideas cleanly across prose, technical forms, and names without shifting their force. It sets shared writing defaults through house style and keeps concept names stable across documentation, code, and interfaces.

## Quality

[Quality](quality/README.md) judges a complete documentation surface for accuracy, reader use, and the applicable standards. Its evidence comes from mechanical checks, reader trials, and independent review where those methods add useful information.
