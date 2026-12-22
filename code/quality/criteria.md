# Criteria

Within [quality](README.md), code quality judges whether code is a clearly correct expression of clearly correct governing documentation across its complete execution surface (see [contributing: code and governing documentation](../../CONTRIBUTING.md#code-and-governing-documentation)). The code must faithfully execute its documented behaviour across all valid and invalid conditions, and contributors and developers must be able to understand, verify, and safely change it.

Correctness and clarity are distinct and non-compensatory. For correctness, code must have clearly correct local governing documentation and satisfy its functional, operational, and safety contracts without undocumented behaviour, resource leaks, or state corruption. Under [error handling](err.md), code enforces invariants explicitly: expected branches return domain data, operational failures use declared errors, violated internal invariants terminate the failing isolation unit immediately rather than propagating corrupted state, and untrusted external inputs or expected operational failures never trigger crashes. For clarity, code must reveal its intent and data flow directly so contributors and developers can verify that it expresses its governing documentation, predict its behaviour, and modify it safely. Readable code that deviates from its governing documentation is broken; working code that cannot be verified or understood creates maintenance debt that eventually halts progress. Code is not clearly correct when either condition fails.

## Use the standards and governing documentation

Use [performance](../performance/README.md) for managing computational work, matching scale regimes, applying data-oriented memory layouts, and designing for mechanical sympathy with hardware. Use [style](../style/README.md) for clear low-level expression, functional data and effect design, privacy boundaries, and modular partitioning. Use [type](type.md) for compile-time invariants, [error handling](err.md) for failure boundaries and recovery contracts, [lint](lint.md) for mechanical checks, and [test](tst.md) for runtime and manual verification. Apply [subtractive design](../../rm/README.md) across code and supporting configuration to remove dead code, speculative abstractions, and unneeded complexity.

The code contract comes from these standards, from repository architecture, and from the governing documentation and interface specifications local to the subject. A local document, module, or package can establish a narrower convention or stricter contract for the surface it owns, but it must declare that scope directly. Each pillar's README leads to its detailed standards.

Judge the code against that contract, the machine execution it produces, and the needs of contributors and developers. Project records, private conversation, and author memory do not supply substance that the code and its governing documentation omit. The code must stand on its own text, explicit interfaces, and local governing documentation.

Violations of [performance](../performance/README.md), [style](../style/README.md), [subtractive design](../../rm/README.md), and the quality standards above are correctness problems. Code must match the Pentagram contract in what it computes, how it consumes machine resources, and how its structure expresses intent. An inefficient algorithm or an obscure abstraction is a system defect, not a cosmetic flaw. Conforming to these standards is necessary, yet does not alone guarantee clear correctness.

## Judge the complete execution surface

Judge the complete execution surface, starting with public entry points and following the execution path through every state transition, invariant check, transformation, and side effect. Include data representations, resource lifecycles, and explicit error handling paths. An isolated routine can run successfully on expected inputs while the complete surface still fails because it crashes on untrusted boundary inputs, leaks resources, lacks backpressure, or leaves state corrupted after an error.

Under [subtractive design](../../rm/README.md), dead code and speculative abstractions impede understanding and must not be retained. Conversely, an omission is a defect when an invariant goes unenforced, an error path remains unhandled, a stated contributor or developer use cannot be carried out safely, or the contract requires it. Fast execution cannot compensate for impenetrable structure. Clean presentation cannot compensate for incorrect computation.

## Weigh adequate evidence

Evidence adequacy is proportional to operational risk and leverage. **Operational risk** is the likelihood and severity of failure modes across the execution surface—such as silent data corruption, boundary crashes, resource exhaustion, or scaling cliffs. **Leverage** is how broadly a component, interface, or invariant affects dependent callers, subsystems, and future changes. Higher risk or broader leverage demands stronger, multi-tiered evidence. Positive evidence does not itself assess risk: state the material failure modes and consequences even when existing checks pass.

Stage verification from inexpensive static checks upward: apply static type checking, mechanical lint, and targeted local tests before investing compute and contributor time in broader test suites, performance measurement, or independent review. Each tier targets distinct failure modes, and no single tier establishes complete correctness alone. Choose the smallest evidence set that makes the complete judgement adequate, and stop when additional verification cannot materially change the outcome.

Evidence supports only the conditions, properties, and substrates it actually exercises:

- **Static type checking** verifies that bindings, conversions, and expressed type invariants hold across all branches, but proves nothing about unencoded runtime preconditions, algorithmic complexity, or external boundary contracts.
- **Lint** supports only the mechanical and static rules the linter checks.
- **Tests** support only their assertions under their recorded inputs, conditions, and execution substrates. Fakes and mocks establish internal logic only against assumed interface contracts; isolated real substrates (such as in-memory engines or RAM-backed temporary directories) establish local execution behaviour without proving live host, daemon, or external-service behaviour. High-risk live boundaries remain inconclusive until selectively observed against a matching real substrate or eliminated by structural enforcement.
- **Performance observation** supports only measured workloads on recorded hardware baselines.
- **Independent review** supports only its recorded subject and quality coverage.

The quality judgement is a pass only when adequate evidence supports both correctness and clarity across the complete execution surface. It is a fail when evidence establishes missing or unfit governing documentation, a contract violation, an unmet invariant, an unhandled failure mode, or a clarity problem that prevents verifying conformance or making safe changes. It is otherwise inconclusive when material evidence is missing, contradictory, or too weak to decide.
