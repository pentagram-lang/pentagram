final: prev:

let
  cargo-fixit = final.rustPlatform.buildRustPackage rec {
    pname = "cargo-fixit";
    version = "0.1.7";

    src = final.fetchFromGitHub {
      owner = "crate-ci";
      repo = "cargo-fixit";
      rev = "v${version}";
      hash = "sha256-doEsRmsakdazMlHYtr/bgAHpXkoZhxfwUPTKHu3vmHY=";
    };

    cargoLock.lockFile = "${src}/Cargo.lock";

    # Skip upstream tests that require external fixtures outside the Nix sandbox.
    doCheck = false;

    nativeBuildInputs = [ final.pkg-config ];
    buildInputs = [
      final.openssl
      final.libgit2
      final.libssh2
      final.zlib
    ];

    meta = with final.lib; {
      description = "A fix tool for cargo";
      homepage = "https://crates.io/crates/cargo-fixit";
      license = licenses.mit;
    };
  };

  dprintPlugins = final.dprint-plugins.getPluginList (p: [
    p.dprint-plugin-json
    p.dprint-plugin-markdown
    p.dprint-plugin-toml
  ]);

  pentagram-dprint = final.writeShellScriptBin "dprint" ''
    subcmd=""
    skip_next=0
    has_override=0
    for arg in "$@"; do
      if [ "$skip_next" -eq 1 ]; then
        skip_next=0
        continue
      fi
      case "$arg" in
        --)
          break
          ;;
        --plugins|--plugins=*|-h|--help|-V|--version|-v)
          has_override=1
          break
          ;;
        -c|--config|-L|--log-level)
          skip_next=1
          ;;
        -*)
          ;;
        *)
          if [ -z "$subcmd" ]; then
            subcmd="$arg"
          fi
          ;;
      esac
    done

    if [ "$has_override" -eq 0 ]; then
      case "$subcmd" in
        fmt|check|file-paths|resolved-config|incremental-state|format-times|output-file-paths|output-resolved-config|output-format-times|lsp|editor-info|editor-service)
          before=()
          after=()
          seen_sep=0
          skip_next=0
          for arg in "$@"; do
            if [ "$seen_sep" -eq 1 ]; then
              after+=("$arg")
            elif [ "$skip_next" -eq 1 ]; then
              skip_next=0
              before+=("$arg")
            elif [ "$arg" = "--" ]; then
              seen_sep=1
              after+=("$arg")
            else
              case "$arg" in
                -c|--config|-L|--log-level)
                  skip_next=1
                  ;;
              esac
              before+=("$arg")
            fi
          done
          exec ${prev.dprint}/bin/dprint "''${before[@]}" --plugins ${final.lib.escapeShellArgs dprintPlugins} "''${after[@]}"
          ;;
      esac
    fi
    exec ${prev.dprint}/bin/dprint "$@"
  '';
in
{
  inherit cargo-fixit;

  git-cliff = prev.git-cliff.overrideAttrs (old: {
    # Disable update-informer to prevent unconditional network checks.
    cargoBuildFlags = (old.cargoBuildFlags or [ ]) ++ [
      "--no-default-features"
      "--features"
      "integrations"
    ];
  });

  pentagram-rust = final.symlinkJoin {
    name = "pentagram-rust";
    paths = [
      (final.rust-bin.nightly.latest.default.override {
        extensions = [
          "rust-src"
          "rust-analyzer"
        ];
      })
      cargo-fixit
      final.cocogitto
      final.git-cliff
      pentagram-dprint
    ];
  };
}
