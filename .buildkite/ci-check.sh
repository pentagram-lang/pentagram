#!/usr/bin/env bash
set -euo pipefail

# The 'pentagram' volume is persisted by Buildkite at .nix-cache
CACHE_DIR="$(pwd)/.nix-cache"
CACHE_LINK_DIR=""
DAEMON_LOG=""

cleanup() {
  if [[ -n "$CACHE_LINK_DIR" ]]; then
    rm -rf "$CACHE_LINK_DIR"
  fi
  if [[ -n "$DAEMON_LOG" ]]; then
    rm -f "$DAEMON_LOG"
  fi
}
trap cleanup EXIT

report_cache_size() {
  if [[ -d "$CACHE_DIR" ]]; then
    du -shH "$CACHE_DIR"
  else
    echo "Cache dir $CACHE_DIR does not exist"
  fi
}

echo "+++ :nix: Installing Determinate Nix"
curl --proto '=https' --tlsv1.2 -sSf -L https://install.determinate.systems/nix/tag/v3.25.0 | sh -s -- install linux \
  --determinate \
  --init none \
  --no-confirm

. /nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh

echo "+++ :nix: Starting Determinate Daemon"
# Run the enterprise daemon in the background to enable optimized caching
DAEMON_LOG="$(mktemp /tmp/determinate-nixd.XXXXXXXX.log)"
nohup determinate-nixd daemon </dev/null >"$DAEMON_LOG" 2>&1 &
for i in {1..50}; do
  if determinate-nixd status &>/dev/null; then break; fi
  sleep 0.1
done
if ! determinate-nixd status &>/dev/null; then
  echo "ERROR: determinate-nixd failed to become ready" >&2
  cat "$DAEMON_LOG" >&2
  exit 1
fi

echo "+++ :nix: Building Environment"
echo "--- :nix: Cache size before build"
report_cache_size

mkdir -p "$CACHE_DIR"
CACHE_LINK_DIR="$(mktemp -d /tmp/pentagram-nix-cache.XXXXXXXX)"
ln -s "$CACHE_DIR" "$CACHE_LINK_DIR/cache"
CACHE_URI="file://$CACHE_LINK_DIR/cache"
SUBSTITUTER="$CACHE_URI?priority=10&trusted=1"
NIXOS_SUBSTITUTER="https://cache.nixos.org/"
NIXOS_PUBLIC_KEY="cache.nixos.org-1:6NCHdD59X431o0gWypbMrAURkbJ16ZPMQFGspcDShjY="

NIXPKGS_URL="$(awk '
  function indent(s) { match(s, /^[[:space:]]*/); return RLENGTH }
  /^[[:space:]]*(#|$)/ { next }
  !in_inputs && /^inputs:[[:space:]]*(#.*)?$/ { in_inputs = 1; next }
  in_inputs && indent($0) == 0 { in_inputs = 0; in_nixpkgs = 0 }
  in_inputs && !in_nixpkgs {
    cur = indent($0)
    if (input_indent == 0) { input_indent = cur }
    if (cur == input_indent && $0 ~ /^[[:space:]]+nixpkgs:[[:space:]]*(#.*)?$/) {
      in_nixpkgs = 1
      next
    }
  }
  in_nixpkgs {
    if (indent($0) <= input_indent) {
      in_nixpkgs = 0
      next
    }
    if ($0 ~ /^[[:space:]]+url:[[:space:]]*/) {
      val = $0
      sub(/^[[:space:]]+url:[[:space:]]*/, "", val)
      sub(/[[:space:]]+#.*$/, "", val)
      sub(/[[:space:]]+$/, "", val)
      if ((substr(val, 1, 1) == "\047" && substr(val, length(val), 1) == "\047") ||
          (substr(val, 1, 1) == "\"" && substr(val, length(val), 1) == "\"")) {
        val = substr(val, 2, length(val) - 2)
      }
      print val
      exit
    }
  }
' devenv.yaml)"
if [[ -z "$NIXPKGS_URL" ]]; then
  echo "ERROR: failed to read nixpkgs url from devenv.yaml" >&2
  exit 1
fi

echo "--- :nix: Building devenv"
DEVENV_PATH="$(nix build --verbose --no-link --print-out-paths \
  --extra-substituters "$SUBSTITUTER" \
  "${NIXPKGS_URL}#devenv")"
if [[ -z "$DEVENV_PATH" || ! -x "$DEVENV_PATH/bin/devenv" ]]; then
  echo "ERROR: devenv build did not produce an executable at $DEVENV_PATH/bin/devenv" >&2
  exit 1
fi
export PATH="$DEVENV_PATH/bin:$PATH"

# Override trusted-public-keys so devenv's bundled upstream Nix 2.35 ignores
# Determinate Nix 3.25 post-quantum (cnsa) keys in /etc/nix/nix.conf.
DEVENV_NIX_OPTS=(
  --nix-option substituters "$NIXOS_SUBSTITUTER"
  --nix-option extra-substituters "$SUBSTITUTER"
  --nix-option trusted-public-keys "$NIXOS_PUBLIC_KEY"
)

echo "--- :nix: Building Devenv shell"
# Point Nix to our 'pentagram' volume for instant binary substitution.
SHELL_JSON="$(devenv --no-tui "${DEVENV_NIX_OPTS[@]}" build shell)"
SHELL_PATH="$(SHELL_JSON="$SHELL_JSON" nix eval --raw --impure --expr '
  let parsed = builtins.fromJSON (builtins.getEnv "SHELL_JSON");
  in if builtins.isAttrs parsed && builtins.isString (parsed.shell or null)
     then parsed.shell
     else ""
')"
if [[ -z "$SHELL_PATH" || "$SHELL_PATH" != /nix/store/* || ! -e "$SHELL_PATH" ]]; then
  echo "ERROR: unexpected devenv build shell output: $SHELL_JSON" >&2
  exit 1
fi

echo "--- :nix: Syncing to 'pentagram' volume"
# Populate .nix-cache right after the builds succeed (before 0 check);
# Buildkite commits the updated cache volume only when the job passes.
nix copy --quiet --to "$CACHE_URI?compression=zstd&parallel-compression=true" \
  "$DEVENV_PATH" "$SHELL_PATH"

echo "--- :nix: Cache size after sync"
report_cache_size

echo "+++ :pentagram: Running 0 check"
devenv --no-tui "${DEVENV_NIX_OPTS[@]}" shell -- 0 check
