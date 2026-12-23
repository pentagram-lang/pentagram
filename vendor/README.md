# Vendored dependencies

This directory stores upstream Git snapshots for the third-party Rust crates used by Pentagram's bootstrap crates, enabling offline Buck2 builds without registry or Git fetches. Each snapshot adds `.vendor.toml`, strips forbidden metadata and agent files, and provides Buck2 build definitions using [`rules.bzl`](rules.bzl). Every snapshot follows the provenance, hygiene, reachability, and licence contract enforced by [`zero/vendor.py`](../zero/vendor.py) (`0 check vendor`, alias `0 c v`), while [`zero/buck.py`](../zero/buck.py) (`0 check buck`, alias `0 c b`) validates `vendor/BUCK` and active `vendor/**/BUCK` build files.

## Layout and active closure

Each immediate child snapshot directory uses the form `<name>-<version>`, split at the first `-[0-9]` boundary with a non-empty name and version and no leading dot. The only permitted top-level non-directory entries in `vendor/` are this `README.md`, [`dup.toml`](dup.toml), [`BUCK`](BUCK), and [`rules.bzl`](rules.bzl); symlinks and hidden directories are rejected at the top level.

Only third-party crates in Pentagram's active Linux and macOS [`boot/`](../boot/README.md) Buck2 closure are vendored. Optional and platform-specific dependencies behind inactive targets remain intentionally unvendored until needed. For example, `blake3` builds its pure-Rust implementation (`features = ["pure", "std"]`, with `x86_64` cfg flags via `select()`), and `rustix` selects `//:linux-raw-sys` and the matching platform `--cfg` flags between `@prelude//os/constraints:macos` and Linux (`DEFAULT`).

Reachability is determined by `buck2 uquery 'deps(//boot/..., 100, target_deps() + exec_deps())'`. Snapshot directories that supply no target reachable from `//boot/...` are unused and must be removed.

## Snapshot provenance

Every snapshot directory must contain a regular (non-symlink) `.vendor.toml` file at its root. It must declare strictly two keys: `url` (a non-empty trimmed string naming the upstream Git repository URL) and `ref` (a 40-character lowercase hex commit SHA).

```toml
url = "https://github.com/example/project"
ref = "0123456789abcdef0123456789abcdef01234567"
```

## Duplicate policy

Dependencies must be normalized to a single snapshot directory per `<name>` prefix whenever possible. [`dup.toml`](dup.toml) tracks any remaining duplicates under integer `version = 1`; only `version` and `duplicate` are valid top-level keys, and the ledger currently declares zero `[[duplicate]]` entries.

When multiple snapshots must share a `<name>` prefix, add a `[[duplicate]]` table in `dup.toml` with strictly four keys: `name` (a non-empty trimmed string matching the duplicated prefix), `snapshots` (a list of at least two unique strings matching the exact duplicated snapshot directory names), `consumers` (a non-empty list of non-empty trimmed strings), and `justification` (at least 20 trimmed characters and not containing the phrase `"minor vendored source changes needed"`, matched as a case-insensitive substring). Entries may not repeat or name non-duplicated groups, and every duplicated snapshot group must have a matching entry.

```toml
version = 1

# [[duplicate]]
# name = "example-crate"
# snapshots = ["example-crate-1.2.3", "example-crate-2.0.0"]
# consumers = ["consumer-a-0.1.0: ^1.2.0", "consumer-b-0.2.0: ^2.0.0"]
# justification = "Concrete technical blocker explaining why normalization is not currently feasible."
```

## Buck2 integration

[`rules.bzl`](rules.bzl) defines the two rules used across `vendor/`:

- `rust_library`: requires `name` and semver `version` (`X.Y.Z`, stripping optional `-<prerelease>` and `+<build>` suffixes before requiring three non-empty ASCII-digit components) and rejects `visibility` overrides so every vendored crate stays `PUBLIC`. It defaults `edition = "2021"`, `crate` to `name` with `-` replaced by `_`, `crate_root = "src/lib.rs"`, and `srcs` to `native.glob(["src/**/*.rs"])` (plus `extra_srcs`). It prepends `--cap-lints=allow` to `rustc_flags`, sets `CARGO_PKG_NAME`, `CARGO_PKG_VERSION`, `CARGO_PKG_VERSION_MAJOR`, `CARGO_PKG_VERSION_MINOR`, and `CARGO_PKG_VERSION_PATCH` (overridable via `env`), materializes flat files listed in `out_dir_files` through a `{name}-out` genrule bound to `OUT_DIR` (accepting only flat safe filenames using `[A-Za-z0-9._-]`, excluding empty names, `.`, and `..`), and for `proc_macro = True` defines the library as `_{name}` behind a `rust_proc_macro_alias` named `{name}` (wiring both `actual_exec` and `actual_plugin`).
- `alias`: wraps Buck2's `alias` with `PUBLIC` visibility.

[`BUCK`](BUCK) contains only `load("//:rules.bzl", "alias")` and sorted `alias(name = ..., actual = ...)` declarations mapping every active vendored crate to its target. When a crate name contains `-`, `BUCK` declares both the hyphenated alias and its `_` form.

An active vendored `BUCK` file is one whose first non-empty, non-comment line starts with `load("//:rules.bzl"` (or single-quoted `load('//:rules.bzl'`). Untouched upstream `BUCK` files that do not load `//:rules.bzl` (for example, the non-Pentagram `BUCK` files under `vendor/watchman-0.9.0/`) are skipped; symlinked `BUCK` files inside snapshots are rejected.

Active vendored `BUCK` files may contain only `load()` (importing `rust_library` from `//:rules.bzl`) and `rust_library()` calls with keyword arguments (no positional arguments, no `**kwargs`, and no `visibility`). For `deps`, `features`, `extra_srcs`, and `rustc_flags`, each individual string-literal list (and each `select()` branch list literal, with string-literal keys and no nested `select()` or `+` inside a branch) must be sorted; `+` concatenation is allowed at the top level. `named_deps` must be a dictionary literal of string keys and string values. Dependency references in `deps` and `named_deps` must use the canonical unversioned `//:<alias>` form declared in `vendor/BUCK`, except direct `//<snapshot>...:<target>` references to snapshots listed in a `dup.toml` `[[duplicate]]` entry with at least two distinct existing snapshot directories (rejecting empty, `.`, or `..` segments and missing or empty `:target`). `0 check buck` validates `vendor/BUCK`, active `vendor/**/BUCK`, and alias parity alongside first-party `boot/*/BUCK` and `workspace.bzl` (see [build system: build file validation](../buck/README.md#build-file-validation)).

Upstream Rust source remains unmodified. Upstream `Cargo.toml` files remain inside snapshot directories solely as version and licence evidence for validation.

## Hygiene and Jujutsu tracking

Strip `.git`, `.gitattributes`, `.gitmodules`, and prohibited agent files and directories anywhere under `vendor/`: `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `CLAUDE.local.md`, `CODEX.md`, `GEMINI.md`, `SKILL.md`, `.agents`, `.claude`, `.codex`, and `.gemini`.

No ignored or untracked files may remain under `vendor/`. When `.git` exists, `0 check vendor` runs `git ls-files -z -o -- vendor` (via `git_ls_untracked`), which reports both ignored and non-ignored untracked files under `vendor/`, and rejects every reported path. When adding or updating a snapshot whose upstream commit includes files exceeding Jujutsu's default size threshold or matched by an upstream `.gitignore`, track them explicitly with `jj file track --include-ignored vendor/<name>-<version>`.

## Licence compliance and validation

Every active vendored crate must keep a regular (non-symlink) upstream `Cargo.toml` beside its active `BUCK` file (without escaping the snapshot directory). Its `[package].version` must match the `BUCK` `version` attribute, and its `[package].license` must be a valid SPDX expression; both fields support `{ workspace = true }` inheritance resolved by walking parent directories up to the snapshot root for `[workspace.package]`.

`zero/vendor.py` normalizes `/` to `OR`, parses `AND`, `OR`, `WITH`, and parentheses, and verifies that the expression is satisfied by its permissive allowlist. An `OR` expression passes when at least one branch is allowed; it does not validate unknown identifiers on non-selected `OR` branches.

- Single licences: `0BSD`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `BSL-1.0`, `CC0-1.0`, `ISC`, `MIT`, `MIT-0`, `Unicode-3.0`, `Unicode-DFS-2016`, `Unlicense`, and `Zlib`.
- Exceptions: `Apache-2.0 WITH LLVM-exception`.

Run `0 check vendor` (alias `0 c v`) to validate layout and `.vendor.toml` provenance, `dup.toml`, hygiene and `git_ls_untracked`, Buck2 uquery reachability, and upstream `Cargo.toml` version and SPDX licence compliance, and run `0 check buck` (alias `0 c b`) to validate `vendor/BUCK`, active `vendor/**/BUCK`, and alias parity. Both also run as part of grouped `0 check` (see [checks and tests](../zero/checks.md)). In a colocated Jujutsu checkout, run `jj status` before `0 check vendor` or grouped `0 check` so exported Git index state reflects newly tracked files.
