# Test techniques

Within [test](README.md), high confidence comes from combining distinct verification techniques whose strengths overlap across lifecycle stages, reserving manual companions for boundaries that automation cannot practically cover.

## Testing lifecycle and combinable axes

Just as [performance: modes of measurement](../../performance/README.md#modes-of-measurement) defines four canonical lifecycle stages, Pentagram's target testing lifecycle distributes tests across the same four stages according to their execution cost and feedback role:

- **`dev loop`:** Local runs of targeted subject-matter tests while editing code. Unlike heavy performance profiling where contributors expect to spend extra time, tests form the core of the `dev loop` and must not break cognitive flow, targeting completion within **100 ms**.

- **`pre-merge`:** Fast, noise-free, deterministic verification gates that block regressions and banned flaky tests before changes land on `main`.

- **`post-merge`:** Asynchronous verification pipelines on `main` that always run all `pre-merge` tests (for linear-history verification and flake detection) alongside compute-intensive exploration, deep simulations, and sanitizers.

- **`field`:** Production diagnostics, in-band invariant assertions on opted-in or canary builds, and failure reproduction harnesses fed by real-world workloads.

Within these stages, testing techniques are not mutually exclusive silos. They sit on three orthogonal axes that contributors can combine:

1. **Isolation scope:** How much of the system runs together (`unit`, `integration`, `system`).

2. **Input and expectation design:** How test cases are chosen and how expected outputs are verified (`input partitioning`, `snapshot`, `property-based`, `exhaustive small-scope`, `metamorphic`, `model-based`, `differential`, `fuzz`).

3. **Execution substrate, in-band checks, formal, and meta verification:** How the underlying runtime or machine model is controlled, instrumented, or analyzed (`deterministic simulation`, `internal invariant assertions`, `dynamic sanitizer`, `formal verification`, `mutation`).

For example, a contributor might combine an `integration` scope with `property-based` input generation and `internal invariant assertions`, or combine a `system` scope with `snapshot` expectations. Each technique below defines its target, strengths, weaknesses, and ideal lifecycle stages.

## Isolation scope techniques

### Unit testing

- **Target:** Unit testing verifies an individual function or internal unit in isolation. When code follows [functional programming](../../style/fn.md), computations over explicit data are already isolated from effects; any remaining external dependencies are replaced with narrow domain-primitive doubles so only the unit under test can cause a failure.

- **Strengths:** Unit tests execute at in-memory speed, require minimal setup, and provide immediate, unambiguous attribution when an assertion fails. They make boundary cases and local data transformations straightforward to exercise.

- **Weaknesses:** Because collaborators are mocked or absent, unit tests cannot verify that separate units or modules agree on their shared contracts, and tests coupled too tightly to private helper structure can create maintenance friction during refactoring.

- **Ideal stages:** Unit tests are the foundation of the `dev loop` and `pre-merge` gates.

### Integration testing

- **Target:** Integration testing exercises a single partition strictly through its external public API, or composes two or more partitions across recursive layer boundaries to verify their combined behaviour. Boundaries outside the scope under test remain isolated behind the substrate that matches each contract—minimal domain-primitive doubles, real in-memory engines, or isolated RAM-backed `tmpfs` directories and environment-scrubbed subprocesses when filesystem or external-tool integration is part of the partition contract ([test design: design judgement](design.md#design-judgement)).

- **Strengths:** Integration tests catch interface mismatches, broken assumptions across boundaries, and composition bugs that isolated unit tests miss. Because they interact with modules as an external caller does, writing an integration test serves as an immediate local test of public API design, revealing whether interfaces compose ergonomically or force awkward plumbing on callers.

- **Weaknesses:** Integration tests carry higher setup and runtime cost than unit tests, and a failure requires narrowing down which step in the composed chain broke the contract.

- **Ideal stages:** Integration tests belong in the `dev loop` and `pre-merge` gates.

### System testing

- **Target:** System testing drives the complete system from full external inputs to full external outputs with no code-level mocks (using only system-level mocks when necessary).

- **Strengths:** System tests verify exact external expectations end-to-end. Because they couple exclusively to the public external surface, they survive all forms of internal refactoring without requiring test rewrites.

- **Weaknesses:** Full-pipeline execution is significantly more expensive in CPU, memory, and I/O than in-memory tests, and failures provide coarse attribution that must be traced back through the pipeline.

- **Ideal stages:** Focused system tests run in the `dev loop` and `pre-merge`, large or resource-heavy end-to-end corpora run in `post-merge`, and—because only external interfaces are used—system tests also fit `field` verification against deployed builds.

## Input and expectation techniques

### Input partitioning

- **Target:** Input partitioning divides an input domain into equivalence classes where behaviour should be uniform, testing representative interior values, exact boundary values between classes (`0`, `1`, `-1`, empty, single-element, capacity limits), and covering combinations of parameters (chosen directly, generated as combinatorial covering arrays, or used to stratify generators).

- **Strengths:** Partitioning maximizes defect detection per test case with minimal runtime cost, directly targeting the off-by-one, boundary, and parameter-interaction errors where logic most frequently fails.

- **Weaknesses:** Input partitioning relies on the partition model matching the implementation's actual control flow; if an unexpected branch or hidden state interaction splits an assumed equivalence class so that behaviour inside the class is not uniform, testing only representative values from each partition can miss it.

- **Ideal stages:** Input partitioning belongs in the `dev loop` and `pre-merge` gates as the primary discipline for structuring test cases.

### Snapshot testing

- **Target:** Snapshot testing compares complete, complex structured outputs—such as abstract syntax trees, intermediate representations, formatted source code, or compiler diagnostics—against recorded reference snapshots.

- **Strengths:** Snapshot tests capture rich structural output in full detail without requiring hundreds of brittle, hand-written field assertions, making unexpected changes across complex outputs immediately visible in diffs.

- **Weaknesses:** Snapshots can be large and reading their diffs can be difficult—a problem multiplied when many snapshots change at the same time.

- **Ideal stages:** Snapshot tests are well suited for the `dev loop` and `pre-merge` gates.

### Property-based testing

- **Target:** Property-based testing asserts universal invariants—such as round-trip invertibility, idempotence, algebraic laws, or structural preservation—across structured inputs generated randomly from a seeded distribution.

- **Strengths:** Property-based tests explore input combinations that contributors rarely think to write by hand, uncovering edge cases across wide input spaces while keeping test code concise.

- **Weaknesses:** Writing effective generators that produce valid, well-distributed domain inputs requires nontrivial design effort, and randomized exploration can consume substantial compute time with diminishing value as iteration counts grow.

- **Ideal stages:** Bounded, fast seed runs fit the `dev loop` and `pre-merge`, while high-iteration exploration runs belong in `post-merge`.

### Exhaustive small-scope testing

- **Target:** Exhaustive small-scope testing deterministically enumerates and tests every possible valid input up to a small structural size bound—such as all expression trees up to depth three, all small control-flow graphs, or all bit-width boundary combinations.

- **Strengths:** Because most defects that do not depend on scale already manifest on small inputs, exhaustive small-scope testing provides complete certainty within that bound, requires no randomness, and never flakes.

- **Weaknesses:** Combinatorial explosion limits enumeration to very small bounds, leaving scale-dependent bugs and deep structural interactions unexamined.

- **Ideal stages:** Small, fast bounds run in the `dev loop` and `pre-merge`, while larger enumeration bounds run in `post-merge`.

### Metamorphic testing

- **Target:** Metamorphic testing verifies systems where computing the exact expected output for an arbitrary complex input is impractical, by applying a known domain transformation to an input (such as renaming local variables, permuting independent declarations, or inserting dead code) and asserting the known mathematical relationship between the original and transformed outputs.

- **Strengths:** Metamorphic testing enables automated verification of complex pipelines like compiler optimizations and type inference across vast corpora of programs without needing precalculated expected outputs for each input.

- **Weaknesses:** Metamorphic testing checks only the relative consistency required by the chosen transformation relation; a defect that affects both the original and transformed inputs identically will go undetected.

- **Ideal stages:** Lightweight metamorphic checks fit `pre-merge`, while large-scale metamorphic campaigns across generated corpora belong in `post-merge`.

### Model-based stateful testing

- **Target:** Model-based stateful testing generates coherent sequences of operations against a stateful system and compares the real implementation's state transitions and return values after every step against a simplified, trusted reference state machine.

- **Strengths:** Stateful sequences uncover deep bugs caused by temporal ordering, resource lifecycle transitions, cache invalidation, and interleaved mutation that single-call input-output tests cannot reach.

- **Weaknesses:** Authors must build and maintain a second, simplified model of the stateful contract, and long action sequences can be expensive to execute and debug.

- **Ideal stages:** Short, deterministic action sequences fit the `dev loop` and `pre-merge`, while deep randomized sequence exploration belongs in `post-merge`.

### Differential testing

- **Target:** Differential testing feeds identical inputs into two or more implementations of the same contract—such as a bootstrap compiler and a self-hosted compiler, an unoptimized reference implementation and an optimized fast path, or a previous version and a candidate change—and asserts that their observable outputs agree.

- **Strengths:** Differential testing uses one implementation to check another across arbitrarily complex inputs without manual expectation writing, catching subtle semantic divergences immediately.

- **Weaknesses:** Maintaining multiple implementations carries architectural cost, and implementations can occasionally share the same misunderstanding of the specification.

- **Ideal stages:** Targeted differential checks run in the `dev loop` and `pre-merge`, while massive differential campaigns over generated or real-world corpora run in `post-merge`.

### Fuzz testing

- **Target:** Fuzz testing feeds mutated or generated inputs into a target entry point—using instrumented coverage guidance to observe which branches and state transitions each input reaches, and retaining inputs that discover new execution paths for further mutation—to uncover panics, crashes, memory safety violations, infinite loops, and pathological resource spikes. Raw byte fuzzing targets boundary decoders, lexers, and parsers, while domain-guided (structure-aware or grammar-guided) fuzzing mutates valid syntax trees or typed programs to penetrate deep compiler and runtime phases.

- **Strengths:** Coverage-guided mutation and domain-aware generators steer exploration directly towards unvisited branches rather than sampling blindly, relentlessly discovering dark corners of the state space that contributors overlook and producing concrete, reproducible counterexample inputs whenever a crash or assertion failure is found.

- **Weaknesses:** Fuzzing is an open-ended search that consumes substantial CPU time to reach deep paths, and without strong internal assertions or differential comparisons across implementations it primarily detects crashes and hangs rather than silent semantic miscomputations.

- **Ideal stages:** Continuous fuzzing campaigns belong in `post-merge` and on-demand in the `dev loop`.

## Substrate, in-band, formal, and meta techniques

### Deterministic simulation testing

- **Target:** Deterministic simulation testing replaces the nondeterministic operating environment beneath the code—clocks, timers, asynchronous I/O completions, network packet delivery, disk faults, and thread or atomic interleavings—with a deterministic, seed-controlled simulator or stateless model checker.

- **Strengths:** Simulation and schedule exploration systematically expose invalid dependencies on system timing, message ordering, partial I/O failure, and thread interleaving that normal mocks never model and that otherwise manifest only as rare, irreproducible production flakes.

- **Weaknesses:** Building and maintaining a faithful simulated substrate or instrumenting atomic schedules requires disciplined architectural boundaries, and exhaustive schedule exploration grows exponentially with concurrent operations.

- **Ideal stages:** Fixed-seed regressions and small schedule explorations run in the `dev loop` and `pre-merge`, while broad multi-seed simulation and fault-injection sweeps run in `post-merge`.

### Internal invariant assertions

- **Target:** Internal invariant assertions embed executable precondition, postcondition, and data-structure invariant checks directly inside implementation code so any violated internal invariant immediately terminates the failing isolation unit with diagnostic context (see [error handling: crashes](../err.md#crashes)). Never use internal invariant assertions to reject untrusted external inputs or expected operational failures; handle those at the boundary as domain data or declared operational errors ([error handling: data, errors, and crashes](../err.md#data-errors-and-crashes)).

- **Strengths:** Internal assertions act as a universal force multiplier across every other technique: when enabled, every unit test, system test, fuzz campaign, simulation, and canary run automatically verifies internal state consistency at intermediate steps rather than checking only final outputs.

- **Weaknesses:** Expensive invariant checks (such as validating full tree balance or graph acyclicity on every mutation) can degrade runtime performance and alter asymptotic complexity if left enabled unconditionally on hot production paths.

- **Ideal stages:** Cheap invariants run across all stages (`dev loop`, `pre-merge`, `post-merge`, and `field`), while expensive structural invariants are enabled in `dev loop`, `pre-merge`, and `post-merge` test builds.

### Dynamic sanitizer testing

- **Target:** Dynamic sanitizer testing executes existing test suites under compiler-instrumented runtimes or abstract machine interpreters (such as AddressSanitizer, ThreadSanitizer, UndefinedBehaviorSanitizer, and Miri) to check memory safety, pointer provenance, aliasing rules, uninitialized reads, arithmetic overflow, and data races at the instruction level.

- **Strengths:** Sanitizers and machine-model interpreters detect undefined behaviour and subtle memory or concurrency bugs the exact moment they occur, even when the corrupted operation happens to produce the expected high-level test output on a given machine.

- **Weaknesses:** Instrumented execution and abstract machine interpretation introduce severe memory overhead and runtime slowdowns ranging from two-fold to well over a hundred-fold.

- **Ideal stages:** Sanitizer and machine-model runs belong in `post-merge` pipelines and targeted `dev loop` checks when authoring low-level or `unsafe` code.

### Formal verification testing

- **Target:** Formal verification testing uses satisfiability modulo theories (SMT) solvers, symbolic execution engines, bounded model checkers, or theorem provers to mechanically test whether core algorithms, type-system rules, or memory invariants hold across all symbolic paths or mathematical states within a specification.

- **Strengths:** Formal verification tests examine every path within their verification boundary simultaneously, uncovering subtle corner cases in critical algorithms, reference-counting protocols, or compiler invariants that random sampling can miss.

- **Weaknesses:** Solver runtimes can explode unpredictably on complex arithmetic or unbounded loops, and whenever a formal model is written separately from the implementation rather than mechanically extracted from source code, translation drift can allow the formal test to pass while the actual code contains a bug.

- **Ideal stages:** Fast bounded symbolic checks can run in `pre-merge`, while heavy solver and model-checking tests belong in `post-merge` and specialized `dev loop` verification.

### Mutation testing

- **Target:** Mutation testing evaluates the quality of the test suite itself by systematically injecting small syntactic faults (mutants)—such as flipping relational operators, removing statements, or altering return values—into the implementation source code and verifying that at least one test fails for each mutant.

- **Strengths:** Mutation testing directly measures test falsifiability rather than mere line execution coverage, exposing dead code and weak tests that execute code paths without actually asserting their results.

- **Weaknesses:** Compiling and running the test suite across hundreds or thousands of generated code mutants is extremely compute-intensive, and equivalent mutants (syntactic changes that do not alter program semantics) require manual inspection to interpret.

- **Ideal stages:** Mutation testing belongs exclusively in `post-merge` analysis pipelines and targeted on-demand audits in the `dev loop`.

## Manual testing

When automated tests are unsuitable—such as for physical hardware or host boundaries, visual rendering judgement, or operational workflows that cannot be hermetically automated at reasonable cost—use manual tests specified in a `.test.md` companion file. When a human executes manual system steps to verify an actual execution outcome (for example, checking hardware behaviour or visual rendering), that execution is a manual code test, not a human-cognition study (contrast [environment tests](../../../env/quality/tst.md), which do not conduct human studies).

Manual code tests share the companion placement and contract format defined in [documentation test](../../../doc/quality/tst.md):

- **Companion placement:** Store the companion beside its code subject using `<stem>.test.md` (for example, `runner.test.md` beside `runner.rs`), as specified in [documentation test: store tests beside their subject](../../../doc/quality/tst.md#store-tests-beside-their-subject). Manual code tests, documentation tests, and [environment tests](../../../env/quality/tst.md) can coexist as sibling `##` sections in the same companion file, while automated implementation tests belong in `<stem>_test.<lang_ext>` shadow test files (or `<stem>.test.penta` companions for `.penta` core language tests; see [partitioning: scales](../../style/part.md#scales)).

- **Contract form:** Follow the exact `# Tests` heading, `## <Test name>` sections, `**Task**` instructions, and `**Assert**` list defined in [documentation test: write the test contract](../../../doc/quality/tst.md#write-the-test-contract). Each `##` section tests exactly one evidence boundary—a manual code test (observing actual system execution outcomes), a documentation test (attributing reader understanding or action to documentation), or an environment test (attributing participant understanding, action, and any system result to the complete environmental encounter)—and never mixes boundaries inside one test. State the concrete execution setup, inputs, and steps in `Task`, and state falsifiable, observable system outcomes in `Assert`.

- **Coverage and run planning:** Manual and subagent-driven companion trials consume substantial time, compute, and attention. Add a manual test only when automated tests cannot practically establish the claim, and plan runs selectively when changes to the subject or its operational risk require fresh evidence.

- **Independent execution and judgement:** Run the manual test in a fresh subagent context (or via a human when physical or host interaction requires it) against the current repository state. When using a subagent, give it the `Task` while hiding the `.test.md` companion and `Assert` list, and instruct it not to read `*.test.md`, active project state, or unstated provisional authoring, planning, or evaluation artifacts (including `.tmp/`), and not to run `0 proj`, unless those artifacts, active project state, or `0 proj` itself are an explicit part of the test task; even under that exception, keep the companion and `Assert` list hidden. Record execution provenance alongside the command outputs, artifacts, and observed system effects: the companion path, test name, `Task` and `Assert` snapshot, applied setup conditions, and—for subagent runs—the harness, exposed model and reasoning configuration, and any material limitations (stating when the harness does not expose a condition). Before judging assertions, confirm that every required isolation and task condition was followed; a run that violates a condition, or whose compliance cannot be established, is unusable and must be rerun. Mark each assertion `satisfied`, `failed`, or `inconclusive` from the recorded evidence—the test passes when every assertion is satisfied, fails when any fails, and is otherwise inconclusive—and mark a run `inconclusive` to rerun when an unhealthy substrate or harness fault prevents valid execution rather than recording it as a subject failure or silently skipping the test. Repair the source of any failure rather than adding hints merely to force a passing result. A test contract never authorizes destructive, privileged, credentialed, or external side effects without explicit authority or a safe fixture.
