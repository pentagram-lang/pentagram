# Command plane

The command plane (`zero/`) is Pentagram's repository CLI, exposed on `PATH` as `0` and `zero` and anchored to the enclosing checkout. Contributors and CI use it to format the repository (`0 fix`), run validation checks and test suites (`0 check`), drive incremental local feedback (`0 watch`), and launch the bootstrap shell (`0 run`); it also mounts `0 proj` for the project system and `0 agent` for preflighted coding-agent sessions.

## Checks and tests

[Checks and tests](checks.md) documents every `0 check` subcommand, the `fd`-backed file inventory, diagnostic casing, and the Python test runner. Use it when running validation steps or diagnosing check failures.

## Watch mode

[Watch mode](watch-mode.md) specifies Watchman-driven incremental checks under `0 watch` and `0 --watch`, including check plans, `boot_shell` lifecycle handling, and coverage limits. Read it when running continuous local feedback or changing watch behaviour.

## Repository policy

[Repository policy](policy.md) defines the `0 check policy` scan against prohibited agent paths, `test` directory names, malformed test companions, and ignore-file drift across `.gitignore`, `.buckconfig`, `.watchmanconfig`, and `zero/watch.py`. Consult it when adding or naming files and directories or updating ignore lists.

## Agent launchers

[Agent launchers](agent/README.md) documents the `zero/agent/` package, configured model targets, passthrough and permission-bypass contracts, and provider-specific ambient-state preflights. Read it before launching or configuring AGY, Codex, or Claude harnesses.

## Launcher and layout

[Launcher and layout](launcher.md) defines the `zero/` package boundaries, the Nix wrapper and CLI entry contracts, `0 fix` and `0 run`, and how `0 proj` is mounted. Read it when invoking `0` directly, modifying the launcher, or tracing module ownership.
