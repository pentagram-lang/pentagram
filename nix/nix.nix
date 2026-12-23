final: prev: {
  pentagram-nix = final.symlinkJoin {
    name = "pentagram-nix";
    paths = [
      final.nixfmt
      final.nil
    ];
  };

  pentagram-nix-ci = final.symlinkJoin {
    name = "pentagram-nix-ci";
    paths = [
      final.nixfmt
    ];
  };
}
