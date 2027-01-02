final: prev:

{
  pentagram-python = final.symlinkJoin {
    name = "pentagram-python";
    paths = [
      (final.python313.withPackages (
        ps:
        let
          pytest = ps.pytest.overridePythonAttrs (old: {
            doCheck = false;
            patches = (old.patches or [ ]) ++ [
              ./pytst-plugin-allowlist.patch
            ];
          });
          pytest-xdist = (ps.pytest-xdist.override { inherit pytest; }).overridePythonAttrs {
            doCheck = false;
          };
        in
        [
          ps.markdown-it-py
          ps.click
          ps.pywatchman
          pytest
          pytest-xdist
          ps.wcwidth
        ]
      ))
      final.ruff
      final.ty
      final.gitMinimal
    ];
  };
}
