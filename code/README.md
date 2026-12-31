# Coding standards

Code serves two readers at once: the machine, which executes it faithfully—defects included—and the humans and agents who read it to understand, verify, and safely change the system. Because written code is text, readers reconstruct a working model from its written form—for example, its names, types, dataflow, and boundaries—just as they read prose ([meaning theory](../doc/meaning/theory.md)). When code obscures its state or domain distinctions, it breeds apparent understanding and compounds the cost of every later change; when it encodes those distinctions directly in checked structure, it builds verifiable understanding for readers and machines alike.

Under [contributing: code and governing documentation](../CONTRIBUTING.md#code-and-governing-documentation), code accepted into the repository must be a clearly correct expression of clearly correct governing documentation. Governing documentation holds single semantic authority for the explicit contract and invariants while code fills in implicit implementation details in faithful agreement, reinforcing the repository's living map without silently becoming a second authority.

Governing documentation for specific subsystems belongs beside those subsystems under the [documentation standards](../doc/README.md). The `code/` directory defines the shared standards for how code runs fast, encodes verifiable meaning, and proves its correctness across its relationships and interactions, in service of the [manifesto's aims](../manifesto.md) of ergonomics, determinism, and efficiency.

## Performance

[Performance](performance/README.md) defines the performance standard: designing for speed through mechanical sympathy and structural work discipline, and verifying it across the software lifecycle with multiple measurement modes.

## Style

[Style](style/README.md) describes how written code encodes meaning through local expression, functional dataflow, and partition boundaries so it stays legible, predictable, and safe to change.

## Quality

[Quality](quality/README.md) judges whether code is clearly correct, connecting compile-time guarantees and explicit failure contracts with tiered evidence across the complete execution surface.
