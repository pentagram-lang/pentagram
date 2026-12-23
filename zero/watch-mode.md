# Watch mode

`0 watch` (`0 w`) and `0 --watch` (`0 -w`, which cannot be combined with a subcommand) monitor repository changes through Watchman and run incremental check plans.

## Startup and event stream

On startup, `PywatchmanSession` opens a `pywatchman.client(timeout=5.0)`, queries Watchman `watch-project` for the resolved repository root, and reads Watchman's initial `clock`. It then creates one subscription (`pentagram-watch`) starting from that clock and maps `relative_path` to `relative_root` when returned.

The subscription excludes `IGNORED_DIRS` (`.buck-cache`, `.buckconfig.local`, `.buckd`, `.devenv`, `.git`, `.jj`, `.nix-cache`, `.pytest_cache`, `.ruff_cache`, `.tmp`, `__pycache__`, `buck-out`, and `result`; `0 check policy` verifies alignment with `.gitignore`) and `vendor/*/**` (matched with `includedotfiles: True`). Path normalization also drops `vendor/<snapshot>/...` paths via `is_vendor_snapshot_path`. Top-level files in `vendor/` (such as `vendor/README.md`, `vendor/dup.toml`, `vendor/BUCK`, and `vendor/rules.bzl`) still trigger checks. Queued socket PDUs are coalesced via `select.select` with a bounded drain of `_MAX_DRAIN_PDUS` (`256`) calls per batch.

Payload parsing validates subscription responses strictly. Each payload must be a dict, `canceled` raises `WatchmanError('Watchman subscription cancelled.')`, and any non-null `files` field must be a list whose elements are strings or dicts with a string `name`. Watchman connection, command, protocol, or cancellation errors write `Watchman error: ...` to stderr and exit `1`.

After subscribing, `0 watch` runs `buck2 build -m debug //boot/shell:boot_shell` (`boot-shell-build`). When that build succeeds, `SubprocessShellWatcher` resolves the binary path via `buck2 build -m debug --show-output //boot/shell:boot_shell` (`resolve_boot_shell_bin`) and spawns `<bin_path> test --watch core` directly. If resolving or spawning `boot_shell` raises `OSError` or `ZeroError`, `0 watch` writes `Watch error: ...` to stderr; during startup, `0 watch` leaves no running `boot_shell` child (`shell = None`) and enters the watch loop, and during a `watch-iteration`, it fails `watch-iteration`.

## Check plans

Non-ignored file events run sequentially inside a timed `watch-iteration` without short-circuiting on check failures:

| Changed path                         | Steps run                                                                                                                                                                                                                                                                                                           |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `.py`                                | `ruff format --check` (`py-fmt`), `ruff check` (`py-lint`), and `ty check` (`type`). Adds single-process `pytest` without pytest-xdist workers for `zero/` `.py` files (`ztest`) and `proj/` `.py` files (`ptest`).                                                                                                 |
| `.md`                                | `dprint check` (`dprint`) and `<sys.executable> -m zero check doc` (`doc-lint`), using the live-filtered `repo_files` inventory (`exclude_vendor_snapshots=True`) from [checks and tests: file inventory](checks.md#file-inventory).                                                                                |
| `.json`, `.toml`                     | `dprint check` (`dprint`), deduplicated when combined with `.md`.                                                                                                                                                                                                                                                   |
| `.nix`                               | `nixfmt --check` (`nix-fmt`) across non-ignored repository `.nix` files from the `repo_files`-backed `nix_files` inventory (`exclude_vendor_snapshots=True`).                                                                                                                                                       |
| `BUCK`, `PACKAGE`, `.bzl`, `.bxl`    | `buildifier -mode=check -- <paths>` (`starlark-fmt`) for `BUCK`, `PACKAGE`, and `.bzl` files, and `buildifier -mode=check -type=bzl -- <paths>` (`starlark-bxl-fmt`) for `.bxl` files, from `starlark_files(repo)`. Also triggers the Rust checks below (`buck-fmt`, `buck-lint`, `btest`, and `boot-shell-build`). |
| `.rs`, `.buckconfig`, `rustfmt.toml` | `buck2 bxl -m debug buck//format.bxl:check` (`buck-fmt`), `buck2 bxl -m debug buck//clippy.bxl:check` (`buck-lint`), `buck2 test -m debug //boot/...` (`btest`), and `buck2 build -m debug //boot/shell:boot_shell` (`boot-shell-build`). `rustfmt.toml` also triggers `dprint` as `.toml`.                         |

When `nix_files(repo)` raises `ZeroError` for a batch containing `.nix` changes, or `starlark_files(repo)` raises `ZeroError` for a batch containing Starlark changes, `0 watch` writes `Error: <err>` to stderr, emits `[FAIL] nix-fmt` and/or `[FAIL] starlark-fmt`, still runs any other planned steps in the batch (including `boot-shell-build` when `rust_changed` is true), fails `watch-iteration`, and stays alive watching.

## Boot shell lifecycle

When `rust_changed` is true and `boot-shell-build` succeeds, `0 watch` stops any running `boot_shell` child and spawns a fresh one. When `boot-shell-build` fails, `0 watch` stops any running `boot_shell` child (calling `terminate()`, waiting up to 2 seconds, then `kill()` if needed) before failing the iteration so stale results cannot run against pre-change Rust code.

While running, `boot_shell` monitors `.penta` files under `core/` through its own Watchman subscription and prints per-test `PASS` and `FAIL` lines outside `watch-iteration` status. If a running `boot_shell` child exits (for example, on Watchman cancellation or an I/O error), `0 watch` reaps it and logs `[test] boot_shell watcher exited (code <n>)`.

When no `boot_shell` child is currently running, the most recent `boot-shell-build` in the current `0 watch` session succeeded, and no Rust, Starlark, `.buckconfig`, or `rustfmt.toml` change occurred in the same batch, the next non-ignored `.penta` change restarts `boot_shell` directly without re-running `boot-shell-build`. If a non-ignored `.penta` file changes while `boot_shell` is not built and no `rust_changed` file changed in the same batch, `0 watch` logs `[test] boot_shell is not built; skipped .penta change (fix Rust build to restart)`. Pressing `Ctrl-C` stops `boot_shell`, closes the Watchman session, and exits `0`.

## Coverage limits

Compared to `0 check --skip-commit`, `0 watch` omits `0 check policy` (`repo-policy`), `0 check buck` (`buck`), and `0 check vendor` (`vendor`). It also skips changes under `vendor/<snapshot>/...` (including Pentagram-authored `vendor/**/BUCK` files), and does not re-run language, lint, type, or documentation checks when `.gitignore`, `.watchmanconfig` (which has no `.json` suffix, so it does not trigger `dprint` in watch mode), `pyproject.toml` (which triggers only `dprint`), or non-Markdown link or companion targets change.

## Verification boundary

Automated tests in `zero/watch_test.py` stub `PywatchmanSession` and `SubprocessShellWatcher` to verify planning and control flow deterministically. Live Watchman daemon protocol behaviour (including `client.tport.sock`) and real `boot_shell` subprocess lifecycle behaviour are verified through the manual live-probe contract in [`watch.test.md`](watch.test.md).
