# Lint

Within [quality](README.md), lint enforces mechanical formatting, static compiler rules, static type checking, code hygiene, and repository invariants that tools can decide reliably from files without execution. The command plane keeps these checks separate so each result names what it observed: `0 check fmt` validates formatting across all configured languages, `0 check lint` runs static linters, `0 check type` enforces Python type checking, `0 check policy` scans repository naming and agent-path invariants, `0 check doc` validates documentation structure, and `0 check vendor` validates vendored Cargo snapshots, `vendor/dup.toml`, hygiene, offline manifest closure, and SPDX licences. Both complete check cycles run all six static checks alongside the test suites; `0 check --skip-commit` skips commit-message and history validation, while `0 check` includes them.

Passing lint establishes that files satisfy mechanical formatting rules, static checks, and baseline compiler invariants. It does not establish that code satisfies its runtime contracts, handles unexpected inputs, or remains easy to reason about and change safely. [Criteria](criteria.md) governs the complete quality judgement; lint provides the initial, least expensive tier of evidence.

Not every check inspects the working tree the same way: `0 check policy`, `0 check doc`, and the Nix formatting step in `0 check fmt` and `0 fix fmt` discover working-tree files through `fd` (`repo_files`; see [checks and tests: file inventory](../../zero/checks.md#file-inventory)), alongside `0 check lint`, `0 check type`, `cargo fmt`, `ruff format`, `dprint`, and the test suites, which also inspect the working tree directly. By contrast, `0 check vendor` (when `.git` exists, via its untracked-file scan under `vendor/` using `git ls-files -z -o -- vendor`), `0 check commit`, `0 check history`, and `0 check changelog` read exported Git state. In a colocated Jujutsu checkout, run `jj status` under [source control: colocated Git export](../../source-control.md#colocated-git-export) before grouped `0 check` or any Git-backed check (`vendor`, `commit`, `history`, or `changelog`) so Jujutsu snapshots the working copy and updates exported Git state.

## Command plane integration

The [command plane](../../zero/README.md) owns the operational commands, flags, and inventory filters for these checks. For routine authoring, `0 fix` runs `0 fix lint` followed by `0 fix fmt` and aborts on the first failing step ([launcher and layout: fixes and boot shell](../../zero/launcher.md#fixes-and-boot-shell)). For incremental feedback on saved files, `0 watch` triggers checks selectively by changed file extension and the exact `Cargo.toml` and `Cargo.lock` basenames ([watch mode](../../zero/watch-mode.md)). For full validation, `0 check` runs `fmt`, `lint`, `type`, `policy`, `doc`, `vendor`, and all four test suites alongside `commit` and `history`, while `0 check --skip-commit` omits the commit and history checks ([checks and tests](../../zero/checks.md)); [documentation lint](../../doc/quality/lint.md) defines the `0 check doc` rules.

## Follow lint rules

Always follow a lint rule unless the code genuinely requires an exception. When a lint rule is wrong for the repository, fix or configure the rule globally instead of overriding it locally. Local overrides are legitimate only when the global rule is sound and the specific site has a concrete reason to depart from it.

Keep every legitimate local override narrow, explicit, and justified in place so readers can see why the exception applies. In Rust, prefer `#[expect(...)]` over `#[allow(...)]` so the compiler fails automatically once a refactor removes the underlying condition, preventing stale suppressions from lingering in the codebase.

Promote active warnings to errors in command-plane checks so diagnostics never accumulate into ignored noise. At the same time, recognize that static linters have mechanical blind spots—for example, Rust restriction lints that inspect direct calls in a function body without traversing nested closures, or path lints with permissive segment limits—so [criteria](criteria.md) and code review remain essential alongside passing lint.

## Rust

Rust code structure follows [functional programming](../style/fn.md), [partitioning](../style/part.md), [expression style](../style/expr.md), [type](type.md), and [error handling](err.md). Structs and enums serve as transparent data records when callers compose fields directly, and as sealed [type: opaque types](type.md#opaque-types) whenever invariants depend on controlled construction or transformation. Complex logic lives in standalone composable functions alongside ergonomic methods—for example, constructors, inspectors, and functional transformations—without adopting OOP inheritance or mutable object graphs. Inline comments and contract documentation follow [expression style: document contracts and justify comments](../style/expr.md#document-contracts-and-justify-comments).

[`Cargo.toml`](../../Cargo.toml) configures `[workspace.lints.rust]` and `[workspace.lints.clippy]` at `"warn"` level rather than `"deny"` directly in the manifest. [`.cargo/config.toml`](../../.cargo/config.toml) sets `[net] offline = true` (including for `cargo fixit` in `0 fix lint`), enables `[unstable] profile-rustflags = true`, and caps non-workspace dependency lints via `[profile.dev.package."*"] rustflags = ["--cap-lints", "allow"]`. The command plane promotes every workspace warning to an error by passing `-- -D warnings` to `cargo clippy --offline --locked --all-targets --all-features` in `0 check lint`, `0 fix lint`, and `0 watch`, and passing `--config 'build.rustflags=["-D", "warnings"]'` to `cargo test --offline --locked` in `0 check btest` and `0 watch` `btest`. Clippy's `pedantic`, `cargo`, and `style` suites are enabled wholesale alongside targeted compiler lints and Clippy restrictions. Together they enforce selected slices of five quality areas without replacing review for the broader standards:

- **Compiler safety and API hygiene (`[workspace.lints.rust]`):** Enables the `future_incompatible`, `let_underscore`, `nonstandard_style`, `refining_impl_trait`, and `unused` groups together with targeted compiler warnings in `Cargo.toml`—for example, `unsafe_code`, `unsafe_op_in_unsafe_fn`, `ffi_unwind_calls`, `missing_copy_implementations`, `missing_debug_implementations`, `elided_lifetimes_in_paths`, `explicit_outlives_requirements`, `meta_variable_misuse`, and `unit_bindings`.

- **Numeric and conversion checks:** `trivial_casts`, `trivial_numeric_casts`, and `pedantic` cast lints (for example, `cast_possible_truncation`, `cast_possible_wrap`, `cast_sign_loss`, `cast_lossless`, and `cast_precision_loss`) flag many redundant or lossy conversions. `Cargo.toml` does not enable `clippy::as_conversions` or `clippy::arithmetic_side_effects`; checked arithmetic and broader lossless conversion contracts remain governed by [type: strict primitives and explicit conversions](type.md#strict-primitives-and-explicit-conversions) and review.

- **Mechanical sympathy:** `variant_size_differences`, default `clippy::perf` lints (for example, `unnecessary_to_owned`), and `clippy::pedantic` lints (for example, `trivially_copy_pass_by_ref`) catch selected layout bloat and avoidable copies, while broader memory layout and allocation discipline belongs to [performance](../performance/README.md).

- **Explicit failure contracts and crash boundaries:** Under [error handling: data, errors, and crashes](err.md#data-errors-and-crashes), operational failures and untrusted external inputs return domain data or typed `Result` errors, whereas violated internal invariants must crash immediately so corrupted state cannot propagate. `Cargo.toml` enables `clippy::exit`, `clippy::try_err`, `clippy::panic_in_result_fn`, and `clippy::unwrap_in_result` to catch accidental panics, unwraps, and process exits in fallible code. That configuration carries two practical limits: when a `Result`-returning function intentionally asserts an internal invariant, justify the crash with a narrow `#[expect(...)]` attribute; conversely, because `panic_in_result_fn` and `unwrap_in_result` inspect direct calls inside the function body without looking into nested closures (including immediately invoked closures) or called helpers, review remains necessary to catch unguarded `.unwrap()` or `.expect()` calls on operational errors hidden inside closures.

- **Subtractive cleanliness and visibility:** `dead_code`, `unused`, `unreachable_pub`, `unused_crate_dependencies`, `clippy::allow_attributes`, `clippy::dbg_macro`, `clippy::print_stderr`, `clippy::print_stdout`, `clippy::partial_pub_fields`, `clippy::pub_without_shorthand`, and `clippy::self_named_module_files` reject obvious development residue, unverified `#[allow(...)]` suppressions, and inconsistent visibility. Compiler reachability alone cannot detect dead `pub` APIs or code kept alive only by tests; verify removals against live non-test callers under [subtractive design: verify removals](../../rm/README.md#verify-removals).

`Cargo.toml` leaves `missing_docs` at its rustc default (`allow`) and explicitly allows `missing_errors_doc`, `missing_panics_doc`, `module_name_repetitions`, `must_use_candidate`, `multiple_crate_versions`, and `single_component_path_imports` under `[workspace.lints.clippy]`. The documentation lints remain unenabled because contract documentation and inline comments are governed by [expression style: document contracts and justify comments](../style/expr.md#document-contracts-and-justify-comments) and [criteria](criteria.md) rather than a blanket mechanical requirement on every Rust item. Module-name repetition supports clear singular type names, `must_use_candidate` avoids redundant attribute noise, and the remaining allowances are deliberate workspace exceptions.

[`nix/rust.nix`](../../nix/rust.nix) provides the nightly Rust toolchain (`rust-bin.nightly.latest.default`), enabling `unstable_features = true` in [`rustfmt.toml`](../../rustfmt.toml). `rustfmt.toml` targets `edition = "2021"` with `style_edition = "2024"`, enforcing a 75-character `max_width`, two-space indentation (`tab_spaces = 2`), Unix line endings, single-block item-level imports (`group_imports = "One"`, `imports_granularity = "Item"`), and normalized formatting details (such as `reorder_impl_items`, `normalize_doc_attributes`, `spaces_around_ranges`, `trailing_semicolon`, `hex_literal_case = "Lower"`, and field-init and `?` shorthands).

Import practices combine mechanical checks with review conventions. `rustfmt` enforces single-block item-level imports, `rustc` (`absolute_paths_not_starting_with_crate`) enforces `crate::`-rooted absolute paths, and `clippy::absolute_paths` flags long inline qualified paths inside bodies. Because `clippy::absolute_paths` uses Clippy's default `absolute-paths-max-segments` of `2`, two-segment inline paths (for example, `std::mem` or `crate::foo`) pass mechanically without triggering a lint. Importing specific items rather than intermediate modules, preferring `use crate::...` over relative navigation, and reserving `use super::*;` strictly for shadow test modules remain review conventions.

When a Rust module has automated shadow tests (placed beside `<stem>.rs` as `<stem>_test.rs` under [repository policy](#repository-policy)), declare them from the subject module with `#[cfg(test)] #[path = "<stem>_test.rs"] mod <stem>_test;`.

## Python

The command plane (`zero/`) and project subsystem (`proj/`) target Python 3.13 (`requires-python = "==3.13.*"`, `target-version = "py313"`) and are configured in [`pyproject.toml`](../../pyproject.toml).

`ruff format` enforces `line-length = 75`, `indent-width = 2`, `indent-style = "space"`, `quote-style = "single"`, and `line-ending = "lf"`.

`ruff check` scans Python implementation and test files from the repository root without broad or test-specific ignores (excluding `vendor` via `extend-exclude = ["vendor"]` in [`pyproject.toml`](../../pyproject.toml)), reporting parse errors alongside seven selected rule families:

- **Errors (`E`):** Enforces standard pycodestyle error rules.
- **Pyflakes (`F`):** Detects undefined names, unused imports, duplicate arguments, and related code errors.
- **Isort (`I`):** Enforces deterministic import grouping and alphabetical ordering.
- **Bugbear (`B`):** Detects common error-prone Python patterns.
- **Pyupgrade (`UP`):** Requires idiomatic syntax supported by Python 3.13.
- **Ruff (`RUF`):** Enforces Ruff-specific correctness and maintenance rules.
- **Annotations (`ANN`):** Establishes the mechanical annotation floor required by [type: the ceiling and floor of type safety](type.md#the-ceiling-and-floor-of-type-safety) in gradually typed Python—requiring explicit parameter and return annotations and rejecting dynamic `Any` (`ANN401`) so unstructured boundary values enter as `object` and pass through explicit narrowing parsers before reaching typed domain code.

`0 check type` runs `ty check --python <sys.prefix> --error-on-warning` over the `[tool.ty.src]` roots (`zero/` and `proj/`, covering both implementation and test modules under `[tool.ty.environment]` `python-version = "3.13"`, `root = ["."]`). Ruff's `ANN` rules enforce complete signatures, while `ty` checks that values and calls satisfy them, promoting warnings to errors via `--error-on-warning` so diagnostics cannot accumulate silently.

Run `0 fix lint` to apply safe automated `ruff check --fix` corrections, including import ordering.

Automated Python shadow tests live beside `<stem>.py` as `<stem>_test.py` under [repository policy](#repository-policy). `[tool.pytest.ini_options]` in `pyproject.toml` configures function-based test discovery across `zero/` and `proj/` with `python_files = ["*_test.py"]` and `python_classes = []`.

## Markdown, JSON, and TOML

[`dprint.json`](../../dprint.json) governs formatting for Markdown, JSON, and TOML through `dprint check` (`0 check fmt` and `0 watch`) and `dprint fmt` (`0 fix fmt`). `dprint.json` enables top-level `"incremental": true`, sets `"excludes": ["vendor/*/"]` (so vendored snapshot directories are skipped while top-level `vendor/` files such as `vendor/README.md` and `vendor/dup.toml` remain formatted), and omits `"plugins"`: the `pentagram-dprint` wrapper in Devenv ([`nix/rust.nix`](../../nix/rust.nix); see [setup](../../setup.md)) supplies `dprint-plugin-json`, `dprint-plugin-markdown`, and `dprint-plugin-toml` offline via `--plugins`, so an unwrapped host `dprint` will not load them.

Each of the three plugin sections (`"json"`, `"markdown"`, and `"toml"`) sets `lineWidth = 75` and `newLineKind = "lf"`. JSON adds `indentWidth = 2`, `useTabs = false`, and `trailingCommas = "jsonc"`. Markdown sets `textWrap = "never"` so prose remains soft-wrapped without manual line breaks. TOML adds `indentWidth = 2`, `useTabs = false`, and `cargo.applyConventions = true`.

Structural Markdown checks—heading hierarchy, unique heading identifiers, local links, link text consistency, documentation indexes, and `.test.md` companion structure—are governed by [documentation lint](../../doc/quality/lint.md) and enforced by `0 check doc`.

## Nix

Repository packages, development environments, and toolchain dependencies live in `devenv.yaml`, `devenv.nix`, and `nix/*.nix`.

Across all non-ignored `.nix` files outside `vendor/<snapshot>/...` discovered through `fd` (`repo_files`, filtered to existing non-symlink regular files on disk), `nixfmt --check` validates formatting without modifying files during `0 check fmt` and `0 watch`, while `0 fix fmt` runs `nixfmt` to format them.

## Repository policy

`zero/repo_policy.py` enforces repository-wide path and naming invariants during `0 check policy` and both complete `0 check` cycles. It rejects prohibited agent instruction files and directories (including inside `vendor/<snapshot>/...`), directory components containing `test` (case-insensitive), and invalid `test` filenames (exempting `vendor/<snapshot>/...` from the `test` directory and filename rules); [repository policy](../../zero/policy.md) owns the exact banned names, filename grammar, and file-inventory filter.

Shadow-test placement is governed by [partitioning: scales](../style/part.md#scales) and [test: design judgement](tst.md#design-judgement) rather than a blanket mandate on every implementation file: when a Rust or Python module has automated shadow tests, place them beside `<stem>.<subj_ext>` as `<stem>_test.<lang_ext>` (for example, `shell_test.rs` beside `shell.rs` or `cli_test.py` beside `cli.py`).

Keep repository agent configuration in approved repository locations rather than prohibited working-tree files or directories. Any remaining operator-level configuration must satisfy the provider-specific ambient-state preflight rules owned by [agent launchers](../../zero/agent/README.md).
