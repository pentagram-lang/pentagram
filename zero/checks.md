# Checks and tests

Every `0 check` command (standalone and grouped) emits a timed `[PASS]` or `[FAIL]` status summary line. `0` commands never invoke `jj`. In a colocated Jujutsu checkout, [source control: colocated Git export](../source-control.md#colocated-git-export) defines how Jujutsu exports `@-` to Git `HEAD` and `.git/index` (`--cached`).

## Git-backed inventory

Git-backed checks read repository paths from `git_ls_files` (`git ls-files -z --cached --others --exclude-standard`), which unions `--cached` with non-ignored untracked files on disk. Each consumer applies a live filesystem filter to that inventory:

| Consumer      | Commands                                          | Filter behaviour                                                                                                                                                             |
| ------------- | ------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `nix_files`   | `0 fix fmt`, `0 check fmt`, `0 watch` (`nix-fmt`) | Keeps `.nix` paths that `lstat` as non-symlink regular files. Skips missing paths (`FileNotFoundError`, `NotADirectoryError`) and raises `ZeroError` on other `OSError`s.    |
| `doc_lint`    | `0 check doc`, `0 watch` (`doc-lint`)             | Uses `stat()` and `resolve()` to keep regular files and symlinks resolving to regular files inside `<repo>`. Skips missing paths and raises `ZeroError` on other `OSError`s. |
| `repo_policy` | `0 check policy`                                  | Uses `os.lstat` to skip missing paths and retain broken symlinks on disk, raising `ZeroError` on other `OSError`s. See [repository policy](policy.md).                       |

Because `git_ls_files` evaluates `.gitignore` directly against untracked files and consumers stat the live filesystem, new non-ignored files, `.gitignore` rules on untracked files, and working-tree deletions apply immediately. Existing files still in `--cached` remain included even if `.gitignore` matches them. In a colocated Jujutsu checkout, run `jj status` before grouped `0 check` or any Git-backed subcommand (`fmt`, `policy`, `doc`, `commit`, `history`, or `changelog`) to refresh exported Git `HEAD` and `--cached` entries.

## Check subcommands

Standalone `0 check` (`0 c`) subcommands run individual validation tools:

| Subcommand                    | Alias | Step label    | Behaviour                                                                                                                                                                                                                                                                      |
| ----------------------------- | ----- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `fmt`                         | `f`   | `check-fmt`   | Runs `cargo fmt -- --check`, `ruff format --check`, and `dprint check`, plus `nixfmt --check -- <paths>` when `nix_files` is non-empty, without short-circuiting.                                                                                                              |
| `lint [PACKAGE]`              | `l`   | `check-lint`  | Runs `ruff check` across first-party Python code and tests and `cargo clippy --all-targets --all-features -- -D warnings` (optionally scoped with `-p <package>`), without short-circuiting.                                                                                   |
| `type`                        | —     | `type`        | Runs `ty check --python <sys.prefix> --error-on-warning` across `zero/` and `proj/`.                                                                                                                                                                                           |
| `policy`                      | `p`   | `repo-policy` | Runs the [repository policy](policy.md) scan.                                                                                                                                                                                                                                  |
| `doc`                         | `d`   | `doc-lint`    | Runs the heading, link, index, and test-companion checks in [lint](../doc/quality/lint.md).                                                                                                                                                                                    |
| `ztest`                       | —     | `ztest`       | Runs the `zero/` suite under [Python tests](#python-tests).                                                                                                                                                                                                                    |
| `ptest`                       | —     | `ptest`       | Runs the `proj/` suite under [Python tests](#python-tests).                                                                                                                                                                                                                    |
| `btest [PACKAGE [TEST_NAME]]` | `bt`  | `btest`       | Runs `cargo --config 'build.rustflags=["-D", "warnings"]' test [-p <package>] [<test_name>] -- -Z unstable-options --report-time`. Accepts `-n` / `--nocapture` and `--exact`. `TEST_NAME` requires `PACKAGE` first because both arguments are positional.                     |
| `test [PATH]`                 | `t`   | `test`        | Runs `cargo run -p boot_shell -- test <path>` for core `.penta` language tests (defaults to `core`).                                                                                                                                                                           |
| `commit`                      | `m`   | `commit-msg`  | Prints `Checking HEAD <short_sha>: <subject>` (or `(empty subject)`) and validates the exported Git `HEAD` commit message for a `<= 72`-character Conventional Commit subject with no trailing `.`, blank line 2, and `<= 72`-character body wrapping with literal exemptions. |
| `history`                     | `h`   | `history`     | Runs `cog check` against exported Git history.                                                                                                                                                                                                                                 |
| `changelog`                   | `ch`  | `changelog`   | Runs `git cliff` through the Git interoperability surface.                                                                                                                                                                                                                     |

`0 check commit`, `0 check history`, and `0 check changelog` are the command-plane entry points for Git-backed history validation and changelog generation. In a colocated Jujutsu checkout, follow [source control: colocated Git export](../source-control.md#colocated-git-export) and [source control: publish a branch](../source-control.md#publish-a-branch) so exported Git `HEAD` names the commit checked by `0 check commit` and `0 check history`.

Grouped `0 check` fetches `git_ls_files` once and shares that inventory across `fmt`, `policy`, and `doc` (failing those steps if `git ls-files` fails). It runs `fmt`, `lint`, `type`, `policy`, `doc`, `ztest`, `ptest`, `btest`, and `test` without aborting on the first failure. Unless `-s` / `--skip-commit` is passed, it then runs `commit` and `history` last before reporting overall `check` status. `--skip-commit` cannot be combined with a subcommand.

## Diagnostic formatting

Check validators (`zero/doc_lint.py`, `zero/commit_message.py`, and `zero/repo_policy.py`) emit path-anchored `Diagnostic` lines formatted by `zero/lib.py` as `{path}:{line}: <lowercase fragment>` (or `{path}: <lowercase fragment>` when no line number applies), matching tools such as `rustc`, `ruff`, and `mypy`. Standalone error messages raised outside `Diagnostic` (such as `ZeroError` and `ClickException`, including `Failed to read HEAD commit: ...`) use sentence case. See [house style: use sentence case](../doc/style/house.md#use-sentence-case).

## Python tests

The command-plane and project suites use function-based pytest modules in `zero/` and `proj/`. `pyproject.toml` configures `[tool.pytest.ini_options]` with `testpaths = ["zero", "proj"]`, `python_files = ["*_test.py"]`, `python_classes = []`, `xfail_strict = true`, and `addopts = ["--strict-markers", "--durations=0", "--durations-min=0"]`, reporting every test duration.

Use `0 check ztest` for `zero/` tests and `0 check ptest` for `proj/` tests. Grouped `0 check` runs both suites. See [setup](../setup.md) for when `nix shell .#default -c` is needed to supply pytest and pytest-xdist instead of the installed profile.

```sh
nix shell .#default -c 0 check ztest -k commit_message
nix shell .#default -c 0 check ztest --nodeid doc_lint_test.py::test_companion_naming_and_pairing
nix shell .#default -c 0 check ptest -k goals
```

Both test commands accept `-k` keyword expressions, `-m` marker expressions, repeated `--nodeid` selectors, and `--parallel` / `--no-parallel`:

- **`--nodeid` normalization:** accepts `<file>_test.py::<test>` or `<suite_dir>/<file>_test.py::<test>`, stripping a single leading `<suite_dir>/` prefix when present. Absolute paths, `..` segments, missing `::` separators, and filenames not ending in `_test.py` are rejected.
- **Adaptive parallelism:** unfiltered runs without `--parallel` or `--no-parallel` count `^def test_` matches across `*_test.py` in the suite directory and pass `-n auto` when the count is at least `PYTEST_PARALLEL_THRESHOLD` (`32`). Smaller unfiltered suites and all filtered runs stay in the main process unless `--parallel` is given, and `--no-parallel` forces single-process execution.
