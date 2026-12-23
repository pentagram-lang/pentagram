# Lint

[Quality](README.md) uses lint for mechanical rules that can be decided reliably from repository state. The checks remain separate so each successful result identifies what it observed. `0 check doc` runs the heading, link, index, and test-companion rules below. `0 check policy` checks prohibited agent paths and `test` naming across inventoried file and symlink paths and their directory components (excluding empty directories) and validates ignore-file alignment ([repository policy](../../zero/policy.md)). `0 check fmt` runs every repository formatter check, including dprint for Markdown. `0 check commit` validates the exported Git `HEAD` commit message, and `0 check history` runs `cog check` against exported Git history; the complete `0 check` cycle includes both when commit validation is enabled. Lint does not judge meaning, readability, or usefulness.

For file discovery, `0 check doc` and `0 check policy` walk the working tree directly with `fd` (`repo_files`; see [checks and tests: file inventory](../../zero/checks.md#file-inventory)), whereas `0 check vendor` (runs `buck2 uquery` and, when `.git` exists, scans exported Git state for both ignored and untracked files under `vendor/`; included in both `0 check` and `0 check --skip-commit`), `0 check commit`, `0 check history`, and `0 check changelog` read exported Git state. Standalone `0 check doc`, `0 check policy`, `0 check buck`, and `0 check fmt` do not require `jj status`; in a colocated Jujutsu checkout, run `jj status` before grouped `0 check`, `0 check vendor` (when `.git` exists), `0 check commit`, `0 check history`, or `0 check changelog` so exported Git state is current ([source control: colocated Git export](../../source-control.md#colocated-git-export)). For `0 check doc`, the inventory excludes `vendor/<snapshot>/...` paths (`is_vendor_snapshot_path`) while keeping top-level `vendor/README.md` checked, and retains paths that exist and resolve to regular files within the repository; deleted files, dangling missing-target or directory symlinks, and out-of-repository symlinks are excluded, while other `OSError`s such as circular symlinks raise `ZeroError`. For `0 check policy`, the inventory retains all existing files and symlinks on disk (including broken symlinks) while skipping deleted working-tree paths; `vendor/<snapshot>/...` paths remain checked for prohibited agent paths but are exempt from `test` directory and filename rules.

## Markdown formatting

Markdown must match the formatter configured in [`dprint.json`](../../dprint.json), which sets `"excludes": ["vendor/*/"]` (since `.gitignore` already excludes `buck-out/` and `.buckd/`) so vendored snapshot directories are skipped while top-level `vendor/` files such as `vendor/README.md` and `vendor/dup.toml` remain formatted. Prose uses soft wrapping rather than manual line breaks. Run `0 check fmt` to validate repository formatting (including Markdown), `0 fix` to format files, or use the complete `0 check` cycle.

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

Every directory that contains a Markdown file other than a test companion, and every ancestor directory between it and the repository root, must contain `README.md`. Every non-root `README.md` is therefore reachable from the root `README.md` through the index hierarchy.

When a README has direct children, its headings may consist only of its top-level H1 title and one top-level H2 section per direct child. Any H3–H6 heading or any heading nested inside a blockquote or list fails. Direct children are other non-companion Markdown files beside the README and READMEs in immediate child directories.

Each direct child must have exactly one H2 section whose body includes a whole-file link (without a `#fragment`) to that child, and each H2 body may link to only one direct child. Links in the introduction before the first H2 or inside H2 heading text do not satisfy child matching. A link to the direct child that includes a `#fragment` does not satisfy the child's whole-file entry on its own, and cross-linking a sibling child (with or without a fragment) inside another child's H2 body causes that section to match multiple children and fail. [Topology: build surfaces from indexes, leaves, and companions](../structure/topology.md#build-surfaces-from-indexes-leaves-and-companions) defines the required relationship.

## Test companions

Any inventoried lowercase `.md` filename containing `test` (case-insensitive) triggers test-companion validation in `0 check doc` and must use the lowercase `.test.md` suffix (`<stem>.test.md`), where `<stem>` is non-empty, preserves case, and contains neither `.` nor `test` (case-insensitive; use `tst` when testing is the subject). It must identify exactly one inventoried non-test sibling `<stem>.<ext>` in the same directory, where `<ext>` is non-empty and contains neither `.` nor `test` (case-insensitive). Thus `guide.test.md` identifies `guide.md` and `parser.test.md` identifies `parser.rs`; missing, ambiguous (more than one non-test `<stem>.<ext>` sibling), or malformed companions fail. Separately, `0 check policy` scans inventoried file and symlink paths to reject prohibited agent instruction files and directories, directory components containing `test` (case-insensitive), and filenames containing `test` (case-insensitive) that do not match `<stem>.test.<comp_ext>` or `<stem>_test.<comp_ext>` (with literal lowercase `.test.` and `_test` markers) alongside at least one non-test sibling `<stem>.<subj_ext>` ([repository policy](../../zero/policy.md)). Both checks exclude `vendor/<snapshot>/...` paths from test-companion and `test` naming rules, while `0 check policy` still rejects prohibited agent paths inside snapshots.

The companion must follow the headings, labels, order, and required content defined by [test: write the test contract](tst.md#write-the-test-contract). Only top-level `# Tests` and H2 test headings are permitted, so other top-level headings and any headings nested inside blockquotes or lists fail. The rule checks the form, not whether the tasks or assertions are useful or correct.

## Conventional Commits

Final commit messages must follow Conventional Commit grammar. [Commit message](../structure/commit-message.md) defines the accepted subject forms and types.

Temporary `wip:` change descriptions are not final commit messages and must be squashed or replaced before complete validation and publication.

## Commit message line length

An authored commit subject must not exceed 64 characters. Before checking Conventional Commit grammar, the absence of a trailing `.`, and the 64-character limit, `0 check commit` strips at most one trailing GitHub pull-request suffix (a space followed by `(#<ASCII positive integer>)` with no leading zeros); when a suffix is stripped, the complete subject line including the suffix must not exceed 72 characters. Every body line must wrap at 72 characters. Only a line made entirely of one exact literal may exceed the limit. [Commit message](../structure/commit-message.md) defines the recognized literal forms and complete format.

Standalone `0 check commit` validates only the current exported Git `HEAD` message and does not rewrite or recheck historical commits; full `0 check` also runs `0 check history` (`cog check`) across exported Git history. In a colocated Jujutsu checkout, place an empty `@` above the final bookmarked change and run `jj status` before validation so exported Git `HEAD` names the intended commit ([source control: colocated Git export](../../source-control.md#colocated-git-export) and [source control: publish a branch](../../source-control.md#publish-a-branch)).
