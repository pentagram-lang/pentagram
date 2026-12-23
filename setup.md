# Setup

Install Nix and Devenv before building Pentagram or running repository checks, then activate the checkout's Devenv shell automatically with `devenv hook` and `devenv allow` (or run commands through `devenv shell --`). When using Jujutsu, also initialize a colocated checkout.

## Nix and Devenv

1. Install Nix 2.35.6 with the Determinate Systems 3.25.0 installer:

   ```sh
   curl --proto '=https' --tlsv1.2 -sSf -L https://install.determinate.systems/nix/tag/v3.25.0 | sh -s -- install
   ```

2. Start a new shell, or source `/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh` in the current shell, so `nix` is on `PATH`.
3. Install Devenv 2.4.0 into your Nix profile from the `nixpkgs` revision pinned in [`devenv.yaml`](devenv.yaml):

   ```sh
   nix profile add github:NixOS/nixpkgs/d9c974f367eb9e8caebccc1d1098adfa87e2b4f2#devenv
   ```

4. Hook Devenv into your interactive shell (for example, `zsh`; `devenv hook` also supports `bash` and `fish`), start a new shell or source your shell config so the hook takes effect, and run `devenv allow` from the repository checkout root:

   ```sh
   echo 'eval "$(devenv hook zsh)"' >> "$HOME/.zshrc"
   # Start a new shell (or source "$HOME/.zshrc"), then from the repository root:
   devenv allow
   ```

[`devenv.yaml`](devenv.yaml) enforces `require_version: '2.4.0'` and sets `reload: false` so Watchman remains the sole file watcher.

### Upgrade

- **Nix:** uninstall Nix, then reinstall Nix and Devenv (steps 1–3 above, because uninstalling Nix removes the Nix profile).

  ```sh
  /nix/nix-installer uninstall
  # Then run steps 1-3 above
  ```

- **Devenv:** when `require_version` or `inputs.nixpkgs.url` in [`devenv.yaml`](devenv.yaml) changes, remove the old profile entry and install Devenv from the updated `nixpkgs` revision (`<REV>`):

  ```sh
  nix profile remove devenv
  nix profile add github:NixOS/nixpkgs/<REV>#devenv
  ```

## Devenv shell

Once `devenv hook` is configured and the checkout is allowed, entering the checkout activates the Devenv shell automatically and puts `0`, `zero`, and the other repository tools directly on `PATH`. Repository documentation and command examples assume an active Devenv shell.

When running commands outside an active Devenv shell—or in non-interactive, automated, or agent runs—invoke them through `devenv shell -- COMMAND...`, or `devenv --no-tui shell -- COMMAND...` (placing `--no-tui` before `shell`) when plain stdout and stderr are needed:

```sh
devenv --no-tui shell -- 0 check --skip-commit
```

Because Devenv 2.4.0 bundles upstream Nix 2.35 while Determinate Nix 3.25.0 enables `cnsa` and `provenance` in `/etc/nix/nix.conf`, local `devenv` invocations emit harmless `unknown experimental feature` warnings. In ordinary non-root shells, `devenv` delegates substitution to `determinate-nixd` and needs no extra Nix flags; trusted-user or root invocations configuring extra substituters (as in [Buildkite CI](.buildkite/README.md)) must also override `trusted-public-keys`.

The [command-plane guide](zero/README.md) documents `0` commands, Python test selection, timing, parallel execution, and watch mode.

### Devenv tool inventory

[`devenv.nix`](devenv.nix) disables Cachix (`cachix.enable = false`), applies six overlays (`inputs.rust-overlay.overlays.default` and the five overlays in `nix/`), and installs five repository packages alongside `buck2`, `buildifier`, `buildkite-cli` (`bk`), `diffutils`, `fd`, and `stdenv.cc` in the default developer shell, using the `nixpkgs` and `rust-overlay` inputs pinned in [`devenv.yaml`](devenv.yaml) and [`devenv.lock`](devenv.lock):

- **Rust and repository tooling ([`nix/rust.nix`](nix/rust.nix)):** nightly Rust toolchain (`rust-bin.nightly.latest.default` with `rust-src` and `rust-analyzer`), `cocogitto` (`cog`), `git-cliff`, and `dprint`.
- **File watching ([`nix/watchman.nix`](nix/watchman.nix)):** `watchman`.
- **Python and Git tooling ([`nix/python.nix`](nix/python.nix)):** Python 3.13 (`python313`) with `click`, `markdown-it-py`, `pytest`, `pytest-xdist`, `pywatchman`, and `wcwidth`, alongside `ruff`, `ty`, and `gitMinimal` (`git`).
- **Nix tooling ([`nix/nix.nix`](nix/nix.nix)):** `nixfmt` and `nil`.
- **Command-plane launcher ([`nix/zero.nix`](nix/zero.nix)):** `zero` and its `0` alias.
- **Buck2 ([`devenv.nix`](devenv.nix)):** `buck2` (including `rust-project` for `rust-analyzer` workspace discovery in [`.vscode/settings.json`](.vscode/settings.json)); see [build system](buck/README.md).
- **Starlark formatting ([`devenv.nix`](devenv.nix)):** `buildifier`, used to format and check `BUCK`, `PACKAGE`, `.bzl`, and `.bxl` files (and active `BUCK` files inside `vendor/`).
- **Diff utility ([`devenv.nix`](devenv.nix)):** `diffutils` (`diff`), used by Buck2 `:format-diff` rules in [`buck/format.bzl`](buck/format.bzl) to generate `rustfmt` diffs.
- **Buildkite CLI ([`devenv.nix`](devenv.nix)):** `buildkite-cli` (`bk`), authenticated externally via `bk configure` or `BUILDKITE_API_TOKEN`; see [Buildkite CI](.buildkite/README.md).
- **File discovery ([`devenv.nix`](devenv.nix)):** `fd`, used by `zero/` for repository file discovery and available on `PATH` in the Devenv shell.
- **C/C++ compiler toolchain ([`devenv.nix`](devenv.nix)):** `stdenv.cc` (`gcc`/`g++` on Linux and `clang`/`clang++` on macOS), consumed by `system_cxx_toolchain` in [`buck/BUCK`](buck/BUCK).

[`devenv.nix`](devenv.nix) also defines `options.pentagram.ci` and `profiles.ci` (`devenv --profile ci`), used by [Buildkite CI](.buildkite/README.md). Enabling `pentagram.ci` swaps in `pentagram-rust-ci` (`rust-bin.nightly.latest.minimal` with `rustfmt` and `clippy`, omitting `rust-docs`, `rust-src`, and `rust-analyzer`) and `pentagram-nix-ci` (`nixfmt`, omitting `nil`), omits `pentagram-watchman` and `buildkite-cli`, and adds `bazel-remote` for loopback Buck2 action caching.

Three choices in [`nix/rust.nix`](nix/rust.nix) differ from upstream defaults:

- **Nightly Rust:** [`rustfmt.toml`](rustfmt.toml) sets `unstable_features = true` for formatting rules that require a nightly toolchain, and `rust-src` and `rust-analyzer` stay aligned with that toolchain.
- **`git-cliff` build flags:** appending `--no-default-features --features integrations` to `cargoBuildFlags` disables `update-informer` so `git cliff` never makes unconditional network checks for updates.
- **Offline `dprint` wrapper:** `pentagram-dprint` injects locked `nixpkgs` `dprint-plugins` (`dprint-plugin-json`, `dprint-plugin-markdown`, and `dprint-plugin-toml`) via `--plugins` on `fmt`, `check`, `file-paths`, `resolved-config`, `incremental-state`, `format-times`, the legacy `output-*` aliases, `lsp`, `editor-info`, and `editor-service`—unless the caller passes `--plugins`, `-h`/`--help`, `-V`/`--version`, or `-v`—allowing `dprint` to run offline from the Nix store without downloading `.wasm` plugins at runtime. [`dprint.json`](dprint.json) associates `**/.watchmanconfig` with the JSON formatter plugin.

## External workflow tools

Repository workflows also use CLI tools installed and configured outside Devenv:

- **`jj` (Jujutsu):** colocated source control, governed by [source control](source-control.md).
- **`rg` (ripgrep):** ignore-respecting repository search.
- **`gh` (GitHub CLI):** querying pull requests and upstream GitHub issues.
- **Agent provider CLIs (`agy`, `codex`, and `claude`):** coding-agent harnesses launched through `0 agent`, governed by the [agent launchers](zero/agent/README.md) guide.

## Source control

Install Jujutsu separately via the [official installation and setup guide](https://docs.jj-vcs.dev/latest/install-and-setup/). Do not run `jj git init --colocate` in a checkout that already contains `.jj/`. From a new Git checkout, initialize Jujutsu with the existing Git repository as its colocated backend:

```sh
jj git init --colocate
jj status
```

[Source control](source-control.md) documents the Jujutsu repository model and working commands.
