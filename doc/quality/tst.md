# Test

[Quality](README.md) uses test to put documentation into use, regardless of the file type that contains it. An independent subagent receives a realistic reader task. The trial succeeds or fails through returned answers and citations, produced artifacts, and reader actions or outputs—not through the subagent's opinion of its own understanding.

Subagent trials directly observe agent-reader understanding and action that [lint](lint.md) and [review](review/README.md) can only infer. Documentation tests do not conduct human studies, though existing human-reading evidence can still contribute to the [documentation criteria](criteria.md) judgement. Documentation-test assertions also do not cover system results permitted or produced by actual execution; keep reader actions distinct from system results as defined in [environment test: write the encounter and assertions](../../env/quality/tst.md#write-the-encounter-and-assertions) and [code test](../../code/quality/tst/README.md). Each trial consumes substantial time and compute and supports only a bounded claim under its recorded conditions. Documentation tests are valuable evidence, but they are not cheap coding unit tests to accumulate or run by default.

## Design test coverage

Test coverage identifies the reader outcomes that need behavioural evidence. Consider every reader outcome of the complete documented subject, and test only those whose added evidence justifies the cost of a test.

To judge whether an outcome needs a test, consider what readers must find, understand, decide, or do. For each outcome, weigh its risk—the consequences if the documentation fails and the uncertainty about whether readers will succeed—against existing evidence from lint, review, prior trials, and observed use, together with the cost of writing, maintaining, and running the test. An observed reader failure is key evidence because it identifies an outcome or requirement that was not met.

Distinguish one-time provisional trials from committed tests in `.test.md` companions. When a change needs only one-off behavioural verification—not recurring regression coverage across future edits—run an uncommitted provisional trial and keep it out of committed companions under [subtractive design](../../rm/README.md). Committing a test means accepting its recurring maintenance and execution cost across future changes: treat committed tests as **permanent-for-now**, never sacred, and commit or keep them only when recurring risk across future edits justifies that ongoing cost.

The right committed coverage can be several tests, one test, or none. Choose the smallest set that guards the outcomes whose recurring risk warrants permanent-for-now behavioural verification. Leaving an outcome without a committed test is not by itself a coverage defect; a committed-coverage gap exists only when recurring risk (or an observed reader failure exposing a recurring fault line) leaves the subject without adequate protection from cheaper checks and justifies a permanent-for-now test's ongoing cost. Choosing no committed tests is valid when recurring behavioural trials would not add material value; the mere absence of tests does not establish that conclusion.

Reassess coverage when the subject, its intended use, its risk, or the evidence changes. Compare the needed committed coverage with the current companions, then create, change, move, or remove tests to make them agree.

## Plan test runs

Coverage design determines which tests exist. A run plan determines which tests need current evidence.

Plan across the complete test set. Run a trial only when the evidence it can add to the quality decision justifies its time and compute. Judge that value from the consequences and uncertainty of each reader outcome, the evidence already available, and whether the evidence still applies. The plan can run several tests, one test, or no tests.

For each selected test, choose the condition breadth, number of trials, and evidentiary strength needed while applying every condition in the task. Consequence and uncertainty do not create a score or universal quota. A narrow trial can settle a narrow uncertainty; stronger trials are useful only when they can expose a material defect. Do not run another trial after the available evidence is sufficient for the quality decision.

New evidence can change both coverage and the run plan. A documentation failure can reveal missing or weak coverage, invalidate earlier confidence, or show that existing tests need current runs. Reassess coverage first, then plan the runs.

## Store tests beside their subject

Any inventoried filename ending in lowercase `.md` that contains `test` (case-insensitive) is treated as a test companion and must use the lowercase `.test.md` suffix (`<stem>.test.md`) in the same directory as its subject, where `<stem>` is non-empty, preserves case, and contains neither `.` nor `test` (case-insensitive; use `tst` when testing is the subject). A companion identifies **exactly one** inventoried non-test sibling `<stem>.<ext>` in the same directory, where `<ext>` is non-empty and contains neither `.` nor `test` (case-insensitive). Thus `guide.test.md` identifies `guide.md`, `README.test.md` identifies `README.md`, and `parser.test.md` identifies `parser.rs`. Missing, ambiguous (more than one non-test `<stem>.<ext>` sibling), or nested and malformed companions fail.

Placement identifies the subject, not its governing authority or test kind. A `.test.md` companion stores documentation tests (following [documentation criteria](criteria.md)), [environment tests](../../env/quality/tst.md) (following [environment criteria](../../env/quality/criteria.md)), or manual code tests ([code test: manual testing](../../code/quality/tst/techniques.md#manual-testing), following [code criteria](../../code/quality/criteria.md)). Automated implementation tests belong beside their code subject—in `<stem>_test.<lang_ext>` shadow test files for Rust and Python, or `<stem>.test.penta` companions for Pentagram ([partitioning: scales](../../code/style/part.md#scales) and [code test](../../code/quality/tst/README.md)). The companion stores the stable test contract; test results belong in project or review evidence.

All three companion test kinds can coexist as sibling tests for the same subject and share one schema, regardless of the subject's file type. Each test's task and assertions determine which quality criteria its result can support; the subject's file type does not. Do not create a separate companion format or schema for environment or manual code tests.

## Write the test contract

Every test companion uses this form:

```markdown
# Tests

## Find the governing contract

**Task**

Give the reader a realistic question or action, including every condition specific to this task.

**Assert**

- The answer identifies the governing contract.
- The answer cites the correct section.

## Apply the contract

**Task**

Give the reader another realistic question or action.

**Assert**

- State each required observable outcome.
- State any prohibited outcome.
```

The form has four mechanically enforced structural rules:

- The file opens with `# Tests`, followed immediately by the first H2 test heading with no introductory prose.
- The file contains at least one non-empty H2 test section, each with a unique heading and identifier, and no other headings are permitted.
- Each H2 section starts with a standalone bold `**Task**` paragraph, followed by non-empty `Task` content and a standalone bold `**Assert**` paragraph.
- Immediately after `**Assert**`, each H2 section ends with exactly one unordered bullet list whose items are all non-empty, with no trailing content.

These structural rules apply to documentation tests, [environment tests](../../env/quality/tst.md), and [code test: manual testing](../../code/quality/tst/techniques.md#manual-testing). Environment tests and manual code tests define their own causal boundaries, assertion scopes, and execution rules.

The standard rules in [test: run an independent trial](#run-an-independent-trial) apply to every documentation test. Do not repeat them in a task.

Each documentation-test task owns its reader situation and test-specific conditions. State only conditions that can affect the result, such as fixtures, available tools, narrow reading exclusions, or prior knowledge. When common reader misconceptions or plausible near-miss failures matter, include adversarial fixtures that test those boundaries rather than easy happy-path cases alone.

Give the reader enough information to begin without supplying the model or conclusion being tested. Keep `Task` and `Assert` symmetric: elicit every required citation, branch, or comparison in `Task` without leaking the expected answer, and never assert an outcome that `Task` did not ask for. State assertions as visible outcomes, include prohibited outcomes when their absence matters, and do not ask for private reasoning or self-assessment.

Keep discoverability separate from comprehension. Leaving the path unstated tests whether readers can find the subject; naming a path in `Task` (`Use <path>`) tests only whether readers can understand and apply that document. When the trial must establish that the subject documentation enabled the result, require the returned answer to cite the subject (and the specific section or basis when `Task` already supplied the path) and explain its reasoning; never weaken attribution with alternatives such as "or visibly applies". Answer content alone establishes performance under the trial conditions, not the documentation's contribution.

## Run an independent trial

Run a documentation test from the repository root against the repository as it exists. Start a fresh subagent with no inherited conversation context. Give the subagent the task, but not the test companion or assertions. Tell the subagent not to read `*.test.md` or active project state (including `.tmp/`) and not to run `0 proj`. Trials are read-only by default: tell the subagent not to modify repository or workspace files unless `Task` specifies a fixture mutation.

Let the subagent use the rest of the repository normally. When access to another area could materially reveal the expected result or change the intended reader situation, state the exclusion in the task. Keep exclusions narrow and state the contamination they prevent.

Apply every condition in the task. Establish required fixtures and tools before the trial. Do not expose the companion while communicating the task.

Preserve the returned answer and citations, produced artifacts, and reader actions or outputs. Record the test contract and setup (companion path, test name, `Task` and `Assert` snapshot, and applied trial conditions) alongside the execution record (subagent, harness, exposed model and reasoning configuration, and material limitations). State when the harness does not expose a relevant condition. Do not request or infer private reasoning.

A test contract does not authorize destructive, privileged, credentialed, or external action. Use a safe fixture or obtain the required authority.

## Judge the result

Before judging documentation-test assertions, confirm that the trial used a fresh context, kept the companion and assertions hidden, and followed every task condition. A trial that violates a required condition, or whose compliance cannot be established, is unusable and must be rerun.

Compare all preserved evidence with each assertion. Mark every assertion `satisfied`, `failed`, or `inconclusive`, and cite the observation. The trial passes when every assertion is satisfied, fails when any assertion fails, and is otherwise inconclusive. When an unhealthy trial substrate, harness, or tool failure prevents a valid trial, mark the run `inconclusive` and rerun it—never record it as a documentation failure and never silently skip the test.

The supported claim cannot exceed the assertions. A correct answer found through an unrelated source does not establish that the documentation supplied it. One successful trial establishes one agent-reader result under its recorded conditions—not human comprehension or every reader and situation—though existing human-reading evidence can still contribute to the [documentation criteria](criteria.md) judgement.

A failure can belong to the documentation, test contract, trial conditions, tool, or governed system. Repair the source of the failure. Do not add hints merely to force a passing result.

Test observes agent-reader understanding and action attributable to documentation; it never asserts a result of actual system execution. The [lint](lint.md) document checks mechanical source properties, and [review](review/README.md) inspects meaning, structure, style, and subtractive design. Use [environment tests](../../env/quality/tst.md) when an agent encounter with the complete environment must establish understanding or action and may also establish a system result.
