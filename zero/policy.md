# Repository policy

`0 check policy` (`0 c p`) runs `zero/repo_policy.py` to scan inventoried repository paths for prohibited agent files and directories, `test` directory names, and malformed test companions, and to verify ignore-file alignment across `.gitignore`, `.buckconfig`, `.watchmanconfig`, and `zero/watch.py`.

## Inventory filter

`check_repo_policy` calls `repo_files(repo)` (including `vendor/` snapshots so banned agent paths inside snapshots remain checked) and filters the result via `os.lstat`. Missing paths (`FileNotFoundError` and `NotADirectoryError`) are skipped so working-tree deletions do not fail policy checks. Both `repo_files` failures (including invalid `.gitignore` or `fd` errors) and unexpected `os.lstat` `OSError`s fail closed by raising `ZeroError`.

See [checks and tests: file inventory](checks.md#file-inventory) for the full `fd` command and error contract. Because `repo_files` walks the live working tree with the repository root `.gitignore` only, no `jj status` refresh is required, and `.ignore`, `.rgignore`, `.fdignore`, global ignore files, and non-root `.gitignore` files cannot hide prohibited paths while regular files and symbolic links (including broken symbolic links) remain included.

## Rejected paths

`check_repo_paths` rejects three classes of entries:

- **Banned agent files and directories:** basenames `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `CLAUDE.local.md`, and `GEMINI.md`, plus any path containing an `.agents`, `.claude`, `.codex`, or `.gemini` directory component.
- **Directory `test` ban:** any directory component containing `test` (case-insensitive). Use `tst` when testing is the subject.
- **Malformed or orphaned test filenames:** any file basename containing `test` (case-insensitive) that does not match `<stem>_test.<comp_ext>` or `<stem>.test.<comp_ext>` (with literal lowercase `_test` and `.test.` markers) alongside a non-test sibling `<stem>.<subj_ext>` in the same directory. `<stem>`, `<comp_ext>`, and `<subj_ext>` must be non-empty and contain neither `.` nor case-insensitive `test`.

Third-party snapshot paths under `vendor/<snapshot>/...` (matched by `is_vendor_snapshot_path`) remain checked for banned agent files and directories, but are exempt from the directory `test` ban and malformed or orphaned test filename rules. Top-level files in `vendor/` (such as `vendor/README.md` and `vendor/dup.toml`) remain subject to all three classes.

## Ignore-file alignment

`check_ignore_alignment` reads root [`.gitignore`](../.gitignore) and three downstream ignore surfaces directly from the working tree (emitting `Diagnostic` errors rather than `ZeroError` when missing, unreadable, or malformed), treating `.gitignore` as the source of truth and rejecting duplicates on each downstream surface:

- **[`.buckconfig`](../.buckconfig) (`[project] ignore`):** must match `.gitignore` (with leading/trailing `/` stripped on both sides) plus `.git` and `.jj`, while excluding `.buckconfig.local` so Buck2 reads local configuration overrides.
- **[`.watchmanconfig`](../.watchmanconfig) (`ignore_dirs`):** must match non-glob `.gitignore` entries (excluding `*`, `?`, and `[` patterns, with leading/trailing `/` stripped on both sides) plus `.git` and `.jj`, while excluding `.buckconfig.local`.
- **[`zero/watch.py`](watch.py) (`IGNORED_DIRS`):** parsed as a top-level `frozenset({...})` literal of string constants; entries must not contain `/`, and must match non-glob `.gitignore` entries (with leading/trailing `/` stripped from `.gitignore` and without excluding `.buckconfig.local`) plus `.git` and `.jj`.

## Fixed-name boundary

Harnesses can be configured with arbitrary alternate instruction filenames. This fixed-name scan does not attempt to infer operator-specific names. Empty directories are also outside the scan because `repo_files` (`fd --type f --type l`) lists file and symlink entries only.
