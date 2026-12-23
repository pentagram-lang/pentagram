# Watch mode

`0 watch` (`0 w`) and `0 --watch` (`0 -w`, which cannot be combined with a subcommand) monitor repository changes through Watchman and run incremental check plans.

## Startup and event stream

On startup, `PywatchmanSession` opens a `pywatchman.client(timeout=5.0)`, queries Watchman `watch-project` for the resolved repository root, and reads Watchman's initial `clock`. It then creates one subscription (`pentagram-watch`) starting from that clock and maps `relative_path` to `relative_root` when returned.

The subscription excludes `IGNORED_DIRS` (`.git`, `.jj`, `.tmp`, `.devenv`, `.nix-cache`, `.pytest_cache`, `.ruff_cache`, `__pycache__`, `target`, `target-analyzer`, and `result`) and `vendor/*/**` (matched with `includedotfiles: True`). Path normalization also drops `vendor/<snapshot>/...` paths via `is_vendor_snapshot_path`. Top-level files in `vendor/` (such as `vendor/README.md` and `vendor/dup.toml`) still trigger checks. Queued socket PDUs are coalesced via `select.select` with a bounded drain of `_MAX_DRAIN_PDUS` (`256`) calls per batch.

Payload parsing validates subscription responses strictly. Each payload must be a dict, `canceled` raises `WatchmanError('Watchman subscription cancelled.')`, and any non-null `files` field must be a list whose elements are strings or dicts with a string `name`. Watchman connection, command, protocol, or cancellation errors write `Watchman error: ...` to stderr and exit `1`.

After subscribing, `0 watch` runs `cargo build --offline --locked -p boot_shell` (`boot-shell-build`). When that build succeeds, it starts `target/debug/boot_shell test --watch core`. If spawning `boot_shell` raises `OSError`, `0 watch` writes `Watch error: ...` to stderr; during startup, `0 watch` leaves no running `boot_shell` child (`shell = None`) and enters the watch loop, and during a `watch-iteration`, it fails `watch-iteration`.

## Check plans

Non-ignored file events run sequentially inside a timed `watch-iteration` without short-circuiting on check failures:

| Changed path                      | Steps run                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `.py`                             | `ruff format --check` (`py-fmt`), `ruff check` (`py-lint`), and `ty check` (`type`). Adds single-process `pytest` without pytest-xdist workers for `zero/` `.py` files (`ztest`) and `proj/` `.py` files (`ptest`).                                                                                                                                                                                                                                                      |
| `.md`                             | `dprint check` (`dprint`) and `<sys.executable> -m zero check doc` (`doc-lint`), using the live-filtered `repo_files` inventory (`exclude_vendor_snapshots=True`) from [checks and tests: file inventory](checks.md#file-inventory).                                                                                                                                                                                                                                     |
| `.json`, `.toml`                  | `dprint check` (`dprint`), deduplicated when combined with `.md`.                                                                                                                                                                                                                                                                                                                                                                                                        |
| `.nix`                            | `nixfmt --check` (`nix-fmt`) across non-ignored repository `.nix` files from the `repo_files`-backed `nix_files` inventory (`exclude_vendor_snapshots=True`).                                                                                                                                                                                                                                                                                                            |
| `.rs`, `Cargo.toml`, `Cargo.lock` | `cargo fmt -- --check` (`rust-fmt`), `cargo clippy --offline --locked --all-targets --all-features -- -D warnings` (`clippy`), `cargo --config 'build.rustflags=["-D", "warnings"]' test --offline --locked -- -Z unstable-options --report-time` (`btest`; `.cargo/config.toml` caps non-workspace dependency lints with `--cap-lints allow`), and `cargo build --offline --locked -p boot_shell` (`boot-shell-build`). `Cargo.toml` also triggers `dprint` as `.toml`. |

When `nix_files(repo)` raises `ZeroError` for a batch containing `.nix` changes, `0 watch` writes `Error: <err>` to stderr, emits `[FAIL] nix-fmt`, still runs any other planned steps in the batch, fails `watch-iteration`, and stays alive watching.

## Boot shell lifecycle

When `rust_changed` is true and `boot-shell-build` succeeds, `0 watch` stops any running `boot_shell` child and spawns a fresh one. When `boot-shell-build` fails, `0 watch` stops any running `boot_shell` child (calling `terminate()`, waiting up to 2 seconds, then `kill()` if needed) before failing the iteration so stale results cannot run against pre-change Rust code.

While running, `boot_shell` monitors `.penta` files under `core/` through its own Watchman subscription and prints per-test `PASS` and `FAIL` lines outside `watch-iteration` status. If a running `boot_shell` child exits (for example, on Watchman cancellation or an I/O error), `0 watch` reaps it and logs `[test] boot_shell watcher exited (code <n>)`.

When no `boot_shell` child is currently running, the most recent `boot-shell-build` in the current `0 watch` session succeeded, and no Rust or Cargo manifest/lockfile change occurred in the same batch, the next non-ignored `.penta` change restarts `boot_shell` directly without re-running `cargo build`. If a non-ignored `.penta` file changes while `boot_shell` is not built and no Rust or Cargo manifest/lockfile change occurred in the same batch, `0 watch` logs `[test] boot_shell is not built; skipped .penta change (fix Rust build to restart)`. Pressing `Ctrl-C` stops `boot_shell`, closes the Watchman session, and exits `0`.

## Coverage limits

Compared to `0 check --skip-commit`, `0 watch` omits `0 check policy` (`repo-policy`) and `0 check vendor` (`vendor`). It also does not re-run language, lint, type, or documentation checks when `.gitignore`, tool configuration files (such as `pyproject.toml` or `rustfmt.toml`, which trigger only `dprint`), or non-Markdown link or companion targets change.

## Verification boundary

Automated tests in `zero/watch_test.py` stub `PywatchmanSession` and `SubprocessShellWatcher` to verify planning and control flow deterministically. Live Watchman daemon protocol behaviour (including `client.tport.sock`) and real `boot_shell` subprocess lifecycle behaviour are verified through the manual live-probe contract in [`watch.test.md`](watch.test.md).
