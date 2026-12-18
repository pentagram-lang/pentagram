# Lint

Within [quality](README.md), lint enforces mechanical formatting, static compiler rules, static type checking, code hygiene, and repository invariants that tools can decide reliably from files without execution. The command plane keeps these checks separate so each result names what it observed: `0 check fmt` validates formatting across all configured languages, `0 check lint` runs static linters, `0 check type` enforces Python type checking, `0 check policy` scans repository naming and agent-path invariants, and `0 check doc` validates documentation structure. Both complete check cycles run all five static checks alongside the test suites; `0 check --skip-commit` skips commit-message and history validation, while `0 check` includes them.

Passing lint establishes that files satisfy mechanical formatting rules, static checks, and baseline compiler invariants. It does not establish that code satisfies its runtime contracts, handles unexpected inputs, or remains easy to reason about and change safely. [Criteria](criteria.md) governs the complete quality judgement; lint provides the initial, least expensive tier of evidence.

Not every check inspects the working tree the same way: `0 check policy`, `0 check doc`, and the Nix formatting step in `0 check fmt` and `0 fix fmt` discover files through Git's inventory, and `0 check commit` and `0 check history` read exported Git state, whereas `0 check lint`, `0 check type`, `cargo fmt`, `ruff format`, `dprint`, and the test suites inspect the working tree directly. In a colocated Jujutsu checkout, run `jj status` under [source control: working copy](../../source-control.md#working-copy) before grouped `0 check` or any Git-backed check so Jujutsu snapshots the working copy and updates exported Git state.

## Command plane integration

The [command plane](../../zero/README.md) provides automated commands to format files, apply mechanical fixes, and validate every static rule:

- `0 fix` runs `0 fix fmt` followed by `0 fix lint`, aborting on the first failing step.
- `0 fix fmt` formats files across Rust (`cargo fmt`), Python (`ruff format`), Markdown, JSON, and TOML (`dprint fmt`), and non-ignored Nix files (`nixfmt`).
- `0 fix lint [PACKAGE]` runs `ruff check --fix` across Python and `cargo fixit --clippy` followed by `cargo clippy --all-targets --all-features -- -D warnings` across Rust (optionally scoped to `PACKAGE`).
- `0 check fmt` validates formatting across Rust, Python, Markdown, JSON, TOML, and non-ignored Nix files without modifying files or short-circuiting.
- `0 check lint [PACKAGE]` runs `ruff check` and `cargo clippy --all-targets --all-features -- -D warnings` (optionally scoped to `PACKAGE`) without modifying files or short-circuiting.
- `0 check type` runs `ty` static type checking over all first-party Python code in `zero/` and `proj/`.
- `0 check policy` runs `zero/repo_policy.py` across the Git inventory.
- `0 check doc` runs `zero/doc_lint.py` to enforce the Markdown rules in [documentation lint](../../doc/quality/lint.md).
- `0 check --skip-commit` runs `fmt`, `lint`, `type`, `policy`, `doc`, and all four test suites (`ztest`, `ptest`, `btest`, and `test`) without validating commit messages or history.
- `0 check` runs the complete verification suite, adding `0 check commit` and `0 check history` (`cog check`).

Contributors use `0 fix` for routine authoring, `0 watch` for incremental validation on saved files, and `0 check --skip-commit` before sharing work. `0 watch` triggers formatters, linters, type checks, documentation lint, and test suites selectively by changed file extension, while omitting `0 check policy` and not re-running language, lint, type, or documentation checks for tool-configuration changes (such as `pyproject.toml`, `rustfmt.toml`, or `.gitignore`) or non-Markdown link or companion targets (see the [command plane](../../zero/README.md) for full watch rules).

## Follow lint rules

Always follow a lint rule unless the code genuinely requires an exception. When a lint rule is wrong for the repository, fix or configure the rule globally instead of overriding it locally. Local overrides are legitimate only when the global rule is sound and the specific site has a concrete reason to depart from it.

Keep every legitimate local override narrow, explicit, and justified in place so readers can see why the exception applies. In Rust, prefer `#[expect(...)]` over `#[allow(...)]` so the compiler fails automatically once a refactor removes the underlying condition, preventing stale suppressions from lingering in the codebase.

Promote active warnings to errors in command-plane checks so diagnostics never accumulate into ignored noise. At the same time, recognize that static linters have mechanical blind spots—for example, Rust restriction lints that inspect direct calls in a function body without traversing nested closures, or path lints with permissive segment limits—so [criteria](criteria.md) and code review remain essential alongside passing lint.

## Rust

Rust code structure follows [functional programming](../style/fn.md), [partitioning](../style/part.md), [expression style](../style/expr.md), [type](type.md), and [error handling](err.md). Structs and enums serve as transparent data records when callers compose fields directly, and as sealed [type: opaque types](type.md#opaque-types) whenever invariants depend on controlled construction or transformation. Complex logic lives in standalone composable functions alongside ergonomic methods—for example, constructors, inspectors, and functional transformations—without adopting OOP inheritance or mutable object graphs. Inline comments and contract documentation follow [expression style: document contracts and justify comments](../style/expr.md#document-contracts-and-justify-comments).

[`Cargo.toml`](../../Cargo.toml) configures `[workspace.lints.rust]` and `[workspace.lints.clippy]` at `"warn"` level rather than `"deny"` directly in the manifest. The command plane promotes every warning to an error by passing `-- -D warnings` to `cargo clippy --all-targets --all-features` in `0 check lint`, `0 fix lint`, and `0 watch` (`0 check btest` currently runs `cargo test` without `-D warnings`). Clippy's `pedantic`, `cargo`, and `style` suites are enabled wholesale alongside targeted compiler lints and Clippy restrictions. Together they enforce selected slices of five quality areas without replacing review for the broader standards:

- **Compiler safety and API hygiene (`[workspace.lints.rust]`):** Enables the `future-incompatible`, `let-underscore`, `nonstandard-style`, `refining-impl-trait`, and `unused` groups together with targeted compiler warnings in `Cargo.toml`—for example, `unsafe-code`, `unsafe-op-in-unsafe-fn`, `ffi-unwind-calls`, `missing-copy-implementations`, `missing-debug-implementations`, `elided-lifetimes-in-paths`, `explicit-outlives-requirements`, `meta-variable-misuse`, and `unit-bindings`.

- **Numeric and conversion checks:** `trivial-casts`, `trivial-numeric-casts`, and `pedantic` cast lints (for example, `cast_possible_truncation`, `cast_possible_wrap`, `cast_sign_loss`, `cast_lossless`, and `cast_precision_loss`) flag many redundant or lossy conversions. `Cargo.toml` does not enable `clippy::as_conversions` or `clippy::arithmetic_side_effects`; checked arithmetic and broader lossless conversion contracts remain governed by [type: strict primitives and explicit conversions](type.md#strict-primitives-and-explicit-conversions) and review.

- **Mechanical sympathy:** `variant-size-differences`, default `clippy::perf` lints (for example, `unnecessary_to_owned`), and `clippy::pedantic` lints (for example, `trivially_copy_pass_by_ref`) catch selected layout bloat and avoidable copies, while broader memory layout and allocation discipline belongs to [performance](../performance/README.md).

- **Explicit failure contracts and crash boundaries:** Under [error handling: data, errors, and crashes](err.md#data-errors-and-crashes), operational failures and untrusted external inputs return domain data or typed `Result` errors, whereas violated internal invariants must crash immediately so corrupted state cannot propagate. `Cargo.toml` enables `clippy::exit`, `clippy::try_err`, `clippy::panic_in_result_fn`, and `clippy::unwrap_in_result` to catch accidental panics, unwraps, and process exits in fallible code. That configuration carries two practical limits: when a `Result`-returning function intentionally asserts an internal invariant, justify the crash with a narrow `#[expect(...)]` attribute; conversely, because `panic_in_result_fn` and `unwrap_in_result` inspect direct calls inside the function body without looking into nested closures (including immediately invoked closures) or called helpers, review remains necessary to catch unguarded `.unwrap()` or `.expect()` calls on operational errors hidden inside closures.

- **Subtractive cleanliness and visibility:** `dead-code`, `unused`, `unreachable-pub`, `unused-crate-dependencies`, `clippy::allow_attributes`, `clippy::dbg_macro`, `clippy::print_stderr`, `clippy::print_stdout`, `clippy::partial_pub_fields`, `clippy::pub_without_shorthand`, and `clippy::self_named_module_files` reject obvious development residue, unverified `#[allow(...)]` suppressions, and inconsistent visibility. Compiler reachability alone cannot detect dead `pub` APIs or code kept alive only by tests; verify removals against live non-test callers under [subtractive design: verify removals](../../rm/README.md#verify-removals).

`Cargo.toml` leaves `missing-docs` at its rustc default (`allow`) and explicitly allows `missing_errors_doc`, `missing_panics_doc`, `module_name_repetitions`, `must_use_candidate`, `multiple_crate_versions`, and `single_component_path_imports` under `[workspace.lints.clippy]`. The documentation lints remain unenabled because contract documentation and inline comments are governed by [expression style: document contracts and justify comments](../style/expr.md#document-contracts-and-justify-comments) and [criteria](criteria.md) rather than a blanket mechanical requirement on every Rust item. Module-name repetition supports clear singular type names, `must_use_candidate` avoids redundant attribute noise, and the remaining allowances are deliberate workspace exceptions.

[`nix/rust.nix`](../../nix/rust.nix) provides the nightly Rust toolchain (`rust-bin.nightly.latest.default`), enabling `unstable_features = true` in [`rustfmt.toml`](../../rustfmt.toml). `rustfmt.toml` targets `edition = "2021"` with `style_edition = "2024"`, enforcing a 75-character `max_width`, two-space indentation (`tab_spaces = 2`), Unix line endings, single-block item-level imports (`group_imports = "One"`, `imports_granularity = "Item"`), and normalized formatting details (such as `reorder_impl_items`, `normalize_doc_attributes`, `spaces_around_ranges`, `trailing_semicolon`, `hex_literal_case = "Lower"`, and field-init and `?` shorthands).

Import practices combine mechanical checks with review conventions. `rustfmt` enforces single-block item-level imports, `rustc` (`absolute-paths-not-starting-with-crate`) enforces `crate::`-rooted absolute paths, and `clippy::absolute_paths` flags long inline qualified paths inside bodies. Because `clippy::absolute_paths` uses Clippy's default `absolute-paths-max-segments` of `2`, two-segment inline paths (for example, `std::mem` or `crate::foo`) pass mechanically without triggering a lint. Importing specific items rather than intermediate modules, preferring `use crate::...` over relative navigation, and reserving `use super::*;` strictly for shadow test modules remain review conventions.

When a Rust module has automated shadow tests (placed beside `<stem>.rs` as `<stem>_test.rs` under [repository policy](#repository-policy)), declare them from the subject module with `#[cfg(test)] #[path = "shell_test.rs"] mod shell_test;`.

## Python

The command plane (`zero/`) and project subsystem (`proj/`) target Python 3.13 (`requires-python = "==3.13.*"`, `target-version = "py313"`) and are configured in [`pyproject.toml`](../../pyproject.toml).

`ruff format` enforces `line-length = 75`, `indent-width = 2`, `indent-style = "space"`, `quote-style = "single"`, and `line-ending = "lf"`.

`ruff check` scans Python implementation and test files from the repository root without broad or test-specific ignores, reporting parse errors alongside seven selected rule families:

- **Errors (`E`):** Enforces standard pycodestyle error rules.
- **Pyflakes (`F`):** Detects undefined names, unused imports, duplicate arguments, and related code errors.
- **Isort (`I`):** Enforces deterministic import grouping and alphabetical ordering.
- **Bugbear (`B`):** Detects common error-prone Python patterns.
- **Pyupgrade (`UP`):** Requires idiomatic syntax supported by Python 3.13.
- **Ruff (`RUF`):** Enforces Ruff-specific correctness and maintenance rules.
- **Annotations (`ANN`):** Establishes the mechanical annotation floor required by [type: the ceiling and floor of type safety](type.md#the-ceiling-and-floor-of-type-safety) in gradually typed Python—requiring explicit parameter and return annotations and rejecting dynamic `Any` (`ANN401`) so unstructured boundary values enter as `object` and pass through explicit narrowing parsers before reaching typed domain code.

`0 check type` runs `ty check --python <sys.prefix>` over the `[tool.ty.src]` roots (`zero/` and `proj/`, covering both implementation and test modules under `[tool.ty.environment]` `python-version = "3.13"`, `root = ["."]`). Ruff's `ANN` rules enforce complete signatures, while `ty` checks that values and calls satisfy them. Promoting `ty` warnings to errors (for example, via `--error-on-warning`) is the target standard so warnings cannot accumulate silently; `zero/cli.py` currently invokes `ty check --python <sys.prefix>` without `--error-on-warning` and fails on type errors.

Run `0 fix lint` to apply safe automated `ruff check --fix` corrections, including import ordering.

Automated Python shadow tests live beside `<stem>.py` as `<stem>_test.py` under [repository policy](#repository-policy). `[tool.pytest.ini_options]` in `pyproject.toml` configures function-based test discovery across `zero/` and `proj/` with `python_files = ["*_test.py"]` and `python_classes = []`.

## Markdown, JSON, and TOML

[`dprint.json`](../../dprint.json) governs formatting for Markdown, JSON, and TOML through `dprint check` (`0 check fmt` and `0 watch`) and `dprint fmt` (`0 fix fmt`). `dprint.json` enables top-level `"incremental": true` and omits `"plugins"`: the `pentagram-dprint` wrapper in `.#default` ([`nix/rust.nix`](../../nix/rust.nix); see [setup](../../setup.md)) supplies `dprint-plugin-json`, `dprint-plugin-markdown`, and `dprint-plugin-toml` offline via `--plugins`, so an unwrapped host `dprint` will not load them.

Each of the three plugin sections (`"json"`, `"markdown"`, and `"toml"`) sets `lineWidth = 75` and `newLineKind = "lf"`. JSON adds `indentWidth = 2`, `useTabs = false`, and `trailingCommas = "jsonc"`. Markdown sets `textWrap = "never"` so prose remains soft-wrapped without manual line breaks. TOML adds `indentWidth = 2`, `useTabs = false`, and `cargo.applyConventions = true`.

Structural Markdown checks—heading hierarchy, unique heading identifiers, local links, link text consistency, documentation indexes, and `.test.md` companion structure—are governed by [documentation lint](../../doc/quality/lint.md) and enforced by `0 check doc`.

## Nix

Repository packages, development environments, and toolchain dependencies live in `flake.nix` and `nix/*.nix`.

Across all non-ignored `.nix` files discovered through the Git inventory (filtered to existing non-symlink regular files on disk), `nixfmt --check` validates formatting without modifying files during `0 check fmt` and `0 watch`, while `0 fix fmt` runs `nixfmt` to format them.

## Repository policy

`zero/repo_policy.py` enforces repository-wide path and naming invariants during standalone `0 check policy` and both complete `0 check` cycles (see [command plane: repository policy](../../zero/README.md#repository-policy)).

The policy scanner inspects repository files using Git's inventory (tracked files and untracked files not ignored by Git) filtered to paths present on disk (`os.path.lexists`), skipping paths deleted in the working copy while retaining broken symbolic links. It rejects unauthorized agent configurations, private memory, ambient harness instructions, and invalid `test` paths:

- **Banned file names:** `AGENTS.md`, `AGENTS.override.md`, `CLAUDE.md`, `CLAUDE.local.md`, and `GEMINI.md`.
- **Banned directory names:** `.agents`, `.claude`, `.codex`, and `.gemini`.
- **Test directory names:** Any directory component containing `test` (case-insensitive; use `tst` when testing is the subject, per [partitioning: scales](../style/part.md#scales)).
- **Test filenames:** Any file basename containing `test` (case-insensitive) must have the form `<stem>_test.<comp_ext>` or `<stem>.test.<comp_ext>` alongside a non-test sibling `<stem>.<subj_ext>` in the same directory, with non-empty `<stem>`, `<comp_ext>`, and `<subj_ext>` containing neither `.` nor case-insensitive `test`.

Shadow-test placement is governed by [partitioning: scales](../style/part.md#scales) and [test: engineering judgement](tst.md#engineering-judgement) rather than a blanket mandate on every implementation file: when a Rust or Python module has automated shadow tests, place them beside `<stem>.<subj_ext>` as `<stem>_test.<lang_ext>` (for example, `shell_test.rs` beside `shell.rs` or `cli_test.py` beside `cli.py`).

Ambient instruction files and agent-specific scratch directories must not exist in the working tree. Contributors must keep repository agent configuration in approved repository locations; any remaining operator-level configuration must satisfy [command plane: launcher contract](../../zero/README.md#launcher-contract), because `0 agent` preflights reject ambient operator-level instruction files, standalone skills, memories, enabled plugins, and enabled MCP servers.
