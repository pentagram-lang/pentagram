# Build system

Pentagram builds its Rust bootstrap crates with Buck2 using the bundled `prelude` cell, local toolchains and macros under `buck/`, and vendored dependencies in [`vendor/`](../vendor/README.md). Every build, check, and formatting entrypoint is driven either directly with `buck2` or through the [command plane](../zero/README.md) (`0 run`, `0 fix`, `0 watch`, grouped `0 check`, `0 check fmt`, `0 check lint`, `0 check buck`, `0 check btest`, `0 check test`, and `0 check vendor`).

## Root layout

- [`.buckroot`](../.buckroot): empty marker file establishing the repository root as the Buck2 project root.
- [`.buckconfig`](../.buckconfig): maps cells (`root = .`, bundled `prelude`, `buck = buck`, and `vendor = vendor`), defines `debug` (`buck//mode:debug`) and `release` (`buck//mode:release`) mode aliases, aliases legacy `prelude` and `toolchains` cell names (`config`, `ovr_config`, `fbcode`, `fbsource`, `fbcode_macros` to `prelude`; `toolchains` to `buck`), defaults target and execution platforms to `prelude//platforms:default`, selects `watchman` as the file watcher, and lists `[project] ignore` entries aligned with [`.gitignore`](../.gitignore) plus `.git` and `.jj` while intentionally excluding `.buckconfig.local` so Buck2 reads local overrides.
- [`PACKAGE`](../PACKAGE): registers the modifier-based configuration constructor via `set_cfg_constructor(stage0 = stage0, stage1 = stage1, key = "buck.cfg_modifiers")` using [`buck/cfg_constructor.bzl`](cfg_constructor.bzl).
- [`BUCK`](../BUCK): exports [`rustfmt.toml`](../rustfmt.toml) with `PUBLIC` visibility and defines the root `:test` `test_suite` aggregating `//{pkg}:test` for each member in `rust_members`.
- [`workspace.bzl`](../workspace.bzl): dual Starlark and TOML file declaring `rust_members`, read by Starlark `load()` calls in `BUCK` and `.bxl` files and by Python's `tomllib` via `read_workspace` in `zero/lib.py`.
- [`.watchmanconfig`](../.watchmanconfig): sets `ignore_dirs` aligned with `.gitignore` (excluding `.buckconfig.local` and glob entries such as `/result-*`, plus `.git` and `.jj`). `0 check policy` verifies alignment across `.gitignore`, `.buckconfig`, `.watchmanconfig`, and `zero/watch.py`.

## Toolchains and modes

[`buck/BUCK`](BUCK) defines local system toolchains backed by Nix-provided tools on `PATH` (see [setup](../setup.md)) and the CI execution platform:

- `cxx` (`system_cxx_toolchain`): uses `stdenv.cc` with `select()` choosing `clang` and `clang++` on `@prelude//os/constraints:macos` and `gcc` and `g++` by default (Linux) for `compiler`, `compiler_type`, `cxx_compiler`, and `linker`.
- `rust` (`system_rust_toolchain`): uses `rustc` and `clippy-driver` with `default_edition = "2021"`. Workspace lint flags live in [`buck/rules.bzl`](rules.bzl) rather than on the toolchain so vendored crates compile without workspace-only lints.
- `python_bootstrap` (`system_python_bootstrap_toolchain`) and `python` (`system_python_toolchain`): use `python3` from `PATH`.
- `test` (`noop_test_toolchain`) and `remote_test_execution` (`remote_test_execution_toolchain`): satisfy prelude test rule dependencies; with no remote execution profiles configured, tests run strictly as local subprocesses.
- `genrule` (`system_genrule_toolchain`): uses `/bin/sh` and `bash`.
- `ci_execution_platform` (`ci_execution_platform` in [`buck/platforms.bzl`](platforms.bzl)): selects the host OS and CPU constraints with local execution enabled, remote execution disabled, and both `remote_cache_enabled = True` and `allow_cache_uploads = True`; [Buildkite CI](../.buildkite/README.md) selects it via ephemeral `.buckconfig.local` to read from and populate its loopback `bazel-remote` cache.

[`buck/mode/BUCK`](mode/BUCK) defines the `:mode` constraint setting with `:debug` and `:release` constraint values and matching `:is_debug` and `:is_release` `config_setting` rules. [`buck/cfg_constructor.bzl`](cfg_constructor.bzl) wraps `@prelude//cfg/modifier:cfg_constructor.bzl` and binds the `debug` and `release` modifier aliases to `buck//mode:debug` and `buck//mode:release`, selectable with `-m debug` or `-m release`. In [`buck/rules.bzl`](rules.bzl), `_MODE_RUSTC_FLAGS` selects `-C opt-level=0` for both `buck//mode:is_debug` and `DEFAULT`, and `-C opt-level=3 -C codegen-units=1` for `buck//mode:is_release`, so un-modified invocations such as `rust-project` default to `opt-level=0`.

## First-party crate rules

[`buck/rules.bzl`](rules.bzl) provides `rust_library` and `rust_binary` (edition `2021`, `srcs = native.glob(["src/**/*.rs"])`, `CARGO_PKG_NAME` and `CARGO_PKG_VERSION = "0.1.0"` environment defaults, and `PUBLIC` visibility on the crate target), and re-exports `alias`, `format_check`, `rust_format_check`, and `rust_format_diff`. When `name != pkg_basename` and `not native.rule_exists(pkg_basename)`, both macros add a `PUBLIC` alias matching the package directory basename; `rust_binary` also links a sibling `:<basename>` or `:lib` target automatically when `lib` is `None`.

Both macros prepend `_DEFAULT_RUSTC_FLAGS`—workspace Rust and Clippy lint groups (`-W`), individual Rust and Clippy restriction lints (`-W`), allow overrides (`-A`), and `-D warnings`—before crate-specific `rustc_flags` and `_MODE_RUSTC_FLAGS`. Plain `rustc` silently ignores `clippy::*` flags, while `clippy-driver` enforces them.

Each crate macro also generates companion targets (unless already defined in the package):

- `:test`: `rust_test` over the same sources with `deps + test_deps` and `features + test_features` (when `test = True`).
- `:format-diff`: `rust_format_diff` (from [`buck/format.bzl`](format.bzl)) running `rustfmt --config-path` against `root//:rustfmt.toml` and generating `format.diff` via `diff -u` (on `rust_binary`, guarded by `format = True`).
- `:format-check`: `format_check` (from [`buck/format.bzl`](format.bzl)) failing if `format.diff` is non-empty (on `rust_binary`, guarded by `format = True`).
- `:clippy`: `rust_clippy_check` (from [`buck/clippy.bzl`](clippy.bzl)) checking `[clippy.txt]` subtargets of the crate, plus `:test[clippy.txt]` when `test and native.rule_exists("test")`; on `rust_binary`, both `:clippy` and `<name>-clippy` are guarded by `clippy = True`, naming the target `<name>-clippy` if `:clippy` already exists.
- `:lint`: alias to `:clippy` (on `rust_binary`, aliases `:clippy` whenever `native.rule_exists("clippy")` and otherwise falls back to `:<name>`).
- `:check`: alias to the crate target.

## BXL entrypoints

Three BXL modules under `buck/` run workspace checks across `rust_members` (or an optional `--target` uquery expression):

- `buck//format.bxl:check` and `buck//format.bxl:diff` ([`buck/format.bxl`](format.bxl)): validate formatting or print absolute paths to generated `format.diff` artifacts.
- `buck//clippy.bxl:check` ([`buck/clippy.bxl`](clippy.bxl)): build `:clippy` targets.
- `buck//lint.bxl:check` ([`buck/lint.bxl`](lint.bxl)): build `:lint` targets.

## Build file validation

`0 check buck` (`0 c b`, implemented in [`zero/buck.py`](../zero/buck.py)) statically validates repository `BUCK` files and `workspace.bzl` directly from the working tree (requiring neither `jj status` nor `buck2`):

- **`workspace.bzl` parity:** `rust_members` must be sorted, free of duplicates, and match all `boot/*/BUCK` packages.
- **First-party `boot/*/BUCK` files:** may contain only `load()` calls (with positional string arguments importing `rust_library`, `rust_binary`, or both from `@buck//:rules.bzl`) and `rust_library()` or `rust_binary()` calls (with keyword arguments only—no positional arguments or `**kwargs`—and a non-empty trimmed `name`). Their `deps` and `test_deps` must be sorted string-literal lists (no `select()` or `+`) referencing either a valid `//boot/<member>:<target>` (matching an existing `boot/<member>/BUCK`, with non-empty `<member>` not `.` or `..` and a non-empty `:target`) or an unversioned `vendor//:<alias>` declared in `vendor/BUCK`.
- **Vendored `vendor/BUCK` and active `vendor/**/BUCK` files:** validates `vendor/BUCK` alias declarations and sorting, active `vendor/**/BUCK` AST contracts and canonical `//:<alias>` references, and alias parity between active crates and `vendor/BUCK` (see [vendored dependencies: Buck2 integration](../vendor/README.md#buck2-integration)).

## Editor integration

[`.vscode/settings.json`](../.vscode/settings.json) sets `"rust-analyzer.checkOnSave": false` and configures `"rust-analyzer.workspace.discoverConfig"` to run `rust-project develop-json {arg}` (progress label `buck2/rust-project`), watching `BUCK`, `PACKAGE`, `workspace.bzl`, `.buckconfig`, `buck/BUCK`, `buck/cfg_constructor.bzl`, `buck/mode/BUCK`, `buck/rules.bzl`, `vendor/BUCK`, and `vendor/rules.bzl`. `rust-project` ships inside the `buck2` Nix package. Because `rust-project`'s generated `testOne` runnable targets upstream Meta `buck` flags incompatible with `buck2` and `noop_test_toolchain`, contributors run Rust tests via `0 check btest` or `buck2 test`. To inspect the generated crate graph (including `sysroot_src`, matching `develop-json`) or verify that it is acyclic from the CLI, run:

```sh
rust-project develop //boot/... --check-cycles --prefer-rustup-managed-toolchain --stdout
```
