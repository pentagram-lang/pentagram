# Lint

[Quality](README.md) uses lint for mechanical rules that can be decided reliably from repository state. The checks remain separate so each successful result identifies what it observed. `0 check doc` runs the heading, link, index, and test-companion rules below. `0 check policy` checks prohibited agent paths and `test` naming across all inventoried files and directories ([command plane: repository policy](../../zero/README.md#repository-policy)). `0 check fmt` runs every repository formatter check, including dprint for Markdown. `0 check commit` validates the exported Git `HEAD` commit message, and `0 check history` runs `cog check` against exported Git history; the complete `0 check` cycle includes both when commit validation is enabled. Lint does not judge meaning, readability, or usefulness.

These checks read repository state through Git's inventory and exported `HEAD` ([command plane: checks](../../zero/README.md#checks)). In a colocated Jujutsu checkout, running `jj status` under [source control: working copy](../../source-control.md#working-copy) before `0 check` snapshots the working copy and updates exported Git `HEAD` and `.git/index`. For `0 check doc`, the inventory combines `.git/index` with non-ignored untracked files on disk, keeping paths that exist and resolve to regular files within the repository; deleted files, broken or directory symlinks, and out-of-repository symlinks are excluded, whereas files already in `.git/index` remain included even if `.gitignore` matches them. For `0 check policy`, the inventory retains all existing paths and symlinks on disk (including broken symlinks) while skipping deleted working-tree paths.

## Markdown formatting

Markdown must match the formatter configured in [`dprint.json`](../../dprint.json). Prose uses soft wrapping rather than manual line breaks. Run `0 check fmt` to validate this rule independently, or use the complete `0 check` cycle.

## Heading hierarchy

When a non-companion Markdown file contains headings, its first heading must be H1, no later heading may be H1, and each subsequent heading's level may exceed the previous heading's level by at most one. Skipping heading levels, such as jumping from H1 to H3 or H2 to H4, fails. [Test companions](#test-companions) follow their own heading structure.

## Heading identifiers

Every heading identifier must be unique within its Markdown file. Identifiers use lower-case visible text. They retain letters, numbers, hyphens, and underscores, discard other characters, and replace each whitespace character with a hyphen. Two headings that produce the same identifier fail.

## Local links

Local Markdown links must be relative paths resolving to one inventoried repository file with exact path case. Fragments are permitted only on Markdown targets (including same-file `#fragment` links) and must name a non-empty heading identifier in that target file. Empty targets, root-anchored paths (such as `/file.md`), paths outside the repository, directory targets, query strings, missing files, empty fragments, missing headings, and fragment links to non-Markdown files fail.

Links with a URI scheme or a destination beginning with `//` are external and are not checked. Links in code and raw HTML are also outside this rule.

## Link text

Within one Markdown document, local links to the same file and fragment must use the same visible text, compared case-insensitively with normalized whitespace so capitalization fits each sentence's position. Links to different fragments are different targets. [House style: write useful links](../style/house.md#write-useful-links) defines the wording rule.

## Documentation indexes

Every directory that contains a Markdown file other than a test companion must contain `README.md`.

When a README has direct children, its headings may consist only of its H1 title and one H2 section per direct child; H3–H6 headings in an index README fail. Each child must have exactly one H2 section whose body links to it, and each H2 body must link to exactly one direct child; links in the introduction before the first H2 or inside H2 heading text do not satisfy child matching, and cross-linking a sibling child inside an H2 body causes that H2 section to match multiple children and fail. Direct children are other non-companion Markdown files beside the README and READMEs in immediate child directories. [Topology: build surfaces from indexes, leaves, and companions](../structure/topology.md#build-surfaces-from-indexes-leaves-and-companions) defines the required relationship.

## Test companions

Any inventoried Markdown filename containing `test` (case-insensitive) triggers test-companion validation in `0 check doc` and must have the exact lowercase form `<stem>.test.md`, where `<stem>` is non-empty and contains neither `.` nor `test` (case-insensitive; use `tst` when testing is the subject). It must identify exactly one inventoried non-test sibling `<stem>.<ext>` in the same directory, where `<ext>` is non-empty and contains neither `.` nor `test` (case-insensitive). Thus `guide.test.md` identifies `guide.md` and `parser.test.md` identifies `parser.rs`; missing, ambiguous (more than one non-test `<stem>.<ext>` sibling), or malformed companions fail. Across all repository paths, `0 check policy` enforces this reservation on both files (`<stem>.test.<ext>` or `<stem>_test.<ext>`) and directory names, and rejects prohibited agent instruction files and directories ([command plane: repository policy](../../zero/README.md#repository-policy)).

The companion must follow the headings, labels, order, and required content defined by [test: write the test contract](tst.md#write-the-test-contract). The rule checks the form, not whether the tasks or assertions are useful or correct.

## Conventional Commits

Final commit messages must follow Conventional Commit grammar. [Commit message](../structure/commit-message.md) defines the accepted subject forms and types.

Temporary `wip:` change descriptions are not final commit messages and must be squashed or replaced before complete validation and publication.

## Commit message line length

A complete commit subject must not exceed 72 characters. Body prose must wrap at 72 characters. Only a line made entirely of one exact literal may exceed the limit. [Commit message](../structure/commit-message.md) defines the recognized literal forms and complete format.

Standalone `0 check commit` validates only the current exported Git `HEAD` message and does not rewrite or recheck historical commits; full `0 check` also runs `0 check history` (`cog check`) across exported Git history. In a colocated Jujutsu checkout, [source control: publish a branch](../../source-control.md#publish-a-branch) places an empty `@` above the final bookmarked change and runs `jj status` before validation so exported Git `HEAD` names the intended commit.
