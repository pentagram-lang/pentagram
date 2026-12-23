load(
    "@prelude//rules.bzl",
    _alias = "alias",
    _rust_binary = "rust_binary",
    _rust_library = "rust_library",
    _rust_test = "rust_test",
)
load(":clippy.bzl", _rust_clippy_check = "rust_clippy_check")
load(
    ":format.bzl",
    _format_check = "format_check",
    _rust_format_check = "rust_format_check",
    _rust_format_diff = "rust_format_diff",
)

# First-party Rust and Clippy lint flags. Order preserves precedence:
# group -W, individual -W, -A overrides, then -D warnings.
#
# Plain rustc silently ignores clippy::* flags without emitting
# unknown_lints warnings, while clippy-driver enforces them.
_DEFAULT_RUSTC_FLAGS = [
    # Rust lint groups
    "-W",
    "future_incompatible",
    "-W",
    "let_underscore",
    "-W",
    "nonstandard_style",
    "-W",
    "refining_impl_trait",
    "-W",
    "unused",
    # Clippy lint groups
    "-W",
    "clippy::pedantic",
    "-W",
    "clippy::style",
    # Individual rust lints
    "-W",
    "absolute_paths_not_starting_with_crate",
    "-W",
    "dead_code",
    "-W",
    "deprecated_in_future",
    "-W",
    "elided_lifetimes_in_paths",
    "-W",
    "explicit_outlives_requirements",
    "-W",
    "ffi_unwind_calls",
    "-W",
    "keyword_idents",
    "-W",
    "macro_use_extern_crate",
    "-W",
    "meta_variable_misuse",
    "-W",
    "missing_abi",
    "-W",
    "missing_copy_implementations",
    "-W",
    "missing_debug_implementations",
    "-W",
    "single_use_lifetimes",
    "-W",
    "trivial_casts",
    "-W",
    "trivial_numeric_casts",
    "-W",
    "unit_bindings",
    "-W",
    "unreachable_pub",
    "-W",
    "unsafe_code",
    "-W",
    "unsafe_op_in_unsafe_fn",
    "-W",
    "unused_crate_dependencies",
    "-W",
    "unused_extern_crates",
    "-W",
    "unused_import_braces",
    "-W",
    "unused_lifetimes",
    "-W",
    "unused_macro_rules",
    "-W",
    "unused_qualifications",
    "-W",
    "variant_size_differences",
    # Individual clippy restriction lints
    "-W",
    "clippy::absolute_paths",
    "-W",
    "clippy::allow_attributes",
    "-W",
    "clippy::dbg_macro",
    "-W",
    "clippy::exit",
    "-W",
    "clippy::panic_in_result_fn",
    "-W",
    "clippy::partial_pub_fields",
    "-W",
    "clippy::print_stderr",
    "-W",
    "clippy::print_stdout",
    "-W",
    "clippy::pub_without_shorthand",
    "-W",
    "clippy::self_named_module_files",
    "-W",
    "clippy::try_err",
    "-W",
    "clippy::unwrap_in_result",
    # Allow overrides (must follow group/individual -W)
    "-A",
    "clippy::missing_errors_doc",
    "-A",
    "clippy::missing_panics_doc",
    "-A",
    "clippy::module_name_repetitions",
    "-A",
    "clippy::must_use_candidate",
    "-A",
    "clippy::single_component_path_imports",
    # Fail on all remaining warnings
    "-D",
    "warnings",
]

_MODE_RUSTC_FLAGS = select({
    "DEFAULT": [
        "-C",
        "opt-level=0",
    ],
    "buck//mode:is_debug": [
        "-C",
        "opt-level=0",
    ],
    "buck//mode:is_release": [
        "-C",
        "opt-level=3",
        "-C",
        "codegen-units=1",
    ],
})

def _default_env(name, extra_env = {}):
    env = {
        "CARGO_PKG_NAME": name,
        "CARGO_PKG_VERSION": "0.1.0",
    }
    env.update(extra_env)
    return env

def rust_library(
        name,
        crate_root = "src/lib.rs",
        deps = [],
        test_deps = [],
        features = [],
        test_features = [],
        rustc_flags = [],
        env = {},
        test = True):
    crate = name.replace("-", "_")
    edition = "2021"
    srcs = native.glob(["src/**/*.rs"])

    effective_rustc_flags = _DEFAULT_RUSTC_FLAGS + rustc_flags + _MODE_RUSTC_FLAGS
    effective_env = _default_env(name, env)

    _rust_library(
        name = name,
        crate = crate,
        crate_root = crate_root,
        edition = edition,
        srcs = srcs,
        deps = deps,
        features = features,
        rustc_flags = effective_rustc_flags,
        env = effective_env,
        visibility = ["PUBLIC"],
    )

    pkg_basename = native.package_name().split("/")[-1]
    if name != pkg_basename and not native.rule_exists(pkg_basename):
        _alias(
            name = pkg_basename,
            actual = ":" + name,
            visibility = ["PUBLIC"],
        )

    if test and not native.rule_exists("test"):
        _rust_test(
            name = "test",
            crate = crate,
            crate_root = crate_root,
            edition = edition,
            srcs = srcs,
            deps = deps + test_deps,
            features = features + test_features,
            rustc_flags = effective_rustc_flags,
            env = effective_env,
        )

    if not native.rule_exists("format-diff"):
        _rust_format_diff(
            name = "format-diff",
            srcs = srcs,
            visibility = ["PUBLIC"],
        )

    if not native.rule_exists("format-check"):
        _rust_format_check(
            name = "format-check",
            diff = ":format-diff",
            visibility = ["PUBLIC"],
        )

    if not native.rule_exists("clippy"):
        clippy_targets = [":{}[clippy.txt]".format(name)]
        if test and native.rule_exists("test"):
            clippy_targets.append(":test[clippy.txt]")

        _rust_clippy_check(
            name = "clippy",
            targets = clippy_targets,
            visibility = ["PUBLIC"],
        )

    if not native.rule_exists("lint"):
        _alias(
            name = "lint",
            actual = ":clippy",
            visibility = ["PUBLIC"],
        )

    if not native.rule_exists("check"):
        _alias(
            name = "check",
            actual = ":" + name,
            visibility = ["PUBLIC"],
        )

def rust_binary(
        name,
        crate_root = "src/main.rs",
        deps = [],
        test_deps = [],
        features = [],
        test_features = [],
        rustc_flags = [],
        env = {},
        lib = None,
        test = True,
        format = True,
        clippy = True):
    crate = name.replace("-", "_")
    edition = "2021"
    srcs = native.glob(["src/**/*.rs"])
    effective_rustc_flags = _DEFAULT_RUSTC_FLAGS + rustc_flags + _MODE_RUSTC_FLAGS
    effective_env = _default_env(name, env)

    effective_deps = list(deps)
    if lib:
        if lib not in effective_deps:
            effective_deps.append(lib)
    elif lib == None:
        pkg_basename = native.package_name().split("/")[-1]
        for plib in [":" + pkg_basename, ":lib"]:
            target_name = plib.lstrip(":")
            if target_name != name and native.rule_exists(target_name):
                if plib not in effective_deps:
                    effective_deps.append(plib)
                break

    _rust_binary(
        name = name,
        crate = crate,
        crate_root = crate_root,
        edition = edition,
        srcs = srcs,
        deps = effective_deps,
        features = features,
        rustc_flags = effective_rustc_flags,
        env = effective_env,
        visibility = ["PUBLIC"],
    )

    pkg_basename = native.package_name().split("/")[-1]
    if name != pkg_basename and not native.rule_exists(pkg_basename):
        _alias(
            name = pkg_basename,
            actual = ":" + name,
            visibility = ["PUBLIC"],
        )

    if test and not native.rule_exists("test"):
        _rust_test(
            name = "test",
            crate = crate,
            crate_root = crate_root,
            edition = edition,
            srcs = srcs,
            deps = effective_deps + test_deps,
            features = features + test_features,
            rustc_flags = effective_rustc_flags,
            env = effective_env,
        )

    if format and not native.rule_exists("format-diff"):
        _rust_format_diff(
            name = "format-diff",
            srcs = srcs,
            visibility = ["PUBLIC"],
        )

    if format and not native.rule_exists("format-check"):
        _rust_format_check(
            name = "format-check",
            diff = ":format-diff",
            visibility = ["PUBLIC"],
        )

    if clippy:
        clippy_target_name = "clippy" if not native.rule_exists("clippy") else "{}-clippy".format(name)
        clippy_targets = [":{}[clippy.txt]".format(name)]
        if test and native.rule_exists("test"):
            clippy_targets.append(":test[clippy.txt]")

        _rust_clippy_check(
            name = clippy_target_name,
            targets = clippy_targets,
            visibility = ["PUBLIC"],
        )

    if not native.rule_exists("lint"):
        _alias(
            name = "lint",
            actual = ":clippy" if native.rule_exists("clippy") else ":" + name,
            visibility = ["PUBLIC"],
        )

    if not native.rule_exists("check"):
        _alias(
            name = "check",
            actual = ":" + name,
            visibility = ["PUBLIC"],
        )

alias = _alias
format_check = _format_check
rust_format_check = _rust_format_check
rust_format_diff = _rust_format_diff
