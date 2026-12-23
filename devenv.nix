{
  config,
  inputs,
  lib,
  pkgs,
  ...
}:

{
  options.pentagram.ci = lib.mkEnableOption "slim CI environment omitting interactive and editor tools";

  config = {
    cachix.enable = false;

    overlays = [
      inputs.rust-overlay.overlays.default
      (import ./nix/rust.nix)
      (import ./nix/watchman.nix)
      (import ./nix/python.nix)
      (import ./nix/nix.nix)
      (import ./nix/zero.nix)
    ];

    packages =
      with pkgs;
      [
        (if config.pentagram.ci then pentagram-rust-ci else pentagram-rust)
        pentagram-python
        (if config.pentagram.ci then pentagram-nix-ci else pentagram-nix)
        zero
        buck2
        buildifier
        diffutils
        fd
        stdenv.cc
      ]
      ++ lib.optionals config.pentagram.ci [
        bazel-remote
      ]
      ++ lib.optionals (!config.pentagram.ci) [
        pentagram-watchman
        buildkite-cli
      ];

    profiles.ci.module.pentagram.ci = true;
  };
}
