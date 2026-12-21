# Setup

Install Nix before building Pentagram or running repository checks, then either install the repository profile or run commands through `nix shell .#default -c`. When using Jujutsu, also initialize a colocated checkout.

## Nix package manager

1. Install Nix 2.32.4 with the Determinate Systems 3.14.0 installer:

   ```sh
   curl --proto '=https' --tlsv1.2 -sSf -L https://install.determinate.systems/nix/tag/v3.14.0 | sh -s -- install
   ```

2. Start a new shell, or source `/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh` in the current shell, so `nix` is on `PATH`.
3. To install the repository tools onto `PATH` permanently, run `nix profile add .` from the repository checkout root (where `flake.nix` lives):

   ```sh
   nix profile add .
   ```

Both `nix profile add .` and `nix shell .#default` build the same flake output, `packages.default` (`pentagram-profile` in [`flake.nix`](flake.nix)). The flake defines no `devShells`.

### Upgrade

1. **Nix:** uninstall, then reinstall it.

   ```sh
   /nix/nix-installer uninstall
   # Then run the install command above
   ```

2. **Profile:** list your installed profile elements, identify the repository element's `Name:` value (`<PROFILE-NAME>`), and upgrade it whenever `flake.nix`, `flake.lock`, or `nix/*.nix` changes.

   ```sh
   nix profile list
   nix profile upgrade <PROFILE-NAME>
   ```

## Profile environment and `nix shell`

Once the repository profile is installed and up to date, `0`, `zero`, and the other `.#default` tools are available directly on `PATH` without a `nix shell` prefix.

Use `nix shell .#default -c COMMAND...` when the profile is not installed, when exercising local changes to `flake.nix`, `flake.lock`, or `nix/*.nix` before upgrading the profile, or when you need a shell pinned strictly to the checkout's flake closure (as in CI and automated runs):

```sh
nix shell .#default -c 0 check --skip-commit
```

The [command-plane guide](zero/README.md) documents `0` commands, Python test selection, timing, parallel execution, and watch mode.

### `.#default` tool inventory

The `packages.default` environment joins five overlays from `nix/`:

- **Rust and repository tooling ([`nix/rust.nix`](nix/rust.nix)):** nightly Rust toolchain (`rust-bin.nightly.latest.default` with `rust-src` and `rust-analyzer`), `cargo-fixit` 0.1.7, `cocogitto` (`cog`), `git-cliff`, and `dprint`.
- **File watching ([`nix/watchman.nix`](nix/watchman.nix)):** `watchman`.
- **Python and Git tooling ([`nix/python.nix`](nix/python.nix)):** Python 3.13 (`python313`) with `click`, `markdown-it-py`, `pytest`, `pytest-xdist`, `pywatchman`, and `wcwidth`, alongside `ruff`, `ty`, and `gitMinimal` (`git`).
- **Nix tooling ([`nix/nix.nix`](nix/nix.nix)):** `nixfmt` and `nil`.
- **Command-plane launcher ([`nix/zero.nix`](nix/zero.nix)):** `zero` and its `0` alias.

Three choices in [`nix/rust.nix`](nix/rust.nix) differ from upstream defaults:

- **Nightly Rust:** [`rustfmt.toml`](rustfmt.toml) sets `unstable_features = true` for formatting rules that require a nightly toolchain, and `rust-src` and `rust-analyzer` stay aligned with that toolchain.
- **`git-cliff` build flags:** overriding `cargoBuildFlags` with `--no-default-features --features integrations` disables `update-informer` so `git cliff` never makes unconditional network checks for updates.
- **Offline `dprint` wrapper:** `pentagram-dprint` injects locked `nixpkgs` `dprint-plugins` (`dprint-plugin-json`, `dprint-plugin-markdown`, and `dprint-plugin-toml`) via `--plugins` on formatting and editor subcommands unless the caller passes `--plugins`, allowing `dprint` to run offline from the flake closure without downloading `.wasm` plugins at runtime.

## External workflow tools

Repository workflows also use CLI tools installed and configured outside `.#default`:

- **`jj` (Jujutsu):** colocated source control, governed by [source control](source-control.md).
- **`rg` (ripgrep):** ignore-respecting repository search.
- **`bk` (Buildkite CLI):** inspecting CI build state, governed by [Buildkite CI](.buildkite/README.md).
- **`gh` (GitHub CLI):** querying pull requests and upstream GitHub issues.
- **Agent provider CLIs (`agy`, `codex`, and `claude`):** coding-agent harnesses launched through `0 agent`, governed by the [agent launchers](zero/agent/README.md) guide.

## Source control

Install Jujutsu separately via the [official installation and setup guide](https://docs.jj-vcs.dev/latest/install-and-setup/). Do not run `jj git init --colocate` in a checkout that already contains `.jj/`. From a new Git checkout, initialize Jujutsu with the existing Git repository as its colocated backend:

```sh
jj git init --colocate
jj status
```

[Source control](source-control.md) documents the Jujutsu repository model and working commands.
