# Test

Within [quality](../README.md), this surface establishes Pentagram's testing standard for showing, with the highest practical certainty, that the codebase has no defects. Just as no single benchmark proves a program's real-world resource consumption, no finite suite of tests proves complete correctness—even formal checks verify an abstracted model that can drift from executed machine instructions. Calling every verification mechanism a **test** foregrounds its active process, concrete costs, and real blind spots.

Before reaching for runtime tests, check whether a claim belongs in [type](../type.md) design, where compile-time invariants hold universally across all inputs. For everything types and [lint](../lint.md) cannot settle alone, combine overlapping techniques across lifecycle stages so each test's signal justifies its cost. Well-factored tests act as executable examples and counterexamples at the boundaries of the governed model ([models: construct a working model](../../../doc/meaning/models.md#construct-a-working-model)) while remaining evidence of conformance rather than a second semantic authority ([claims: relate evidence without confusing it for authority](../../../doc/meaning/claims.md#relate-evidence-without-confusing-it-for-authority)).

The test-design standards and placement conventions here govern repository code today, whereas automatic source-revision seeding, CI resource telemetry, and automated flake enforcement define Pentagram's target test infrastructure. Today, [Buildkite CI](../../../.buildkite/README.md) ([`pipeline.yml`](../../../.buildkite/pipeline.yml)) runs `0 check` as the single automated gate, and contributors run local suites through the [command plane](../../../zero/README.md).

## Design

[Test design](design.md) governs everyday test authoring: objective test properties, straight-line whole-value assertions, functional factoring without narrative comments, design judgement, substrate matching, unacceptable practices, and test performance scaling. Read it before writing or changing tests.

## Techniques

[Test techniques](techniques.md) organizes verification across lifecycle stages and three combinable axes—isolation scope, input and expectation design, and substrate, in-band, formal, and meta methods—alongside manual `.test.md` code companions. Consult it when choosing how to verify a boundary or writing a manual code test.

## Flakes

[Test flakes](flakes.md) defines how contributors handle and resolve non-determinism in the `dev loop` and `pre-merge`, together with Pentagram's target CI flake-detection database, `pre-merge` enforcement, and `inconclusive` infrastructure escape hatches. Consult it when diagnosing a flake or building CI test infrastructure.
