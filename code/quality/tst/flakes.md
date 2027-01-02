# Test flakes

Within [test](README.md), even with strict standards for hermetic and deterministic design, flawed tests will occasionally pass `pre-merge` checks and merge to `main`. Allowing flaky tests to linger on `main` destroys determinism: contributors habituate to re-running failed builds, real regressions are dismissed as noise, and development velocity collapses.

At the same time, flake enforcement must not confound true test non-determinism with changing source code on development branches or with underlying infrastructure outages. Development branches undergo constant history rewrites (rebases, squashes, splits, and amends), branch forks and joins, and legitimate work-in-progress failures, whereas `main` has a linear, immutable history. The target CI architecture therefore records all `pre-merge` and `post-merge` runs for heuristic analysis, while using only `post-merge` runs on `main` to establish proven flakes.

The automated CI mechanisms specified below—the append-only test-result database, `post-merge` flake detection and retry-to-detect runs, hard `pre-merge` flake stops, mandatory renaming of recorded flaky tests, and run-level `inconclusive` escape hatches—are target standard architecture not yet built in this repository. Today, [Buildkite CI](../../../.buildkite/README.md) ([`ci-check.sh`](../../../.buildkite/ci-check.sh)) runs only `0 check`; contributors apply the active local rules in [flake handling in the dev loop and pre-merge](#flake-handling-in-the-dev-loop-and-pre-merge) and [flake resolution](#flake-resolution) immediately whenever non-determinism appears, reproducing and fixing branch root causes on-branch and tracking or escalating unrelated flakes through project state or issue tracking.

## Test result database

In the target CI architecture, all `pre-merge` and `post-merge` test runs record their observations in a bounded, append-only database keyed by source revision and the fully-qualified name of each test, alongside each test's start and end timestamps and the run's resource-utilization time series. Two signals are derived from this history:

- **Definitive flaky test set (`post-merge` only):** From the append-only history of non-`inconclusive` `post-merge` runs on `main` (see [infrastructure failure escape hatches](#infrastructure-failure-escape-hatches)), any test still present in the repository whose recorded outcomes both pass and fail on the same `main` source revision belongs to the **flaky test set**. Bounded truncation of older database records is suspended whenever the flaky test set is non-empty, ensuring that flake evidence cannot age out before the flake is resolved.

- **Per-test error rates (`pre-merge` and `post-merge`):** Across all `pre-merge` and `post-merge` runs, the database computes per-test failure rates to provide a broader heuristic picture of test health. A high error rate surfaces unproven flakiness (such as seed-dependent or environment-sensitive failures that did not flip on a single `main` revision) as well as high susceptibility to churn (brittle tests that repeatedly break during normal branch development and warrant redesign or removal).

## Post-merge detection and pre-merge enforcement

In this target architecture, automated flake detection and enforcement anchor on `main` and gate future merges:

- **Automatic retry-to-detect and re-runs in `post-merge`:** In addition to heavier `post-merge`-only checks, `post-merge` always runs all `pre-merge` tests on `main` for linear-history and flake verification. `post-merge` runs use the source revision as the default pseudorandom seed, ensuring that tests with intentional randomness execute the exact same cases on every run of that revision while still varying across new commits. When a test fails during a `post-merge` run, the runner retries that test automatically on the exact same source revision and seed. This retry is never used to turn a red build green; its sole purpose is to detect whether the test outcome flips. In addition, `post-merge` tests on `main` can be re-run manually or on a schedule, appending further observations for that revision to the database.

- **Timeout flakes:** Per-test time limits exist both to catch wedges and to enforce test performance goals. Every test must maintain substantial headroom below its time limit so that normal execution variance never triggers a timeout. If a test flips between passing and exceeding its per-test time limit on the same `main` revision, that is a legitimate test flake.

- **Hard `pre-merge` stop:** While the flaky test set is non-empty, no `pre-merge` check will pass if any test in that set exists in the branch under test (or, if blocking all unrelated changes proves too onerous at scale, rules may scope the `pre-merge` block to changes related to the fully-qualified names of the flaky tests). Unblocking `pre-merge` requires [flake resolution](#flake-resolution).

## Flake handling in the dev loop and pre-merge

While working on a branch, contributors run targeted subject-matter tests manually in the `dev loop` and run the full suite automatically in `pre-merge`. Neither stage retries failing tests automatically—both because unmerged branches undergo constant history rewrites, forks, and joins, and because automatic retries on a branch would mask newly introduced flakes right when they should be caught.

When a test fails in the `dev loop` or `pre-merge` and then passes on a manual re-run without a relevant code change, never dismiss the failure because the re-run turned green:

- **If the branch introduced the flake:** Apply [flake resolution](#flake-resolution) directly on the branch before merging.

- **If the flake appears unrelated to the branch (or its origin is unclear):** Today, verify whether the test fails on `main` or under repeated local runs; if it is unrelated to the branch, record and escalate the flake through project state or issue tracking rather than silently absorbing random failures across separate branches, and if it is introduced or exposed by the branch, resolve it before merging. Once the target CI flake infrastructure exists, contributors will validate and escalate an unrelated flake by re-running that specific test repeatedly in `post-merge` on `main`: if the test flips on `main`, it will enter the flaky test set automatically—making the flake visible to all contributors and blocking `pre-merge` to coordinate [flake resolution](#flake-resolution)—whereas if it holds steady on `main`, contributors treat the non-determinism as introduced or exposed by the branch and resolve it before merging.

## Flake resolution

Whether a flake is caught in the `dev loop`, spotted during `pre-merge`, or proven in `post-merge` on `main`, resolving it involves four independent considerations:

- **Evaluate whether the test is worth keeping:** A flaky test may not be worth maintaining at all, or may not be worth keeping in its current form. Apply [test design: design judgement](design.md#design-judgement) and [subtractive design](../../../rm/README.md): if the test's value does not justify its cost, or if a simpler, higher-signal check can replace it, delete or simplify the test.

- **Investigate suspected implementation non-determinism:** Independently of whether the test is kept, simplified, or deleted, sufficient suspicion of implementation non-determinism—such as a concurrency race, unseeded randomness, or ordering bug in production code—triggers a root-cause investigation and fix within the practical limits of the subject matter and available resources (as established in [contributing: acceptance criteria](../../../CONTRIBUTING.md#acceptance-criteria)).

- **Fix poorly written test code:** A flake can also stem from poorly written test code, such as violated hermeticity, timing assumptions, or shared mutable state. When the test is kept, fix the defect in the test. Even when the individual test is deleted or simplified, investigate and fix the defect if suspicion points to shared test helpers, fixtures, or harness code that other tests rely on.

- **Rename any kept test after a flake fix (target CI rule):** Once the append-only [test result database](#test-result-database) exists, it has no mechanism to mark a recorded test name as "un-flaked", so any previously recorded flaky test that is kept—**even when the fix is purely in the implementation code or shared test helpers and the test body itself is unchanged**—must be **renamed** to enter the suite under a clean identity. Until that database is built, renaming a kept test after fixing a flake is not required.

## Infrastructure failure escape hatches

Most infrastructure failures—such as a runner losing network connectivity during setup or crashing entirely—leave the entire test run incomplete. However, localized or transient infrastructure failures can break specific tests during a run and recover for a retry, making healthy tests appear to flake on that source revision.

To prevent infrastructure faults from poisoning the flaky test set without ever allowing a broken run to pass as green, the target CI system provides two run-level escape hatches that classify an entire test run as `inconclusive` (matching the outcome model in [criteria: weigh adequate evidence](../criteria.md#weigh-adequate-evidence)):

- **Audited post-hoc run override:** An operator or contributor can append an audited override record that reclassifies a completed test run as `inconclusive` when investigation confirms an underlying infrastructure failure. Because the flaky test set is computed only over non-`inconclusive` runs, excluding the overridden run removes a test from the flaky test set unless other valid runs independently establish that the test flaked.

- **Programmatic run cancellation:** When a test interacts with a legitimate external or host test dependency—such as a test object store service, kernel subsystem, or hardware device—and detects that the dependency itself is unavailable or unhealthy, the test can programmatically cancel the entire test run and record the run as `inconclusive`. This prevents an infrastructure outage from being recorded as an owned test failure or flake while refusing to silently skip the test.
