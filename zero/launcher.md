# Launcher and layout

The `zero/` package implements Pentagram's `0` command plane. The Nix profile exposes the entrypoint as both `zero` and `0`. Both names invoke the same command plane, and `0` is the working command name across repository documentation, automation, and `--help`.

See [setup](../setup.md) for installing the repository profile or running commands through `nix shell .#default -c`.

## Package layout

Each module in `zero/` owns one operational boundary:

| Path                     | Ownership                                                                                                                                                                                                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `zero/__main__.py`       | Package entrypoint invoking `zero.cli.main`.                                                                                                                                                                                                                                                                 |
| `zero/cli.py`            | Click CLI composition root and parent-owned command aliasing (`AliasedGroup`).                                                                                                                                                                                                                               |
| `zero/lib.py`            | `Diagnostic`, `ZeroError`, `find_repo_root`, subprocess execution and timed status lines (`run_cmd`, `timed_step`, `run_timed_cmd`), Git-backed file discovery (`git_ls_files`, `nix_files`), and command builders (`cargo_package_args`, `count_pytest_tests`, `pytest_cmd`, `btest_cmd`, `core_test_cmd`). |
| `zero/boot.py`           | `boot_shell` launcher for `0 run`.                                                                                                                                                                                                                                                                           |
| `zero/watch.py`          | Watchman-driven incremental checks (`0 watch` / `0 --watch`).                                                                                                                                                                                                                                                |
| `zero/doc_lint.py`       | Heading, link, index, and test-companion validator for `0 check doc`.                                                                                                                                                                                                                                        |
| `zero/commit_message.py` | Conventional Commit and wrapping validator for `0 check commit`.                                                                                                                                                                                                                                             |
| `zero/repo_policy.py`    | Prohibited-path and test-naming scanner for `0 check policy`.                                                                                                                                                                                                                                                |
| `zero/tst.py`            | Shared pytest helpers for `zero/*_test.py` (RAM-backed temp directories and isolated Git environments).                                                                                                                                                                                                      |
| `zero/agent/`            | Configured coding-agent dispatch and provider preflights; see [agent launchers](agent/README.md).                                                                                                                                                                                                            |

## Wrapper and CLI contract

The installed shell wrapper (`0` / `zero` in `nix/zero.nix`) resolves the physical current working directory with `pwd -P` and walks ancestor directories looking for `zero/__main__.py`. When it finds a match, it enters that repository root with `CDPATH="" cd -- "$current"`, prepends the repository root to `PYTHONPATH` (supporting `PYTHONSAFEPATH=1`), and runs `${final.pentagram-python}/bin/python3 -m zero "$@"`. If no checkout is found or `cd` fails, the wrapper writes an error to stderr and exits `1` before starting Python.

When `zero.cli.main` is entered directly in Python (such as `python -m zero` from the checkout root, or from another directory when `zero` is on `PYTHONPATH`), it applies the same ancestor check and enters the repository root. On exit, it restores the previous working directory. If finding or entering the root fails, it prints a Click error and exits non-zero.

Inside a checkout, bare `0`, `0 help`, and `0 --help` print root help and exit `0`. `0 help` accepts no subcommand arguments; inspect subcommand options with `0 <command> --help`. `AliasedGroup` renders command aliases inline in `--help` output (for example, `check (c)` and `agy-flash-yolo (flash)`). Root aliases map `f` to `fix`, `c` to `check`, `r` to `run`, `p` to `proj`, `a` to `agent`, and `w` to `watch`. The root flag `-w` / `--watch` starts watch mode and cannot be combined with a subcommand.

Two command surfaces use `_PassthroughCommand` to bypass Click option parsing: `0 run` and the eight `0 agent <target>` subcommands. Both forward all trailing arguments (including `--` and `--help`) verbatim to the target process. Click help text documents permission-bypass flags on `0 agent` targets, verbatim passthrough on `0 run` and `0 agent` targets, and accepted `--nodeid` syntax on Python test commands.

## Fixes and boot shell

`0` commands never invoke `jj`. In a colocated Jujutsu checkout, run `jj status` before `0 fix` or `0 fix fmt` so exported Git state reflects working-copy edits; see [source control: colocated Git export](../source-control.md#colocated-git-export).

`0 fix` (`0 f`) runs `0 fix lint` followed by `0 fix fmt`. Each underlying step emits a timed `[PASS]` or `[FAIL]` status line and aborts on the first failure. When all steps pass, the commands emit `[PASS] fix-fmt`, `[PASS] fix-lint`, or `[PASS] fix`.

- `0 fix fmt` (`0 f f`) runs `cargo fmt`, `ruff format`, and `dprint fmt`, plus `nixfmt -- <paths>` (emitting `nix-fmt`) across non-ignored repository `.nix` files discovered via `nix_files` when any exist.
- `0 fix lint [PACKAGE]` (`0 f l`) runs `ruff check --fix`, `cargo fixit --clippy --broken-code --allow-dirty --allow-staged --all-targets --all-features` with `--workspace` (or `-p <package>` when `PACKAGE` is given), and `cargo clippy --all-targets --all-features -- -D warnings` (optionally scoped with `-p <package>`).

`0 run [ARGS]...` (`0 r`) uses `_PassthroughCommand` to forward all trailing arguments verbatim. It calls `os.chdir(repo)` and replaces the launcher process via `os.execvp` with `cargo run -p boot_shell -- [ARGS]...`. An `OSError` during launch raises `ZeroError`.

## Project command boundary

`proj/` is not owned by the command plane and has no Python import dependency on `zero/`. `zero/cli.py` mounts `proj.cli.project_group` on the root `AliasedGroup` as `0 proj` (`0 p`) via `add_command` without mutating `proj/` objects.

`zero.cli.main` passes the resolved `<repo>` `Path` through Click's context (`ctx.obj`). Using that context, `proj.cli.project_group` resolves `.tmp/<project-name>.sqlite3` at `<repo>` (falling back to the repository root when invoked directly) unless `--root` overrides it. `zero/` delegates `0 proj` argument parsing, database and domain operations, and output presentation to the [project system](../proj/README.md) without duplicating or narrowing its contracts.
