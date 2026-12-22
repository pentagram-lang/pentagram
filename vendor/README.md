# Vendored dependencies

This directory stores upstream Git snapshots for the third-party Rust crates used by Pentagram's bootstrap workspace, enabling offline, locked Cargo builds without registry or Git fetches. Each snapshot adds `.vendor.toml`, strips forbidden metadata and agent files, and permits only minimal manifest normalizations when needed. Every snapshot follows the contract enforced by [`zero/vendor.py`](../zero/vendor.py) and checked by `0 check vendor` (alias `0 c v`).

## Layout and active closure

Each immediate child snapshot directory uses the form `<name>-<version>`, split at the first `-[0-9]` boundary with a non-empty name and version and no leading dot. The only permitted top-level non-directory entries in `vendor/` are this `README.md` and [`dup.toml`](dup.toml); symlinks and hidden directories are rejected at the top level.

Only third-party crates in Pentagram's active [`boot/`](../boot/README.md) Cargo feature closure are vendored. Because `cargo metadata --locked --offline --format-version=1` runs without `--filter-platform`, the active closure spans target-conditional crates for all target platforms present in `Cargo.lock`, not only the host OS. Optional dependencies behind disabled features remain intentionally unvendored until those features are enabled. Snapshot directories that supply no active package reported by `cargo metadata` are unused and must be removed.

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

## Cargo integration and manifest normalization

Root [`Cargo.toml`](../Cargo.toml) sets `exclude = ["vendor"]` under `[workspace]` so vendored crates and monorepos stay outside the workspace. Root `[workspace.dependencies]` declares crates.io version requirements redirected via `[patch.crates-io]` alongside local workspace-member path dependencies; entries may not specify `git`, `registry`, or paths resolving outside the repository, into `vendor/`, or to a directory lacking `Cargo.toml`.

Root `[patch.crates-io]` maps every active vendored crate one-to-one (unique `(name, version)` identity and unique target manifest) to a local `vendor/` path. Patch entries may not use `git` or `registry` sources or go unused; each entry must specify a non-empty string `path` resolving to a crate directory inside `vendor/` with a `[package]` table whose `version` is a string or `{ workspace = true }`, and if an entry sets `package`, its value must match the target manifest's `[package].name`.

Workspace member manifests (`boot/*/Cargo.toml`, and root `Cargo.toml` if it declares package dependencies) may declare only local path dependencies resolving inside the repository to a directory containing `Cargo.toml`, or declared `workspace = true` dependencies. Active vendored packages reported by `cargo metadata` (not inactive manifests inside monorepo snapshots) may retain upstream version declarations for Cargo patching and upstream `workspace = true` declarations, may not specify `git` or `registry` sources, and must keep every path dependency resolving inside the repository to a directory containing `Cargo.toml`. These rules apply across `dependencies`, `dev-dependencies`, `build-dependencies`, and target-scoped equivalents.

`0 check vendor` (`zero/vendor.py`) rejects any non-null `source` entry in [`Cargo.lock`](../Cargo.lock) or `cargo metadata` output (not only registry or Git sources) and verifies that `Cargo.lock` matches the exact `(name, version)` package set reported by `cargo metadata`.

[`.cargo/config.toml`](../.cargo/config.toml) configures `[net] offline = true`, `[unstable] profile-rustflags = true`, and `[profile.dev.package."*"] rustflags = ["--cap-lints", "allow"]`. `[net] offline = true` applies to all Cargo invocations in the repository (including `cargo fixit` in `0 fix lint`), while `[profile.dev.package."*"]` caps non-workspace dependency lints in the `dev` profile and profiles that inherit from it (such as `test`), not in `--release` or `bench` profiles. Dependency-resolving Cargo commands invoked by `zero/` (`build`, `clippy`, `metadata`, `run`, and `test`) also pass `--offline` and `--locked` explicitly.

Upstream Rust source remains unmodified. Minimal manifest normalizations in vendored `Cargo.toml` files—such as dropping unused features that would pull in duplicate or unneeded crates, removing Git-sourced `dev-dependencies`, or aligning a missing upstream version bump—are permitted only when necessary to keep the closure single-version and offline-valid.

## Hygiene and Jujutsu tracking

Strip `.git`, `.gitattributes`, `.gitmodules`, and prohibited agent files and directories anywhere under `vendor/`: `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `CLAUDE.local.md`, `CODEX.md`, `GEMINI.md`, `SKILL.md`, `.agents`, `.claude`, `.codex`, and `.gemini`.

No ignored or untracked files may remain under `vendor/`. When `.git` exists, `0 check vendor` runs `git ls-files -z -o -- vendor` (via `git_ls_untracked`), which reports both ignored and non-ignored untracked files under `vendor/`, and rejects every reported path. When adding or updating a snapshot whose upstream commit includes files exceeding Jujutsu's default size threshold or matched by an upstream `.gitignore`, track them explicitly with `jj file track --include-ignored vendor/<name>-<version>`.

## Licence compliance and validation

Every active vendored crate must declare a valid SPDX `license` expression in Cargo metadata. `zero/vendor.py` normalizes `/` to `OR`, parses `AND`, `OR`, `WITH`, and parentheses, and verifies that the expression is satisfied by its permissive allowlist. An `OR` expression passes when at least one branch is allowed; it does not validate unknown identifiers on non-selected `OR` branches.

- Single licences: `0BSD`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `BSL-1.0`, `CC0-1.0`, `ISC`, `MIT`, `MIT-0`, `Unicode-3.0`, `Unicode-DFS-2016`, `Unlicense`, and `Zlib`.
- Exceptions: `Apache-2.0 WITH LLVM-exception`.

Run `0 check vendor` (alias `0 c v`) to validate layout, provenance, `dup.toml`, hygiene, licence compliance, Cargo closure, and `Cargo.lock`. It also runs as part of grouped `0 check` (see [checks and tests](../zero/checks.md)). In a colocated Jujutsu checkout, run `jj status` before `0 check vendor` or grouped `0 check` so exported Git index state reflects newly tracked files.
