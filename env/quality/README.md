# Quality

Within [environment engineering](../README.md), environment quality judges whether the complete environment is clearly correct for its intended use—producing or preserving every desirable effect, avoiding every important undesirable effect, and satisfying every applicable requirement for the participants and situations in scope.

This is a combined judgement. Documentation can be accurate and code can satisfy its contract while their interaction still causes confusion, unsafe action, or a misleading result. [Documentation quality](../../doc/quality/README.md) judges the documentation as written, and [code quality](../../code/quality/README.md) judges the code and implementation tests. Environment quality judges what the combination causes participants to understand, do, and observe, including results that actual execution permits or produces.

Environment quality follows [environment theory](../theory.md) and the [manifesto's aims](../../manifesto.md). Each quality judgement names the subject, intent, conditions, and evidence that support it. Intent need not appear on the environment surface itself: [intent](../intent.md) states when to record it, and a review handoff may supply it through an accessible source, whereas private conversation and author memory cannot supply missing meaning.

## Criteria

[Criteria](criteria.md) explains risk, causal reach, evidence, and pass, fail, or inconclusive judgements.

## Test

[Test](tst.md) explains environment-test contracts, agent encounters, and the limits of their assertions.

## Review

[Review](review/README.md) defines independent inspection, findings, evaluation, repair, and re-review for the environment.
