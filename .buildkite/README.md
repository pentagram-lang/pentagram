# Buildkite CI

This directory defines Pentagram's pull-request merge-gate pipeline in Buildkite. Repository files ([`pipeline.yml`](pipeline.yml) and [`ci-check.sh`](ci-check.sh)) define the job step and execution commands, whereas external Buildkite and GitHub settings govern pipeline identity, build triggers, commit-status publishing, and cache-volume persistence.

## Pipeline identity

- **Organization:** `dan-cecile`
- **Repository:** `pentagram-lang/pentagram`
- **Pipeline:** `pentagram`
- **Default branch:** `main`

Buildkite and GitHub configure those identity bindings, pull-request and branch triggers, and commit-status reporting externally. Within the repository, [`pipeline.yml`](pipeline.yml) defines one `:nix: Check` step with key `check`, running `./.buildkite/ci-check.sh` on the `default` agent queue with `.nix-cache` and `.buck-cache` mounted in the `pentagram` cache volume.

## Execution

[`pipeline.yml`](pipeline.yml) invokes [`ci-check.sh`](ci-check.sh). The script:

1. Installs Determinate Nix v3.25.0, starts `determinate-nixd`, and verifies that the daemon becomes ready before continuing.
2. Reads the pinned `nixpkgs` URL from [`devenv.yaml`](../devenv.yaml) and builds `devenv` (`nix build --verbose --no-link --print-out-paths`), configuring `.nix-cache` as an extra substituter.
3. Builds the repository's slim CI Devenv shell (`devenv --no-tui --profile ci ... build shell`) with `.nix-cache` as a high-priority extra substituter and explicit `substituters` and `trusted-public-keys` options. That profile sets `pentagram.ci = true` in [`devenv.nix`](../devenv.nix), switching to `pentagram-rust-ci` (`minimal` Rust with `rustfmt` and `clippy`, omitting `rust-docs`, `rust-src`, and `rust-analyzer`) and `pentagram-nix-ci` (`nixfmt`, omitting `nil`), omitting `watchman` and `buildkite-cli`, and adding `bazel-remote`.
4. Copies both store outputs (`devenv` and the built CI Devenv shell) and their runtime closures into `.nix-cache` with parallel `zstd` compression immediately after the builds succeed.
5. Writes an ephemeral `.buckconfig.local` (deleted on exit and refusing to overwrite an existing file or symlink), enters `devenv --no-tui --profile ci ... shell`, starts a loopback `bazel-remote` Remote Execution API (REAPI) cache backed by `.buck-cache` on `127.0.0.1:9092` (gRPC) and `127.0.0.1:9093` (HTTP), waits until `127.0.0.1:9092` accepts TCP connections, kills any stale Buck2 daemon, runs `0 check`, then stops Buck2 and `bazel-remote` cleanly while preserving `0 check`'s exit status.

The pipeline's validation step is therefore the complete `0 check` cycle, including commit-message and history validation, as documented in [checks and tests](../zero/checks.md). Its unfiltered `zero/` and `proj/` Python suites run under `pytest-xdist` with automatic worker selection, and `pytest` reports every test duration.

## Build cache

[`pipeline.yml`](pipeline.yml) mounts both `.nix-cache` and `.buck-cache` as a Buildkite cache volume named `pentagram`.

### Nix store cache (`.nix-cache`)

Within each job, [`ci-check.sh`](ci-check.sh) addresses `$(pwd)/.nix-cache` through a temporary `/tmp` symlink so Nix's `file://` store parser handles workspace paths containing whitespace or URI-reserved characters cleanly. Before building, it passes `--extra-substituters ...?priority=10&trusted=1` to `nix build` and passes `--nix-option substituters https://cache.nixos.org/`, `--nix-option extra-substituters ...?priority=10&trusted=1`, and `--nix-option trusted-public-keys cache.nixos.org-1:6NCHdD59X431o0gWypbMrAURkbJ16ZPMQFGspcDShjY=` to `devenv`. Giving `.nix-cache` priority `10` puts it ahead of `cache.nixos.org` at priority `40`. Because the CI job runs as `root` with extra substituters, overriding `trusted-public-keys` keeps `devenv 2.4.0`'s bundled upstream Nix 2.35 from failing on post-quantum (`cnsa`) FlakeHub keys written by Determinate Nix v3.25.0 into `/etc/nix/nix.conf`. Separately, [`devenv.nix`](../devenv.nix) disables Cachix with `cachix.enable = false`. Immediately after both builds succeed and before `0 check` runs, the script copies both the `devenv` package and the CI Devenv shell store paths together with their runtime closures into `.nix-cache` using `compression=zstd&parallel-compression=true`; build-only derivation inputs outside those runtime closures are not copied.

### Buck2 action cache (`.buck-cache`)

Before running `0 check`, [`ci-check.sh`](ci-check.sh) creates `.buck-cache`, reports its size, and writes an ephemeral `.buckconfig.local` (deleted on exit and never committed) configuring:

- `[buck2] file_watcher = fs_hash_crawler` so Buck2 runs without Watchman (omitted from `--profile ci`);
- `[buck2] digest_algorithms = SHA256` and `default_allow_cache_upload = true` so Buck2 computes SHA-256 digests and uploads local action results by default;
- `[buck2_re_client]` pointing `action_cache_address`, `engine_address`, and `cas_address` at `127.0.0.1:9092` with `tls = false` and `instance_name = pentagram`; and
- `[build] execution_platforms = buck//:ci_execution_platform`, defined in [`buck/platforms.bzl`](../buck/platforms.bzl) with local execution enabled, remote execution disabled, and both `remote_cache_enabled = True` and `allow_cache_uploads = True`.

Inside the CI Devenv shell, the script launches `bazel-remote` with `--dir "$buck_cache_dir" --max_size 6 --grpc_address 127.0.0.1:9092 --http_address 127.0.0.1:9093` (capping `.buck-cache` at 6 GiB) and verifies that `127.0.0.1:9092` is listening before starting `0 check`. On both success and failure (including `SIGINT` and `SIGTERM`), the script kills the Buck2 daemon, sends `SIGTERM` to `bazel-remote` with a 5-second `SIGKILL` fallback (dumping the last 100 log lines on non-zero status or unexpected exit), removes `.buckconfig.local` and temporary log/PID files, and reports the resting `.buck-cache` size.

[`.gitignore`](../.gitignore) ignores `/.buck-cache`, `/.buckconfig.local`, and `/.nix-cache` (keeping them out of Git, Jujutsu, `fd`, and `dprint`), while [`.buckconfig`](../.buckconfig) (`[project] ignore`) and [`.watchmanconfig`](../.watchmanconfig) (`ignore_dirs`) list `.buck-cache` and `.nix-cache` but intentionally omit `.buckconfig.local` so Buck2 loads local overrides rather than ignoring them.

Whenever both builds succeed, `ci-check.sh` populates `.nix-cache` before `0 check` runs and `.buck-cache` during `0 check`. Across builds, persistence and eviction of the `pentagram` cache volume are governed externally by Buildkite's hosted cache-volume lifecycle, which commits updated volume snapshots from passing jobs, abandons volume changes from failed jobs, and evicts unused volumes under Buildkite's retention policy.

## Inspecting builds

Inspect CI builds with `bk`, provided by Devenv (`buildkite-cli` in [`devenv.nix`](../devenv.nix)) and authenticated externally (`bk configure` or `BUILDKITE_API_TOKEN`). The root [`.bk.yaml`](../.bk.yaml) sets `selected_org: dan-cecile` as the repository-local default organization for `bk`:

```text
bk build list --pipeline dan-cecile/pentagram
bk build list --pipeline dan-cecile/pentagram --branch <name>
bk build view <number> --pipeline dan-cecile/pentagram
bk build watch <number> --pipeline dan-cecile/pentagram
```

In a colocated Jujutsu checkout, `.git/HEAD` is detached ([source control: colocated Git export](../source-control.md#colocated-git-export)), so omitting `<number>` causes `bk build view` and `bk build watch` to attempt current-branch resolution and query `/v2/user` (`read_user` token scope). Select `<number>` from `bk build list`—filtering by branch or published Jujutsu bookmark with `--branch <name>` (for example, `main` or `<bookmark>`)—and pass `<number>` explicitly.
