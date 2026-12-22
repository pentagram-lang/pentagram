# Buildkite CI

This directory defines Pentagram's pull-request merge-gate pipeline in Buildkite. Repository files ([`pipeline.yml`](pipeline.yml) and [`ci-check.sh`](ci-check.sh)) define the job step and execution commands, whereas external Buildkite and GitHub settings govern pipeline identity, build triggers, commit-status publishing, and cache-volume persistence.

## Pipeline identity

- **Organization:** `dan-cecile`
- **Repository:** `pentagram-lang/pentagram`
- **Pipeline:** `pentagram`
- **Default branch:** `main`

Buildkite and GitHub configure those identity bindings, pull-request and branch triggers, and commit-status reporting externally. Within the repository, [`pipeline.yml`](pipeline.yml) defines one `:nix: Check` step with key `check`, running `./.buildkite/ci-check.sh` on the `default` agent queue with `.nix-cache` mounted as the `pentagram` cache volume.

## Execution

[`pipeline.yml`](pipeline.yml) invokes [`ci-check.sh`](ci-check.sh). The script:

1. Installs Determinate Nix v3.25.0, starts `determinate-nixd`, and verifies that the daemon becomes ready before continuing.
2. Reads the pinned `nixpkgs` URL from [`devenv.yaml`](../devenv.yaml) and builds `devenv` (`nix build --verbose --no-link --print-out-paths`), configuring `.nix-cache` as an extra substituter.
3. Builds the repository's Devenv shell (`devenv --no-tui ... build shell`) with `.nix-cache` as a high-priority extra substituter and explicit `substituters` and `trusted-public-keys` options.
4. Copies both store outputs (`devenv` and the built Devenv shell) and their runtime closures into `.nix-cache` with parallel `zstd` compression immediately after the builds succeed.
5. Runs `devenv --no-tui ... shell -- 0 check`.

The pipeline's validation step is therefore the complete `0 check` cycle, including commit-message and history validation, as documented in [checks and tests](../zero/checks.md). Its unfiltered `zero/` and `proj/` Python suites run under `pytest-xdist` with automatic worker selection, and `pytest` reports every test duration.

## Build cache

[`pipeline.yml`](pipeline.yml) mounts `.nix-cache` as a Buildkite cache volume named `pentagram`. Within each job, [`ci-check.sh`](ci-check.sh) addresses `$(pwd)/.nix-cache` through a temporary `/tmp` symlink so Nix's `file://` store parser handles workspace paths containing whitespace or URI-reserved characters cleanly. Before building, it passes `--extra-substituters ...?priority=10&trusted=1` to `nix build` and passes `--nix-option substituters https://cache.nixos.org/`, `--nix-option extra-substituters ...?priority=10&trusted=1`, and `--nix-option trusted-public-keys cache.nixos.org-1:6NCHdD59X431o0gWypbMrAURkbJ16ZPMQFGspcDShjY=` to `devenv`. Giving `.nix-cache` priority `10` puts it ahead of `cache.nixos.org` at priority `40`. Because the CI job runs as `root` with extra substituters, overriding `trusted-public-keys` keeps `devenv 2.4.0`'s bundled upstream Nix 2.35 from failing on post-quantum (`cnsa`) FlakeHub keys written by Determinate Nix v3.25.0 into `/etc/nix/nix.conf`. Separately, [`devenv.nix`](../devenv.nix) disables Cachix with `cachix.enable = false`. Immediately after both builds succeed and before `0 check` runs, the script copies both the `devenv` package and the Devenv shell store paths together with their runtime closures into `.nix-cache` using `compression=zstd&parallel-compression=true`; build-only derivation inputs outside those runtime closures are not copied.

Whenever both builds succeed, `ci-check.sh` populates `.nix-cache` before `0 check` runs. Across builds, persistence and eviction of the `pentagram` cache volume are governed externally by Buildkite's hosted cache-volume lifecycle, which commits updated volume snapshots from passing jobs, abandons volume changes from failed jobs, and evicts unused volumes under Buildkite's retention policy.

## Inspecting builds

Inspect CI builds with `bk`, provided by Devenv (`buildkite-cli` in [`devenv.nix`](../devenv.nix)) and authenticated externally (`bk configure` or `BUILDKITE_API_TOKEN`). The root [`.bk.yaml`](../.bk.yaml) sets `selected_org: dan-cecile` as the repository-local default organization for `bk`:

```text
bk build list --pipeline dan-cecile/pentagram
bk build list --pipeline dan-cecile/pentagram --branch <name>
bk build view <number> --pipeline dan-cecile/pentagram
bk build watch <number> --pipeline dan-cecile/pentagram
```

In a colocated Jujutsu checkout, `.git/HEAD` is detached ([source control: colocated Git export](../source-control.md#colocated-git-export)), so omitting `<number>` causes `bk build view` and `bk build watch` to attempt current-branch resolution and query `/v2/user` (`read_user` token scope). Select `<number>` from `bk build list`—filtering by branch or published Jujutsu bookmark with `--branch <name>` (for example, `main` or `<bookmark>`)—and pass `<number>` explicitly.
