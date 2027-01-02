# Partitioning

Within [style](README.md), this guide governs partition design: how to scale code up using recursive, coherent, clearly correct units.

In database design, tables are partitioned to optimize compute resources such as memory, disk I/O, and locks. Under the [environment standards](../../env/README.md), code is partitioned to optimize both **contributor context**—human working memory and agent context windows—and machine data ownership across execution boundaries ([performance](../performance/README.md)). In both domains, partitioning restores locality so operations work within local capacity instead of demanding global coordination.

Partitioning and [functional programming](fn.md) depend on each other. Functional computation design gives each partition clean internal transformations over explicit data, which makes analysis and refactoring safe. Conversely, partition design is a fundamental tool for functional programming: each layer can encapsulate a bounded lower-level effect—such as exclusive mutation, transactional storage, incremental state, or bounded I/O—and elevate it into a simpler computation-based API or narrower domain effect for callers above it. **Functional core, imperative shell** ([functional programming: make effects explicit](fn.md#make-effects-explicit)) is the simplest two-layer instance of that pattern.

Code partitioning also works alongside documentation [topology](../../doc/structure/topo.md) and [models](../../doc/meaning/models.md). Both organize files and directories along the same ownership boundaries so governing documentation stays beside the code it governs, separating each unit's contractual distinctions from replaceable internal mechanism so readers build verifiable understanding locally ([meaning theory](../../doc/meaning/theory.md)) without tracing the rest of the codebase.

When data structures, effects, and the functions operating on them stay colocated within clear boundaries, safety and leverage compound together. Safety accelerates change because edits inside a partition rarely affect its neighbours; leverage scales because self-contained units compose into larger capabilities without inflating local complexity.

## Principles

Every partition defines a boundary of ownership and exposes an **API**: the explicit contract through which outside code interacts with it. [Subtractive design](../../rm/README.md) shapes every partition by stripping away everything non-essential until the partition holds only the minimum internal scope required for its capability and exposes only the minimum API callers need.

Four structural commitments make partition boundaries hold as a system grows:

- **Own data, invariants, and effects behind privacy:** A partition owns a bounded representation, invariant, or lower-level effect—such as exclusive in-place mutation, a transaction, cached incremental state, or bounded I/O—and hides its internals behind strong privacy (private by default, including data). On hot paths, hiding contiguous storage behind narrow interfaces—such as opaque typed handles, slices, or caller-owned exclusive buffers and arenas—preserves mechanical sympathy ([performance: localize work (structure)](../performance/README.md#localize-work-structure)) while leaving the partition free to change its internal layout without breaking callers.

- **Elevate effects through layering and abstraction:** A good API lets callers specify _what_ computation or domain operation they need through explicit input and output data, while the partition governs _how_ to achieve it. Stacking partitions turns lower-level effects and mechanics into simpler computation-based APIs (or narrower domain effects) for higher layers, keeping effectful code localized rather than scattered across the codebase.

- **Keep dependencies acyclic and downward-clean:** Dependencies flow strictly from higher-level orchestrators towards lower-level capabilities. Lower layers remain freestanding and know nothing about higher-level concerns such as caller workflows, CLI presentation, or outer-layer effects, so outer effects never leak downward across a boundary.

- **Choose sound boundary grain:** A partition must carry real conceptual weight. Avoid shallow pass-through wrappers that add indirection without owning a representation, invariant, or effect. Equally, avoid chatty micro-boundaries on hot paths that force per-item cross-boundary calls or defensive deep clones; design batch, slice, or borrowed-view interfaces so data stays contiguous across boundary crossings ([performance: schedule work (execution)](../performance/README.md#schedule-work-execution)).

## Scales

Partitioning is a recursive discipline applied across every level of software structure. The same governing principle—containing the minimum internal scope and exposing the minimum API—operates across four distinct scales:

- **Expressions:** Partition intermediate evaluation and temporary state within a function using local blocks, statements, and assignments ([expression style](expr.md)). This keeps low-level code from causing confusion in surrounding logic, ensuring function bodies remain clean and readable.

- **Data structures and functions:** Partition domain models across separate data structures, and partition computation across discrete functions ([functional programming](fn.md)). Coherent data and function design makes call sites direct and predictable.

- **Modules (files):** Partition cooperating data structures and functions into modules (represented on disk as separate files). A module enforces privacy rules to hide internal helpers and representation details, exposing only the exported symbols that form its public API.

- **Packages (directories):** Partition modules into a hierarchy of packages (represented on disk as directories). Packages are nested to build a recursive structure of subpackages, each with their own boundary and clean package-level API.

Across modules and packages, file and directory layout scales recursively by boundary weight (see [topology](../../doc/structure/topo.md) for documentation surfaces):

- **Same-prefix siblings:** Split related aspects of one stem within a package into `<stem>_<aspect>.<ext>` siblings, and place test companions beside their `<stem>.<subj_ext>` subject. Use `<stem>_test.<lang_ext>` shadow test files for automated Rust and Python implementation tests (such as `shell_test.rs` beside `shell.rs` or `cli_test.py` beside `cli.py`), `<stem>.test.penta` companions for `.penta` core language tests (such as `core/math.test.penta` beside `core/math.penta`; see [core](../../core/README.md)), and `<stem>.test.md` companions (such as `parser.test.md` beside `parser.rs`) for Markdown test contracts—documentation tests, environment tests, or [test techniques: manual testing](../quality/tst/techniques.md#manual-testing) when automation is unsuitable ([test](../quality/tst/README.md)).
- **Peer siblings:** Place distinct modules that share a package boundary as peer files in the same directory.
- **Child directories:** Extract a group of modules into a nested subpackage directory when it earns its own ownership boundary and package API.

Directory names must never contain `test` (case-insensitive). In file names, reserve `test` strictly for `<stem>_test.<comp_ext>` and `<stem>.test.<comp_ext>` companions paired with a sibling `<stem>.<subj_ext>` subject. When testing itself is the subject of a module or package directory, name it `tst` (for example, `tst.rs` or `boot/tst/`).

## Method

Good partitioning is the deliberate result of designing an API from the outside in. Rather than writing internal code and wrapping it in a hasty public interface, use this eight-step recipe to establish the boundary, define the API, and prune internal scope:

1. **Name the capability in one sentence.** State what the partition provides to callers without using implementation nouns or internal mechanics. If describing the capability requires the word "and", consider splitting it into multiple partitions. If two units cannot be described independently, merge them.

2. **Identify owned data, state, and effects.** Determine the representations, invariants, computations, and lower-level effects that the partition encapsulates, from local working buffers to transactional state or external I/O. A partition boundary that owns no meaningful representation, invariant, or effect does not earn its existence.

3. **Write client code first.** Test the boundary by writing realistic calling code before implementing internal functions. Verify that the call site is direct and hard to misuse. If calling code exposes defects of grain—such as clumsy orchestration, per-item hot-path chatter, or defensive copies—redesign the API before writing internals.

4. **Minimize the contract.** Strip away every non-essential component of the API ("when in doubt, leave it out"). Measure API size by conceptual weight rather than symbol count, minimizing ongoing cognitive cost for callers. On hot paths, keep machine data ownership explicit at the boundary—using interfaces such as batch or slice operations, caller-owned exclusive mutable buffers or arenas, or opaque typed handles over contiguous storage ([performance: localize work (structure)](../performance/README.md#localize-work-structure))—so callers do not pay hidden allocations or copies.

5. **Purge reverse dependencies.** Keep module and package dependencies strictly acyclic. Ensure lower-level partitions contain no vocabulary, workflows, outer-layer effects, or assumptions from higher-level callers so every lower partition remains freestanding and usable in isolation.

6. **Contain effects, state, and failures.** Confine lower-level effects and mutable state inside the partition so callers see a computation-based API or the narrowest domain effect required. Recover internally from failures that the partition can own, represent expected branching outcomes as normal return data, and declare only the operational errors that callers must confront (see [error handling](../quality/err.md)). Do not allow internal implementation mechanics, lower-level state hazards, or unexpected error types to leak across the API boundary.

7. **Strip unused internal scope.** Remove all code within the partition not transitively used to satisfy the API. Applying [subtractive design](../../rm/README.md) internally ensures the partition contains only the exact code required for its capability.

8. **Test by variation and change.** Modify an internal data representation or algorithmic detail to confirm that the API holds without breaking callers. Verify that the partition can be fully tested (as an integration test) using only its own public interface and local inputs.

## Heuristics

To supplement the method above, the heuristics below offer representative, non-exhaustive rules of thumb for evaluating boundaries and guiding code changes during design and maintenance:

- **One canonical path:** An API must provide one canonical public path for each distinct caller intent. Offering multiple overlapping entry points for the same intent degrades ergonomics and conceals correctness defects. When caller intents diverge, provide separate operations rather than overloading one interface. This rule governs the public contract, not internal execution: a partition may still dispatch to specialized internal fast paths for dominant data shapes behind that single canonical API ([performance: specialize work (structure)](../performance/README.md#specialize-work-structure)), provided every internal path preserves identical semantics.

- **Reject central planning:** Prevent functions and data structures from taking on massive scope to coordinate other parts of the system. Coordinating code must not accumulate the domain knowledge of its dependencies; keep units focused on their own discrete transformations.

- **Prevent leaky abstractions:** Pushing internal decisions outward leaks implementation mechanics and internal state across the boundary. When an interface forces callers to inspect internal storage layouts, handle intermediate states, or orchestrate fine-grained sequencing, pull the computation inward to where the data lives—or expose narrow interfaces such as opaque typed handles, borrowed views, or batch operations so callers can work with the data directly without coupling to its internal representation.

- **Avoid uninformed usage:** An API must not expect usage that the caller lacks the data to specify correctly. When an interface requires callers to supply inputs, make decisions, or coordinate steps that they lack the data to resolve, callers are forced to guess and correctness defects are inevitable. If a caller cannot legitimately determine how to use an API from its own context, the partition must govern that behaviour internally.

- **Experiment with splitting and merging:** Good partition boundaries rarely appear on the first attempt. Experiment by dividing and combining code along different domain axes until clean boundaries and good partition design emerge. Merge units that share tight invariants; split units whose reasons to change diverge.

- **Refactored code needs redesigned APIs:** Refactoring is not merely moving lines of code between files. When internal implementation changes, re-evaluate what the partition contains and what its API exposes. Preserving an outdated API over restructured internals fossilizes old assumptions.
