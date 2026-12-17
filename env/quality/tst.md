# Test

[Quality](README.md) uses test to put an implemented `total-environment` into a realistic agent encounter and observe its effects. Environment-test assertions cover participant understanding or action and, when applicable, a result that actual system execution permits or produces.

Environment tests use the `.test.md` companion and `Tests`, `Task`, and `Assert` form owned by [documentation test: write the test contract](../../doc/quality/tst.md#write-the-test-contract). They have a different causal boundary and assertion scope. A documentation test attributes understanding or action to documentation. An environment test attributes understanding or action, and any asserted result, to the complete environmental encounter.

Environment testing does not conduct human studies. Existing evidence of human effects can still contribute to the quality judgement governed by [environment criteria](criteria.md).

## Use the shared companion

Store an environment test beside any subject file as [documentation test: store tests beside their subject](../../doc/quality/tst.md#store-tests-beside-their-subject) requires. Documentation tests, environment tests, and manual code tests ([code test: manual testing](../../code/quality/tst.md#manual-testing)) can coexist as sibling H2 tests in the same companion, including a companion for a code file. The file type does not determine the test kind.

Follow the exact [documentation test: write the test contract](../../doc/quality/tst.md#write-the-test-contract) schema. Each test has one evidence boundary. Its task and assertions determine whether it is a documentation test (attributable to documentation), an environment test (attributable to the complete environmental encounter), or a manual code test (observing execution when automated tests are unsuitable). A companion can contain all three kinds as sibling H2 tests, but one test does not combine their boundaries. Do not add a type field or another heading level.

## Design environment-test coverage

Test coverage identifies the intended effects that need evidence from an agent encounter. Intent supplies those effects and their applicable agent `participant`, `situation`, and `encounter-noise` conditions. Design supplies the causal hypothesis.

Environment tests consume authoring and maintenance effort, agent context, compute, and system work. These tests are not cheap executable unit tests to accumulate or run by default.

For each effect, identify the credible material ways it can diverge from intent and use that risk to choose evidentiary strength. Trace plausible causal paths from each affected environmental surface to the effects it can materially change and use that leverage to choose evidentiary breadth. Stop expanding the boundary when no further material effect can change through such a path.

Weigh the evidence an encounter could add against the evidence already available and the resources required to create, maintain, and run the test. Expand test coverage only where an encounter can add material evidence. The right coverage can be several tests, one test, or none; choose the smallest set that provides adequate evidence across the applicable encounter conditions.

Use a documentation test when every assertion concerns reader understanding or action attributable to documentation. Use an implementation test when every assertion concerns results of actual execution and does not depend on participant understanding or action; keep automated implementation tests in `<stem>_test.<lang_ext>` shadow test files ([partitioning: scales](../../code/style/part.md#scales) and [code test](../../code/quality/tst.md)), and use [code test: manual testing](../../code/quality/tst.md#manual-testing) in a `.test.md` companion only when automated tests are unsuitable. Use an environment test when an agent encounter with the affected `total-environment` must establish understanding or action. Add a result assertion only when actual execution is part of the intended environmental effect.

Reassess coverage when the intent, design, environment, or evidence changes. Compare the needed coverage with the current companions, then create, change, move, or remove tests to make them agree.

## Plan environment-test runs

Coverage design determines which tests exist. A run plan determines which tests need current evidence.

Run an encounter only when the evidence it can add to the environment-quality judgement justifies its resource use. Use the applicable encounter conditions supplied by intent, and stop when the available evidence is adequate. Running several tests, one test, or no tests can each be appropriate.

New evidence can change both coverage and the run plan. Reassess coverage first, then plan the runs.

## Write the encounter and assertions

In `Task`, give the agent a realistic situation and include every condition that can change the observed environment. State fixtures, available tools, permissions, relevant state, prior interaction, or narrow access exclusions only when the encounter depends on them. Keep state created or preserved by documentation and code in the `total-environment`; a `situation` can select or refer to that state but must not duplicate it as an independent input.

Classify an assertion by the proposition it makes, not by the output, tool call, artifact, or other observation that supplies its evidence. Every assertion must describe an intended environmental effect:

- **Understanding** is evidenced by observable answer content, explanation, or decision.
- **Action** concerns participant conduct or choice. Observable output, tool use, an artifact, or omission of a prohibited action can supply its evidence.
- **Result** concerns an observable system consequence that actual execution permits or produces.

One observation can support separate action and result assertions, but it does not collapse their boundaries. An agent invoking a tool is an action; the tool rejecting an unsafe request, returning a value, or changing persistent state is a result.

An environment test can use understanding or action as its only assertions. Include a result only when it is part of the intended effect under test. Do not request private reasoning or accept self-assessment as evidence of understanding.

Assertions describe effects, not the environmental causes predicted to produce them. Inspect causes directly and use [review](review/README.md) to find defects beyond the named effects.

## Run and judge the encounter

Run the test from the repository root against the repository as it exists. Start a fresh agent without inherited authoring conversation. Give the agent `Task`, but hide the companion and `Assert`. Tell the agent not to read `*.test.md` or active project state (including `.tmp/`) and not to run `0 proj`, unless project state is an explicit part of the encounter. This exception does not expose the companion or `Assert`. Encounters are read-only by default: tell the agent not to modify repository or workspace files unless `Task` specifies a fixture or system mutation.

Expose the environmental channel named by the task. Identify the companion and test name, and preserve the test's `Task` and `Assert` contract with the result. Preserve the participant's observable output—its returned answer with citations, tool calls with their outputs, and any artifacts—alongside the resulting system results, feedback, and state. For the encounter conditions, record the agent, harness, and exposed model and reasoning configuration; the available tools and permissions; and the environment state, encounter noise, and material limitations.

A test contract does not authorize destructive, external, privileged, credentialed, or irreversible action. Obtain the required authority or use a safe fixture.

Before judging assertions, confirm that the encounter used a fresh context, kept the companion and `Assert` hidden, and followed every task condition; an encounter that violates a required condition, or whose compliance cannot be established, is unusable and must be rerun. Mark each assertion `satisfied`, `failed`, or `inconclusive` from the preserved evidence. The test passes when every assertion is satisfied, fails when any assertion fails, and is otherwise inconclusive. Its result is bounded to the assertions and recorded conditions; [environment criteria](criteria.md) applies it with the other available evidence. Repair the source of any failure rather than adding hints merely to force a passing result.
