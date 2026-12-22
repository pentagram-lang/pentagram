# Tests

## Live AGY adapter and toolset probe

**Task**

Run a manual code verification of the live AGY launcher adapter and `PENTAGRAM_AGY_TOOLSET=1` probe from the repository root against the host `agy` binary (start from a clean working copy and do not modify repository files).

1. Confirm that `agy` is available on `PATH` (`command -v agy`) and that host AGY authentication and network access are healthy. If `agy` is missing, unauthenticated, or unreachable due to host or external-service unavailability (such as quota or network failure), stop and record the run as inconclusive rather than a subject failure.
2. Confirm that the host ambient AGY configuration satisfies [agent launchers: AGY](README.md#agy) (no discovered standalone skills, rules, or MCP entries, and all installed plugins disabled), and record any pre-existing `pentagram-agy-*` entries under the Python temp directory reported by `nix shell .#default -c python3 -c 'import tempfile; print(tempfile.gettempdir())'`.
3. Run `PENTAGRAM_AGY_TOOLSET=1 nix shell .#default -c 0 agent flash --print 'Reply OK and do not call any tools.'` capturing exit status, stdout, and stderr.
4. After the command exits, inspect that same Python temp directory for any new `pentagram-agy-*` directory left behind by the run and check `jj --no-pager status`.

**Assert**

- The live `PENTAGRAM_AGY_TOOLSET=1` probe exits `0` without `AGY toolset probe` errors, confirming that host `agy` emits `init.agent == 'pentagram'` and `result.status == 'SUCCESS'` against the generated `.agents/agents/pentagram/agent.md` adapter.
- The subsequent `--print` invocation exits with code `0` and produces a non-error response without `AGY preflight failed:` diagnostics.
- No new `pentagram-agy-*` temporary adapter directory created by the run remains under that Python temp directory after exit, and `jj --no-pager status` shows no unintended working-copy changes.

## Live Claude MCP inventory probe

**Task**

Run a manual code verification of the live Claude `PENTAGRAM_CLAUDE_MCP_SET=1` inventory probe from the repository root against the host `claude` binary (start from a clean working copy and do not modify repository files).

1. Confirm that `claude` is available on `PATH` (`command -v claude`) and that `claude mcp list` executes with valid host authentication. If `claude` is missing, unauthenticated, or fails due to host or external-service unavailability, stop and record the run as inconclusive rather than a subject failure.
2. Capture the raw stdout, stderr, and exit status of `claude mcp list` run from the repository root, and confirm that the host ambient Claude configuration satisfies the full filesystem preflight path scope in [agent launchers: Claude](README.md#claude).
3. Run `PENTAGRAM_CLAUDE_MCP_SET=1 nix shell .#default -c 0 agent sonnet --version` capturing exit status, stdout, and stderr.
4. Check `jj --no-pager status` to confirm no repository files were modified.

**Assert**

- Raw `claude mcp list` exits with code `0` in a line format parsed by `parse_mcp_list_output` whose live server names match `CLAUDE_MCP_SERVERS` (`claude.ai Gmail`, `claude.ai Google Calendar`, `claude.ai Google Drive`).
- `PENTAGRAM_CLAUDE_MCP_SET=1 nix shell .#default -c 0 agent sonnet --version` passes both the filesystem preflight and the live MCP inventory probe without `Claude live MCP probe failed:` or `Claude live MCP server set mismatch:` diagnostics, hands off to `claude`, prints the Claude CLI version, and exits with code `0`.
- `jj --no-pager status` shows no unintended working-copy changes.
