# Commit message

Within [structure](README.md), a commit message is the durable technical narrative of one complete contribution. In Jujutsu, it is the final description of the squashed change that becomes the published Git commit. The subject names the resulting change, and the body explains why the change was made, how its parts fit together, and what it changes for contributors and developers.

The format makes repository history ergonomic to scan, deterministic for readers and tools to interpret, and efficient to use as a source of established design context.

This document defines the final message format and its normative preparation process. [Source control: maintain distinct changes](../../source-control.md#maintain-distinct-changes) defines mutable changes and temporary `wip:` descriptions, and [source control: publish a branch](../../source-control.md#publish-a-branch) defines final squashing, bookmarks, validation order, and publication.

## Subject line

The first line is a Conventional Commit subject. Use one of these forms:

```text
<type>: <summary>
<type>(<scope>): <summary>
<type>!: <summary>
<type>(<scope>)!: <summary>
```

The type identifies the contribution's principal effect:

- `feat` adds a developer-visible capability;
- `fix` corrects incorrect behaviour;
- `doc` changes documentation without changing implementation behaviour;
- `perf` improves performance without an intended semantic change;
- `refactor` changes implementation structure without an intended behaviour change;
- `style` changes formatting or other non-semantic presentation;
- `test` changes tests or test infrastructure;
- `chore` performs repository maintenance that does not fit another type;
- `ci` changes continuous-integration or build automation; and
- `revert` reverses a previous change.

Do not introduce additional types. Choose the type from the contribution as a whole, not from the last edit or the largest file category.

The optional `<scope>` names a stable subsystem or surface when the name makes the contribution easier to identify; when present, it must be non-empty and contain no parentheses or newlines. Omit the scope when the change crosses boundaries or the added label would merely repeat the summary.

The optional `!` marks a breaking change to a published developer-facing contract—not internal repository tooling, pre-release churn, or contributor-only cleanup. Place `!` immediately after the type or closing scope, and explain the affected contract, consequence, and required migration or recovery in the narrative body.

Follow `:` with a single space. The `<summary>` must begin with a non-whitespace character and be a concise imperative phrase that states the contribution. Name the resulting capability, correction, or system change rather than the editing activity. Do not end the summary with a period, repeat the type as prose, or describe the contribution as a file list.

An authored subject line must not exceed 64 characters, including the type, optional scope, optional `!`, punctuation, spaces, and summary. Reserving 8 characters keeps squash-merged subjects with a trailing GitHub pull-request suffix (a space followed by `(#<ASCII positive integer>)` with no leading zeros—8 characters for a space and `(#9999)`) within 72 characters. Before checking Conventional Commit grammar, the absence of a trailing `.`, and the 64-character limit, `0 check commit` strips at most one such trailing pull-request suffix from the end of the subject; when a suffix is stripped, it also checks that the complete subject line including the suffix does not exceed 72 characters. Rewrite the summary or remove an unnecessary scope instead of abbreviating a concept until it becomes unclear.

## Narrative body

Separate the subject from the narrative body with one blank line. The body explains the complete commit clearly for a contributor who has the repository but not the authoring session. Developers also read commit messages, though they are not the primary audience.

Wrap every body line at 72 characters, including headings, code lines, and list items. Only a line made entirely of one exact literal may exceed the limit: `0 check commit` ([lint: commit message line length](../quality/lint.md#commit-message-line-length)) exempts any non-empty line containing no whitespace (such as a URL, path, or identifier), a shell command whose first two characters are a dollar sign and a space, a backtick-enclosed literal containing no interior backticks, or a single- or double-quoted literal containing no unescaped interior matching quote and no unescaped trailing backslash before the closing quote. A line of prose containing a literal remains subject to the limit.

Apply [house style](../style/house.md) to commit-message expression:

- **Lead with the change and its reason ([house style: lead to use](../style/house.md#lead-to-use)):** open with why the change was necessary and the outcome it produces, then explain the design relationships, constraints, and compatibility or migration impact needed to understand the result. Do not narrate authoring chronology or everything known about the diff.
- **Write connected prose ([house style: prefer prose to lists](../style/house.md#prefer-prose-to-lists)):** use connected prose paragraphs instead of packing bullet lists with multi-sentence descriptions. Use a list only when a short, bounded set of parallel items makes comparison easier.
- **Follow the thought ([house style: follow the thought](../style/house.md#follow-the-thought)):** give each paragraph one movement of thought, and keep causes near effects by explaining a non-obvious constraint or exception beside the design choice it governs rather than isolating quirks in a separate section.
- **Choose clarity over density ([house style: be exact, then stop](../style/house.md#be-exact-then-stop)):** prefer several clear sentences over one sentence overloaded with nested parentheticals, item counts, or flag recitations. Keep details that change understanding, compatibility, migration, or a future decision; omit details already obvious from diff statistics or already owned by governing documentation.

When headings help organize a larger contribution, use concrete subject headings that name what each section covers (for example, `## Build system` or `## Command plane`) rather than generic meta-headings such as `Architecture`, `Findings`, `Impact`, or `Verification`.

Every claim in the body must be establishable from the finalized diff and resulting repository—never from author memory, conversation history, project records, or transient session results. Do not substitute a file inventory, test transcript, session verification summary, or generic claim that documentation and tests were updated. Mention specific files or commands only when they clarify design relationships or compatibility impact. A commit message preserves a readable narrative of the committed change; it does not replace reading the diff or governing documentation.

## Repository portability

A commit message must remain accurate and useful in any repository checkout. Use repository-relative paths and stable system names. Describe behaviour and decisions without depending on one machine, home directory, editor, chat, or temporary project artifact.

Do not identify the current operator, refer to personal files, or record provisional state from `.tmp/`. Do not use phrases such as "in this session", "the current conversation", or "the agent found"; state the durable repository fact directly, or omit session-only facts.

Transient authoring-session facts—such as which checks passed locally, check timings, or which operating system the author tested on—belong to the authoring session or pull-request review rather than immutable commit history. Name external systems only when the committed change itself depends on or interacts with them, keeping the repository-side effect clear without access to transient external state.

## Prepare the message

The format and preparation process are normative. [Source control: publish a branch](../../source-control.md#publish-a-branch) owns squashing, message application, and final validation.

Every final message starts with a blind, facts-first audit by at least one independent auditor—a fresh subagent without inherited authoring context, or an independent human contributor. Authors cannot reliably recall every change in a finalized contribution, and once merged, the commit and message are immutable repository history. Establishing the facts from the diff first keeps the message strictly faithful to the finalized change rather than author memory. The coordinating contributor remains responsible for verifying the audit reports and writing a clear message.

Commit-message preparation never modifies tracked repository files. Each independent auditor inspects the finalized change read-only without modifying any files; the coordinating contributor writes only provisional `.tmp/` files (such as assigned diffs and the draft message) and the change description. When either participant uncovers missing context or a factual contradiction in the diff or resulting repository, that participant raises a flag and message preparation stops rather than editing tracked files inline or filling the gap from memory.

Scale the audit without omitting it. One independent auditor can inspect the complete diff for a small, coherent contribution. Use separate logical clusters and additional auditors when the contribution's consequence, complexity, size, or unfamiliarity makes independent inspection materially useful. The assignments must collectively account for every changed line. Proportionality governs the number of auditors, cluster boundaries, and re-audit scope after a diff update; it does not remove the first independent audit.

### Establish the audit boundary

1. Squash the branch contribution into one change on top of its parent as the publication workflow requires.
2. Identify the single finalized `CHANGE` ID, and ensure `@` matches `CHANGE` (or sits as an empty working-copy change directly above `CHANGE`) so reading the workspace reflects `CHANGE`'s snapshot. Inspect the complete Git diff and statistics with `jj diff --git --stat --revisions CHANGE`, and account for every changed file.
3. Give one independent auditor the complete diff or divide it into coherent logical clusters. Write each assigned diff file under `.tmp/` with `jj diff --git --revisions CHANGE -- FILESETS`, omitting `FILESETS` only for the complete diff. Record the `CHANGE` ID in every assignment and audit report. Inspect each assigned `.tmp/` diff file before handoff, and keep both the audited change and its assigned `.tmp/` diff files unchanged while the audit is active. The assignments must collectively cover the complete change.

### Run the independent audit

Every independent auditor—human or subagent—works without inherited authoring conversation, project conclusions, active project state, or `0 proj`, works strictly read-only without modifying files, and receives the `CHANGE` ID, assigned diff path, exact responsibility, and required report without a desired conclusion, draft message, or request for repair proposals. When using subagents, build one chat prompt per subagent using this template:

```text
Do not read active project state or run `0 proj`. Inspect change <CHANGE> read-only using the diff at <DIFF PATH>; do not modify files, and pass `--ignore-working-copy` to any `jj` command (for example, `jj --ignore-working-copy diff --git --revisions <CHANGE>`). Read the resulting repository as needed to establish the facts within the responsibility below. Do not draft a commit message or propose any repairs.

Change ID:
<jj change ID>

Diff:
<path to the complete diff or assigned diff>

Responsibility:
<the exact files or logical cluster this audit covers>

Required report (cite supporting diff regions and repository paths for each item):
- Diff coverage: record the Change ID and confirm every changed file and region inspected.
- Changes and behaviour: what the diff adds, modifies, or removes, and the resulting behaviour.
- Rationale and constraints: design relationships, trade-offs, and constraints visible in the diff and resulting repository.
- Compatibility and impact: affected boundaries, migration requirements, and resource behaviour visible in the diff and resulting repository.
- Flags: separate (a) missing context—any material change whose purpose, rationale, or contract cannot be recovered from the diff and resulting repository—from (b) factual contradictions—any contradiction within the diff or between the diff and governing documentation, implementation, tests, callers, or tools.
```

The assigned diff bounds responsibility, not investigation. The independent auditor follows governing documentation, implementation, tests, callers, consumers, and tools far enough to establish those five report items strictly from the diff and resulting repository.

A report with no flags records only the scope inspected; formal defect inspection remains governed by [independent review](../../review/README.md).

### Write from established facts

1. **Verify reports and stop on flags:** Verify each audit report against its cited diff regions and repository paths. Discard any claim unsupported by or disproved by the diff and resulting repository. If an auditor flags missing context or a factual contradiction in the diff or resulting repository—or if you uncover either condition during synthesis—raise a flag and stop message preparation. Do not fill missing context from author memory, conversation history, or project records, and do not edit tracked repository files as part of message preparation. Return to the contribution's normal authoring or reconciliation workflow ([project workflow](../../proj/workflow.md)) so the missing explanation or correction enters the repository diff, then re-finalize the change, return to [establish the audit boundary](#establish-the-audit-boundary), and re-audit every affected region. Transient authoring-session facts that do not belong in the repository neither raise a flag nor enter the message.
2. **Synthesize a house-style narrative:** Identify the contribution's principal effect for the [subject line](#subject-line), then synthesize the [narrative body](#narrative-body) from the audited facts under [house style](../style/house.md). Summarize rather than compress the audit reports: use connected prose under concrete subject headings when headings help, place constraints beside the choices they govern, cut details already obvious from the diff or owned by governing documentation, and exclude any claim not established by the finalized diff and resulting repository.
3. **Check the draft against the diff and house style:** Verify every claim in the draft against the finalized diff and audit reports. Check the subject line against the semantic rules in [subject line](#subject-line) (type matches the contribution as a whole, scope omitted when unhelpful, `!` restricted to breaking published developer-facing contracts, imperative summary naming the resulting change rather than editing activity or a file list), and read the full message back as a contributor without the authoring context for clarity, prose flow, concrete headings, grammar, wrapping, and portability. If this pass reveals missing context or a factual contradiction in the repository itself, raise a flag and stop per step 1 rather than patching the message from memory.
4. **Apply and validate:** Follow [source control: publish a branch](../../source-control.md#publish-a-branch) to apply the message to the exact final change, create an empty `@` above it, update the bookmark, and run `jj status` to export Git `HEAD` before validating with `0 check commit` (which validates exported Git `HEAD` for [lint: conventional commits](../quality/lint.md#conventional-commits), the blank line after the subject, and [lint: commit message line length](../quality/lint.md#commit-message-line-length)) or grouped `0 check` without `--skip-commit` (which also runs `0 check history` via `cog check`).

After a diff update, re-auditing can continue with the same independent auditor when that auditor's investigative context remains useful, or use a fresh independent auditor when the changed boundary calls for another independent judgement. Proportionality limits the repeated audit to the affected regions and relationships; verified reports from unaffected regions carry forward so current reports still collectively cover every line of the finalized diff.
