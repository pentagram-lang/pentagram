# Coding standards

Code is Pentagram's interface to the machine. It is what implements the executable side of the language itself, and it also implements execution for the contributor environment. This gives code a deep, foundational responsibility.

If code is not correct, there is no forgiveness: the machine will execute incorrect code faithfully, and produce incorrect results. If code is not clear, no contributor will be able to safely change it, and the cost of changes will increase over time without bounds until changes grind to a halt.

All Pentagram code must be clearly correct—and the only acceptable way to write code is as a clearly correct expression of clearly correct governing documentation (see [contributing: code and governing documentation](../CONTRIBUTING.md#code-and-governing-documentation)). Code without governing documentation, code that deviates from it, or code too complex to verify clearly against it is unacceptable, regardless of whether it appears to work. Keeping code strictly subordinate to its governing documentation is what turns local documentation into a fast, accurate working index for the codebase.

Writing code that meets that standard depends on a good sense of taste expressed in every decision, small and large, through the entire software-development lifecycle.

The `code/` directory defines the mechanics of that taste: how code runs fast, expresses intent, uses patterns, and is judged. Governing documentation for specific subsystems belongs beside those subsystems under the [documentation standards](../doc/README.md); the documents here govern code as a system whose properties emerge through relationships and interactions.

The three aims in the [Pentagram manifesto](../manifesto.md) guide the standards for the code system:

- **Ergonomics:** make helpful software, and write code that is easy to work with.
- **Determinism:** make dependable software, and write code that is immediately accessible to reasoning.
- **Efficiency:** make responsive software, and write the minimum code needed.

These aims improve the code as a system. They do not make unclear or incorrect code acceptable.

## Performance

[Performance](performance/README.md) defines Pentagram's performance standard: designing for speed through mechanical sympathy and structural work discipline, and verifying it across the software lifecycle with multiple measurement modes.

## Style

[Style](style/README.md) describes how code expresses intent through structural and textual patterns that keep it legible, predictable, and safe to change.

## Quality

[Quality](quality/README.md) judges whether code is clearly correct, and specifies how tiered evidence is used to show, with the highest practical certainty, that Pentagram has no defects.
