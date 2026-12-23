# Tests

## Live Watchman subscription and incremental check loop

**Task**

Run a manual code verification of `0 watch` against the live host Watchman daemon and real `boot_shell` subprocess from the repository root (start from a clean working copy and restore all edited files at the end).

1. Confirm that the Watchman CLI and daemon are available in the environment (`watchman version`). If Watchman is unavailable or unhealthy on the host, stop and record the run as inconclusive.
2. Start `0 watch` in a controlled terminal capturing live stdout and stderr, wait for `[PASS] boot-shell-build` and the spawned `boot_shell` child process (`<boot_shell> test --watch core`, using the path resolved by `buck2 build -m debug --show-output //boot/shell:boot_shell`), and record the running `boot_shell` PID.
3. Make a valid, reversible edit to a Python file under `zero/` (for example, save a harmless formatting-neutral change to a Python module or test file so Watchman emits a change event), and wait for the resulting `watch-iteration` summary.
4. Make a valid, reversible edit to an existing `.penta` test file under `core/` and wait for the live `boot_shell` child to report its incremental test result.
5. Stop `0 watch` with `Ctrl-C` (`SIGINT`), record `0 watch`'s exit status, inspect whether the recorded `boot_shell` PID has exited, and restore every edited file so `jj --no-pager status` shows no unintended changes.

**Assert**

- `0 watch` connects to the live Watchman daemon without `Watchman error:` diagnostics, passes `[PASS] boot-shell-build`, and spawns `<boot_shell> test --watch core` from the Buck2 output directory under `buck-out/`.
- The `.py` edit triggers one timed `watch-iteration` running `py-fmt`, `py-lint`, `type`, and `ztest` as a single-process `pytest` subprocess (`pytest zero`, without `-n auto`), completing with `[PASS] watch-iteration`.
- The `.penta` edit triggers live `boot_shell` test output without re-running the `boot-shell-build` step (`buck2 build -m debug //boot/shell:boot_shell`).
- Sending `SIGINT` causes `0 watch` to exit with code `0` and terminates the recorded `boot_shell` child process with no orphan process remaining.

## Live stale boot_shell teardown and unbuilt .penta notice

**Task**

Run a manual code verification of `0 watch` subprocess teardown, unbuilt `.penta` notification, and recovery against the live host Watchman daemon from the repository root (start from a clean working copy and restore all edited files at the end).

1. Confirm that the Watchman daemon is healthy (`watchman version`). If Watchman is unavailable or unhealthy on the host, stop and record the run as inconclusive.
2. Start `0 watch` in a controlled terminal capturing live stdout and stderr, wait for `[PASS] boot-shell-build` and the running `<boot_shell> test --watch core` child process under `buck-out/`, and record that initial `boot_shell` PID.
3. Introduce a temporary, reversible Rust compilation error in a file under `boot/` (for example, insert an invalid token into `boot/shell/src/main.rs`), save it, wait for the Rust `watch-iteration` to finish, and inspect whether the initial `boot_shell` PID is still running.
4. While the Rust build remains broken, make a reversible edit to an existing `.penta` file under `core/` and observe stdout and stderr from `0 watch`.
5. Restore the modified Rust file under `boot/`, wait for the recovery `watch-iteration` to finish, and inspect whether a new `boot_shell` child process is running.
6. Stop `0 watch` with `Ctrl-C` (`SIGINT`), record `0 watch`'s exit status, inspect whether the recovered `boot_shell` child exits cleanly, and restore the touched `.penta` file so `jj --no-pager status` shows no unintended changes.

**Assert**

- After the Rust compilation error is saved, `boot-shell-build` reports `[FAIL] boot-shell-build`, the iteration reports `[FAIL] watch-iteration`, and the initial `boot_shell` PID is terminated rather than left running against stale pre-change Rust code.
- The `.penta` edit made while `boot_shell` is unbuilt prints `[test] boot_shell is not built; skipped .penta change (fix Rust build to restart)` and produces no stale `PASS` test output from `boot_shell`.
- After the Rust file is restored, `boot-shell-build` reports `[PASS] boot-shell-build` and spawns a fresh `boot_shell` child with a new PID.
- Sending `SIGINT` causes `0 watch` to exit with code `0` and terminates the recovered `boot_shell` child cleanly.
