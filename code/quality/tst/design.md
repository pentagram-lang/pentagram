# Test design

Within [test](README.md), writing tests is a code design task just as consequential as designing the implementation itself. Sound test design combines objective execution properties, clear test code and assertions, disciplined design judgement, explicit prohibitions, and continuous performance discipline.

## Objective test properties

Every automated test must satisfy four objective properties (manual companion tests targeting host or non-hermetic boundaries follow [test techniques: manual testing](techniques.md#manual-testing)):

- **Falsifiable:** A test must reliably fail when the contract or invariant it guards is broken. Tests that check tautologies, mirror implementation internals without asserting external meaning, or pass when the underlying feature fails provide false confidence while consuming maintenance and compute budgets.

- **Hermetic:** A test must completely own its execution environment and state. It must not depend on ambient environment variables, shared filesystem paths, external network services, global mutable state, or the execution order of other tests.

- **Deterministic:** Given the same inputs, seed, and a healthy execution environment, a test must produce the identical outcome on every run. It must not depend on unseeded randomness, wall-clock timing races, or uncontrolled thread scheduling. Today, tests that intentionally use pseudorandom generation—such as property-based, model-based, or simulation tests—must use an explicit fixed or configurable seed recorded on failure rather than unseeded randomness. In the target CI architecture, `post-merge` runners will automatically derive default pseudorandom seeds from the source revision (so re-runs on the same revision remain strictly deterministic while new revisions explore new cases), and unhealthy execution environments will be isolated through run-level [test flakes: infrastructure failure escape hatches](flakes.md#infrastructure-failure-escape-hatches).

- **Reproducible:** When a test fails—including during seeded property generation, fuzzing, or simulation—it must report the exact seed, input artifact, or schedule trace needed to replay that identical failure immediately in the local `dev loop` (even after the working copy or source revision changes).

## Test code and assertions

How a test is written determines how effectively it catches and explains defects:

- **Assert whole, exact composite values in concrete-expectation tests:** Whenever a test verifies a known concrete outcome—for example, example-based unit, integration, system, or snapshot tests—assert equality against the complete expected composite value rather than isolated fields or loose predicates (such as checking only that a status succeeded or that an ID is non-zero). Use language features that provide structural equality on composed data structures (such as derived equality traits or value-equality records) so nested structures compare in a single assertion, and make generated values such as unique IDs, counters, and timestamps deterministic in tests so they appear verbatim in the expected value. When constructing large composite expectations, write the test initially with dummy expected data, run a characterization pass to observe the exact full output, and—after verifying that the output is genuinely correct—use it as the expected value or snapshot. Because a deterministic concrete-expectation test has only one valid expectation, write its assertion code in straight-line form—free of nested conditionals, branching, or error recovery—so any deviation across any field fails immediately. Relational and universal techniques—such as [property-based testing](techniques.md#property-based-testing), [metamorphic testing](techniques.md#metamorphic-testing), [differential testing](techniques.md#differential-testing), and [fuzz testing](techniques.md#fuzz-testing)—intentionally assert mathematical laws, structural invariants, or cross-implementation agreement rather than a single hardcoded composite value, while still keeping their assertion logic direct and free of error-hiding branches.

- **Provide self-contained failure feedback:** When a test fails, its initial failure output should make the defect clear—or provide enough information to construct a minimal reproduction directly from that output—without requiring a contributor to add temporary instrumentation or re-run under a debugger to see what went wrong. Whole-value equality diffs and clear input reporting support this directly.

- **Factor test code as functional transformations:** Test code is first-class repository code and must follow [functional programming](../../style/fn.md). Factor repetitive setup, execution, and comparison mechanics into clean, composable functions over explicit test data so that each individual test expresses only the essential inputs, transformation, and expected output that make that test meaningful. Make sure that factoring cooperates with the test infrastructure rather than degrading failure attribution: when extracting assertion helpers or structuring case-based tests, use the language's caller-tracking or parameterized-test mechanisms (or return values to assert at the top level) so that independent failures are reported clearly and point directly to the specific failing test case rather than an internal helper line.

- **Let test code and data stand without narrative comments:** Tests must not rely on inline comments for subjective narration of setup steps or assertions. The machine executes only the code and data, not the comments; when tests are properly factored with clear names and explicit data, their meaning is immediately legible without commentary.

## Design judgement

Satisfying these design rules makes an individual test sound and usable, but does not by itself make the test worth keeping in the repository. Every test carries a concrete authoring, maintenance, and runtime execution cost, and that runtime cost is multiplied by how often the test runs. Contributors must exercise strict design judgement across three decisions:

1. **What to test:** Target the actual fault lines of the system—core invariants, boundary conditions, state transitions, and regressions codified from discovered defects. Apply [subtractive design](../../../rm/README.md) to avoid testing claims whose invariants are already enforced by [type](../type.md) design or broader checks.

2. **How to test:** Select the testing technique and isolation boundary that establish the claim with the least complexity and lowest runtime overhead.

3. **When the test runs:** Assign the test to the lifecycle stage whose execution frequency matches the test's cost and signal—including whether the test needs to run more than once at all:

   - **Run-once tests (`.tmp/`):** When a test is needed to establish a one-time claim—such as verifying a migration, proving an algorithmic equivalence during a refactor, or confirming a broad removal—but does not need to be re-run on future changes, write it as an uncommitted run-once test in `.tmp/`. Run-once tests provide immediate verification evidence with zero ongoing maintenance or CI execution cost.

   - **Committed tests (permanent-for-now):** Committing a test into the repository means accepting its recurring execution and maintenance cost across future changes. Treat committed tests as **permanent-for-now**, not sacred: as the codebase evolves, invariants shift into the type system, or better tests supersede older ones, it is always valid to re-evaluate committed tests and change or remove them.

Place committed automated tests beside their `<stem>.<subj_ext>` subject, matching [partitioning: scales](../../style/part.md#scales) and enforced mechanically by [lint: repository policy](../lint.md#repository-policy): use `<stem>_test.<lang_ext>` shadow test files for Rust and Python implementation tests (for example, `shell_test.rs` beside `shell.rs` and `cli_test.py` beside `cli.py`), and `<stem>.test.penta` companion files for `.penta` core language tests (for example, `core/math.test.penta` beside `core/math.penta`; see [core](../../../core/README.md)). Place manual code tests—alongside documentation and environment tests—in `<stem>.test.md` companions as governed by [test techniques: manual testing](techniques.md#manual-testing). Run committed automated suites through the [command plane](../../../zero/README.md): `0 check test` for `.penta` language tests, `0 check btest` for Rust bootstrap tests, `0 check ztest` for `zero/` Python tests, and `0 check ptest` for `proj/` Python tests.

Storage, filesystem, database, watcher, and subprocess boundaries require matching the isolated test substrate to the boundary actually under test across recursive partition layers (see [partitioning: principles](../../style/part.md#principles)):

- **Disk reads vs disk writes:** Deterministic read-only access to immutable fixtures is valid across test scopes when fast. Physical disk writes in automated tests couple runs to host storage latency and shared host state and are almost always wrong unless host filesystem persistence itself is the contract under test and meets performance budgets.

- **Match the substrate to the boundary under test:** Structure code over computations on explicit data and narrow domain effect primitives so unit tests exercise computations directly or substitute minimal domain-primitive doubles rather than building elaborate fake operating systems or virtual filesystems. When an embedded engine natively provides an in-memory mode behind the same API, run real queries and state transitions directly in memory. When an actual filesystem, CLI, watcher, or external-tool contract is under test, run the real integration against an isolated, RAM-backed `tmpfs` directory, spawning real subprocesses only for actual OS or external-tool contracts and scrubbing ambient host environment variables and operator-level configuration (for example, global version-control configuration) so host settings cannot leak into the run.

- **Keep boundary failure and path tests hermetic under parallelism:** Inject OS-error seams (such as raising a permission error from a small I/O boundary primitive) instead of mutating filesystem permissions with `chmod 0o000`, which breaks under root or container privileges and complicates cleanup, unless OS permission semantics themselves are under test. When testing path-traversal rejection, symlink escapes, or outside-root boundaries, colocate both the subject workspace and any outside-root fixture inside one unique per-test temporary container directory rather than writing to a fixed path in a shared temporary root (such as `/dev/shm`) where parallel tests race.

The total value and total cost of the repository's test suite are the sum of these individual judgements. Poor judgement compounds rapidly: it produces an expensive test suite that checks very little of value while running so slowly and breaking so brittlely that contributors cannot make changes with meaningful velocity.

## Unacceptable test practices

The following practices are forbidden in committed tests because they corrupt production design, hide concurrency or timing defects, or degrade suite performance:

- **Source-code text audits:** Committed tests must not scan implementation source files for tokens, strings, or regular-expression patterns as a substitute for testing behaviour (though uncommitted run-once scripts in `.tmp/`, as described in [subtractive design: verify removals](../../../rm/README.md#verify-removals), remain useful for verifying broad removals during refactoring).

- **Testing dead code used only by tests:** Implementation code that has no production callers must not be kept alive solely because a test exercises it. Apply [subtractive design](../../../rm/README.md) and delete both the dead implementation code and its tests.

- **Weakening strong types for testing:** Never loosen type invariants, widen field visibility, make required fields optional, or replace [type](../type.md)-safe representations with raw primitives to simplify test construction.

- **Compromising API design for tests:** Do not distort module boundaries, export private internals, or pollute production function signatures with test-only parameters to accommodate a test. If a boundary is genuinely awkward to test, repair the data and function design using [functional programming](../../style/fn.md) and [partitioning](../../style/part.md) so the real interface is clean for all callers.

- **Forced test serialization:** Never serialize test execution (such as with serial-execution attributes, global mutexes, or single-threaded runner flags) to work around shared state or threading bugs. Fix the underlying isolation or concurrency defect so tests run safely in parallel.

- **Global mutable test observation state:** Do not record or inspect test observations through global mutable state or non-thread-safe statics. Pass explicit, locally owned state or thread-safe isolated handles into the unit under test.

- **Debug prints:** Do not leave debug print statements or noisy standard-output dumps in committed tests; keep test output clean so failure diagnostics stand out immediately.

- **Real operating-system sleeps:** Never use wall-clock OS sleeps to wait for asynchronous work or background threads. Sleeps waste time on every run and cause timing flakes under load; use explicit synchronization primitives, deterministic channels, or simulated clocks instead.

- **In-test retries:** Never wrap test assertions or operations in retry loops to mask intermittent failures.

- **Ignored tests:** Do not commit disabled or ignored tests, which rot silently without providing verification. When codifying a known, unfixed defect is genuinely valuable to test, use an explicit expected-failure (`xfail`) test that continues to compile and execute on every run and fails the suite the moment the outcome unexpectedly changes.

## Test performance and codebase scaling

Because the test suite executes continuously across every contributor iteration and CI pipeline, managing test cost is a performance problem. Every principle in [performance](../../performance/README.md)—the evolutionary spiral of design, observe, and tune, along with [performance: disciplines of work](../../performance/README.md#disciplines-of-work)—applies directly to the test suite itself.

Test performance operates at a structural disadvantage compared to the performance of the main software:

- **Main software executes finite task paths.** Regular execution traverses only the specific code paths required for a single task and input. Even in a large codebase, this can be designed to run a small fraction of the system and complete quickly.

- **Tests must traverse the entire codebase.** To maintain coverage, the test suite must exercise every subsystem, every feature, every invariant, and every error path across the whole repository. There is no way to skip coverage across the codebase without leaving defects unguarded.

As a software project grows towards its peak codebase size—which software design and [subtractive design](../../../rm/README.md) must keep bounded rather than growing without limit, even as active development continues—the total work required of the test suite scales with the entire codebase. Consequently, test costs must be acceptable both while the project is ramping up and once it reaches peak size. Scaling up with zero or negative headroom on test performance is fatal: a suite that barely meets latency budgets when the codebase is small will grind development to a halt long before the project reaches maturity.

To defend that headroom, test performance must be productionized immediately rather than deferred:

- **Skip unchanged work through content-hashed dependency invalidation:** Where tests are first-class language units (as in Pentagram `.penta` files), track each test's transitive dependency closure by content hash so incremental runs re-execute only tests whose transitive dependencies changed and promote cached results for unaffected tests.

- **Match runner parallelism to invocation scale:** Adaptive runner parallelism avoids paying multi-process startup overhead on small or targeted runs while preserving full-core throughput on large suites. Execute targeted `dev loop` invocations (for example, single-file, keyword-filtered, or small watch-mode runs) in-process so they stay within the **100 ms** feedback budget, and reserve bounded worker-pool parallelism for full-suite runs large enough that parallel execution outweighs process-spawn cost.

- **In the `dev loop`:** Because running tests forms the core of the `dev loop`, local runs of targeted subject-matter tests must not break contributor flow, targeting completion within **100 ms**. Individual local test invocations must measure and surface execution durations so contributors immediately see when a test they write or modify is slow.

- **In CI (`pre-merge` and `post-merge`):** Automated pipelines must record per-test start and end timestamps alongside per-run system resource-utilization time series (CPU core saturation, memory footprint, and I/O throughput over time).

Tracking start and end timestamps identifies slow tests and reveals the exact set of tests active at any instant during a run. Correlating those active test intervals against the run's resource-utilization timeline is critical for right-sizing and allocating CI hardware, diagnosing scheduling stragglers, and fixing parallelism bugs where concurrent tests contend for machine resources.

Today, the bootstrap engine (`boot/`) already runs incremental `.penta` tests by content-hashed dependency invalidation, and the [command plane](../../../zero/README.md) provides `dev loop` step timings and filtered-versus-full Python parallelism; automated CI timestamp and resource-utilization telemetry remain target architecture not yet built in [Buildkite CI](../../../.buildkite/README.md) ([`ci-check.sh`](../../../.buildkite/ci-check.sh)).
