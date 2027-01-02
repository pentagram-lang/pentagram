# Agent launchers

`zero/agent/` launches configured coding-agent harnesses under `<repo>/sys.md` after provider-specific ambient-state preflights. Each preflight inspects the provider's documented home, registered, repository, and managed surfaces fail-closed and blocks launch when conflicting external instructions, memories, skills, plugins, or MCP servers are present.

## Package layout

| Module                   | Ownership                                                                                      |
| ------------------------ | ---------------------------------------------------------------------------------------------- |
| `zero/agent/__init__.py` | Public package interface for target configuration and launch dispatch.                         |
| `zero/agent/dispatch.py` | Configured targets, aliases, system-prompt and executable validation, and provider dispatch.   |
| `zero/agent/common.py`   | Shared fail-closed file, JSON, and ambient-directory scanners, preflight errors, and `exec`.   |
| `zero/agent/agy.py`      | AGY temporary adapter generation, ambient-state preflight, optional toolset probe, and launch. |
| `zero/agent/codex.py`    | Codex TOML and ambient-state preflight and launch.                                             |
| `zero/agent/claude.py`   | Claude settings, state, ambient-state preflight, optional live MCP probe, and launch.          |

## Launch contract

`0 agent` (`0 a`) dispatches the configured targets defined in `zero/agent/dispatch.py` across the AGY, Codex, and Claude providers (`0 agent --help` lists the target names, aliases, and models).

Every target verifies that `<repo>/sys.md` is a regular file and that the provider executable is on `PATH`, runs the provider's preflight, binds its configured model, passes `<repo>/sys.md` as system instructions, enables interactive permission bypass, and forwards trailing arguments verbatim. Any preflight finding stops launch before invoking the harness and reports the offending surface and violated contract without prescribing edits or commands.

Codex and Claude replace the Python launcher process directly. AGY runs as a child process so its temporary adapter directory is removed when the session exits, mapping signal termination to `128 - returncode`.

Bypassing interactive approval prompts does not override the repository contract: it never authorizes external publication, unrelated scope, or out-of-scope destructive operations. Launcher preflights inspect only the documented home, registered, repository, and fixed managed surfaces below and do not discover arbitrary ancestor instruction files.

## AGY

AGY launchers generate a temporary `pentagram` custom-agent adapter pairing `<repo>/sys.md` with an explicit development tool set and eager command execution, launching `agy` with `--new-project`, `--add-dir`, `--agent pentagram`, `--model`, `--dangerously-skip-permissions`, and any forwarded arguments.

Before creating the adapter, AGY runs a mandatory filesystem-only ambient-state preflight:

- **Standalone skills:** rejects any `SKILL.md` under `~/.gemini/config/skills/` or registered by `~/.gemini/config/skills.json` (including inherited configs and `include_only`/`exclude` filters). AGY has no persistent disable setting for standalone skills.
- **Standalone rule files:** rejects `~/AGENTS.md`, `~/GEMINI.md`, `~/.gemini/AGENTS.md`, `~/.gemini/GEMINI.md`, any `.md` file under `~/.gemini/rules/`, `~/.agents/rules/`, or `~/.gemini/config/rules/`, and any `.md` file registered by `~/.gemini/config/rules.json` (including inherited configs). AGY has no persistent disable setting for standalone rules.
- **Standalone MCP servers:** rejects any entry in `mcpServers` inside `~/.gemini/config/mcp_config.json`. AGY has no persistent disable setting for standalone MCP entries.
- **Installed plugins:** inspects `plugin.json` manifests under `~/.gemini/config/plugins/` and registered by `~/.gemini/config/plugins.json` (including inherited configs). Taking `<name>` as the manifest's parent directory name, each plugin passes only when `~/.gemini/config/config.json` sets `plugins[<name>].enabled` to `false`, or when `config.json` omits `<name>` and `plugin.json` sets `disabled: true` (which also covers MCP servers packaged by disabled plugins).

The preflight does not run `agy plugin list` and does not check AGY memory because AGY has no operator-facing memory subsystem. Custom AGY agents do not mount bundled skills under `~/.gemini/antigravity-cli/builtin/skills/` during ordinary turns, though explicit slash commands such as `/swarm` and `/run-workflow` still expand built-in skill instructions when invoked.

Setting `PENTAGRAM_AGY_TOOLSET` in the environment (presence check, even if empty) enables a pre-session probe against the generated adapter and fails unless the probe exits `0`, initializes agent `pentagram`, and emits a `SUCCESS` result. The variable does not alter the adapter's tool set.

## Codex

Codex launchers run a mandatory filesystem-only ambient-state preflight before executing `codex` with `<repo>/sys.md` as `model_instructions_file`, `--cd <repo>`, `--model`, and `--dangerously-bypass-approvals-and-sandbox`. The preflight loads `~/.codex/config.toml`, `<repo>/.codex/config.toml`, and `~/.codex/<profile>.config.toml` when the home config sets a safe `profile` name resolving under `~/.codex`.

Each loaded TOML config must satisfy these invariants:

- `profile`, `developer_instructions`, and `project_doc_fallback_filenames` must be omitted or empty with valid types (string for the first two, list for the third).
- `features.memories` and `features.plugins` must be `false` or omitted.
- Every top-level entry under `mcp_servers` must be a table setting `enabled = false`.
- Every `~/.codex/skills/**/SKILL.md` outside `~/.codex/plugins` and `~/.codex/.tmp/plugins` must be disabled (`enabled = false` in every matching `[[skills.config]]` entry).

Any `~/.codex/AGENTS.md`, `~/.codex/AGENTS.override.md`, or file under `~/.codex/memories` blocks launch because Codex has no persistent setting to disable those files. Execution-policy `.rules` files and plugin cache contents under `~/.codex/plugins` and `~/.codex/.tmp/plugins` are excluded.

## Claude

Claude launchers run an ambient-state preflight before executing `claude` with `--system-prompt-file <repo>/sys.md`, `--model`, and `--dangerously-skip-permissions`. The preflight is filesystem-only unless `PENTAGRAM_CLAUDE_MCP_SET` is present in the environment, and inspects:

- **Settings files:** `~/.claude/settings.json`, `<repo>/.claude/settings.json`, `<repo>/.claude/settings.local.json`, `/etc/claude-code/managed-settings.json`, and `/Library/Application Support/ClaudeCode/managed-settings.json`.
- **State and project MCP files:** `~/.claude.json` (must exist) and `<repo>/.mcp.json` (optional).
- **Ambient files:** `~/CLAUDE.md`, `~/.claude/CLAUDE.md`, `~/.claude/rules/**/*.md`, and `~/.claude/skills/**/SKILL.md` (excluding `~/.claude/plugins`).

Standalone memory, rule, and skill files block launch because Claude has no persistent setting to disable them (skills resolving under `~/.claude/plugins` are excluded). `autoMemoryEnabled` must be `false` in at least one loaded settings file and never non-`false` in any loaded file. Every entry in `enabledPlugins` must be `false`.

In `~/.claude.json`, top-level `enabledMcpServers` and `projects[<repo>].enabledMcpServers` must be empty, top-level `mcpServers` entries must appear in top-level `disabledMcpServers`, and `projects[<repo>]` must exist. All `projects[<repo>].mcpServers` entries plus the three built-in Claude.ai connectors (`claude.ai Gmail`, `claude.ai Google Calendar`, `claude.ai Google Drive`—checked per project because Claude Code lacks a working persistent global toggle for them) must appear in `projects[<repo>].disabledMcpServers`. When `<repo>/.mcp.json` exists, every server in its `mcpServers` must appear in `projects[<repo>].disabledMcpjsonServers` and never in `projects[<repo>].enabledMcpjsonServers`.

Setting `PENTAGRAM_CLAUDE_MCP_SET` in the environment (presence check, even if empty) runs `claude mcp list` in `<repo>` and fails if the probe command fails or its reported server set differs from the three built-in Claude.ai connectors.

## Verification boundary

Automated unit tests under `zero/agent/*_test.py` stub process execution and external probes to verify preflight and dispatch contracts deterministically. Live AGY adapter and `PENTAGRAM_AGY_TOOLSET` resolution, and live Claude `PENTAGRAM_CLAUDE_MCP_SET` inventory agreement, are verified through the manual live-probe contract in [`dispatch.test.md`](dispatch.test.md).
