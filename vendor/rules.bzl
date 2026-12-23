load(
    "@prelude//rules.bzl",
    _alias = "alias",
    _genrule = "genrule",
    _rust_library = "rust_library",
)
load("@prelude//rust/proc_macro_alias.bzl", _rust_proc_macro_alias = "rust_proc_macro_alias")

VENDOR_RUSTC_FLAGS = [
    "--cap-lints=allow",
]

_ASCII_DIGITS = "0123456789"
_SAFE_OUT_DIR_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"

def _is_ascii_digits(text):
    if not text:
        return False
    for ch in text.elems():
        if ch not in _ASCII_DIGITS:
            return False
    return True

def _version_parts(version):
    core = version.split("+", 1)[0].split("-", 1)[0]
    parts = core.split(".")
    if len(parts) != 3 or not all([_is_ascii_digits(p) for p in parts]):
        fail("Expected semver version X.Y.Z, got {}".format(version))
    return parts[0], parts[1], parts[2]

def _shell_single_quote(text):
    return "'" + text.replace("'", "'\"'\"'") + "'"

def _validate_out_dir_filename(rel_path):
    if not rel_path or rel_path in (".", "..") or "/" in rel_path:
        fail("Invalid out_dir_files path: {}".format(rel_path))
    for ch in rel_path.elems():
        if ch not in _SAFE_OUT_DIR_CHARS:
            fail("Invalid character {} in out_dir_files path: {}".format(repr(ch), rel_path))

def rust_library(
        name,
        version,
        edition = "2021",
        crate = None,
        crate_root = "src/lib.rs",
        srcs = None,
        extra_srcs = [],
        deps = [],
        named_deps = {},
        features = [],
        rustc_flags = [],
        env = {},
        proc_macro = False,
        out_dir_files = {},
        **kwargs):
    if "visibility" in kwargs:
        fail("Cannot override 'visibility' in vendor rust_library; all vendored crates are PUBLIC.")

    major, minor, patch = _version_parts(version)
    effective_crate = name.replace("-", "_") if crate == None else crate
    effective_srcs = (native.glob(["src/**/*.rs"]) if srcs == None else srcs) + extra_srcs

    effective_env = {
        "CARGO_PKG_NAME": name,
        "CARGO_PKG_VERSION": version,
        "CARGO_PKG_VERSION_MAJOR": major,
        "CARGO_PKG_VERSION_MINOR": minor,
        "CARGO_PKG_VERSION_PATCH": patch,
    }
    effective_env.update(env)

    if out_dir_files:
        out_name = "{}-out".format(name)
        cmds = ['mkdir -p "$OUT"']
        for rel_path in sorted(out_dir_files.keys()):
            _validate_out_dir_filename(rel_path)
            cmds.append("printf '%s' {} > \"$OUT\"/{}".format(
                _shell_single_quote(out_dir_files[rel_path]),
                _shell_single_quote(rel_path),
            ))
        _genrule(
            name = out_name,
            out = "out",
            cmd = " && ".join(cmds),
        )
        effective_env["OUT_DIR"] = "$(location :{})".format(out_name)

    lib_name = name
    if proc_macro:
        lib_name = "_{}".format(name)
        _rust_proc_macro_alias(
            name = name,
            actual_exec = ":{}".format(lib_name),
            actual_plugin = ":{}".format(lib_name),
            visibility = ["PUBLIC"],
        )

    _rust_library(
        name = lib_name,
        crate = effective_crate,
        crate_root = crate_root,
        edition = edition,
        srcs = effective_srcs,
        deps = deps,
        named_deps = named_deps,
        features = features,
        rustc_flags = VENDOR_RUSTC_FLAGS + rustc_flags,
        env = effective_env,
        proc_macro = proc_macro,
        visibility = ["PUBLIC"],
        **kwargs
    )

def alias(name, actual):
    _alias(
        name = name,
        actual = actual,
        visibility = ["PUBLIC"],
    )
