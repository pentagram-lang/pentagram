{ inputs, pkgs, ... }:

{
  cachix.enable = false;

  overlays = [
    inputs.rust-overlay.overlays.default
    (import ./nix/rust.nix)
    (import ./nix/watchman.nix)
    (import ./nix/python.nix)
    (import ./nix/nix.nix)
    (import ./nix/zero.nix)
  ];

  packages = with pkgs; [
    pentagram-rust
    pentagram-watchman
    pentagram-python
    pentagram-nix
    zero
    buildkite-cli
    fd
  ];
}
