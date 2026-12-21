# Agent launchers

`zero/agent/` launches configured coding-agent harnesses under `<repo>/sys.md` after provider-specific ambient-state preflights. Each preflight checks the provider's documented home, registered, repository, and managed surfaces and blocks launch when conflicting external instructions, memories, skills, plugins, or MCP servers are detected.

## Package layout

| Module                   | Ownership                                                                                                                                                                                                                                                                                                                                        |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `zero/agent/__init__.py` | Re-exports `AGENT_ALIASES`, `AGENT_CONFIGURATIONS`, `AgentConfig`, and `launch`.                                                                                                                                                                                                                                                                 |
| `zero/agent/dispatch.py` | Maps target names and aliases to `AgentConfig` records and runs `launch`, verifying that `<repo>/sys.md` is a regular file and the provider executable is on `PATH`.                                                                                                                                                                             |
| `zero/agent/common.py`   | Provides `json_object` and `string_list` narrowing helpers, `is_under`, `expand_env_path`, fail-closed file and directory scanners (`read_regular_text`, `parse_json_object`, `read_json_file`, `check_ambient_file`, `scan_ambient_files`), `raise_preflight` (`<provider> preflight failed:`), and `exec_agent` (`os.chdir` and `os.execvpe`). |
| `zero/agent/agy.py`      | AGY adapter generation, ambient-state preflight, optional `PENTAGRAM_AGY_TOOLSET` probe, and child-process launch.                                                                                                                                                                                                                               |
| `zero/agent/codex.py`    | Codex TOML and ambient-state preflight and launch.                                                                                                                                                                                                                                                                                               |
| `zero/agent/claude.py`   | Claude settings, state, ambient-state preflight, optional `PENTAGRAM_CLAUDE_MCP_SET` live MCP probe, and launch.                                                                                                                                                                                                                                 |

## Configured targets and launch contract

`0 agent` (`0 a`) exposes eight target subcommands configured in `zero/agent/dispatch.py`:

| Target               | Alias    | Executable | Model                    | Permission-bypass flag                       |
| -------------------- | -------- | ---------- | ------------------------ | -------------------------------------------- |
| `agy-flash-yolo`     | `flash`  | `agy`      | `gemini-3.8-flash-high`  | `--dangerously-skip-permissions`             |
| `agy-argon-yolo`     | `argon`  | `agy`      | `gemini-4-argon-medium`  | `--dangerously-skip-permissions`             |
| `agy-carbon-yolo`    | `carbon` | `agy`      | `gemini-4-carbon-medium` | `--dangerously-skip-permissions`             |
| `codex-luna-yolo`    | `luna`   | `codex`    | `gpt-6-luna`             | `--dangerously-bypass-approvals-and-sandbox` |
| `codex-sol-yolo`     | `sol`    | `codex`    | `gpt-6-sol`              | `--dangerously-bypass-approvals-and-sandbox` |
| `codex-astra-yolo`   | `astra`  | `codex`    | `gpt-6-astra`            | `--dangerously-bypass-approvals-and-sandbox` |
| `claude-sonnet-yolo` | `sonnet` | `claude`   | `sonnet`                 | `--dangerously-skip-permissions`             |
| `claude-fable-yolo`  | `fable`  | `claude`   | `fable`                  | `--dangerously-skip-permissions`             |

Every target binds its configured model and passes `<repo>/sys.md` as system instructions: `--config model_instructions_file=<json-path>` with `--cd <repo>` in Codex, `--system-prompt-file` in Claude, and a temporary `.agents/agents/pentagram/agent.md` adapter in AGY. All eight subcommands use `_PassthroughCommand` to forward trailing arguments (including `--` and `--help`) verbatim.

Codex and Claude replace the Python launcher process via `os.execvpe`. AGY runs `agy` as a child process so its temporary adapter directory is removed when the session exits, converting negative signal return codes to `128 - returncode`. Any preflight finding raises `ZeroError` via `raise_preflight` (`<provider> preflight failed:`) and stops launch before invoking the harness.

Bypassing interactive approval prompts does not override the repository contract. It does not authorize external publication, unrelated scope, or out-of-scope destructive operations. Launcher preflights inspect only the home, registered, repository, and fixed managed paths listed below and do not discover arbitrary ancestor instruction files.

## AGY

The AGY launchers (`0 a flash`, `0 a argon`, and `0 a carbon`) always generate a temporary custom-agent adapter at `<runtime_dir>/.agents/agents/pentagram/agent.md` inside a `tempfile.TemporaryDirectory(prefix='pentagram-agy-')`. The adapter sets `name: pentagram`, `tools:` from `AGY_AGENT_TOOLS`, and `commandExecutionPolicy: eager` in front matter, with `<repo>/sys.md` as its body. Because AGY custom agents default to a small read-only tool set, `AGY_AGENT_TOOLS` enables the file, shell, web, image, scheduling, subagent, workflow, swarm, and question tools. AGY is invoked with `--new-project --add-dir <runtime_dir> --agent pentagram --model <model> --dangerously-skip-permissions` followed by any forwarded arguments.

Before creating the adapter, each AGY launcher runs a mandatory filesystem-only ambient-state preflight:

- **Standalone skills:** rejects any `SKILL.md` under `~/.gemini/config/skills/` or registered by `~/.gemini/config/skills.json` (including inherited configs and `include_only`/`exclude` filters). AGY has no persistent disable setting for standalone skills.
- **Standalone rule files:** rejects `~/AGENTS.md`, `~/GEMINI.md`, `~/.gemini/AGENTS.md`, `~/.gemini/GEMINI.md`, any `.md` file under `~/.gemini/rules/`, `~/.agents/rules/`, or `~/.gemini/config/rules/`, and any `.md` file registered by `~/.gemini/config/rules.json` (including inherited configs). AGY has no persistent disable setting for standalone rules.
- **Standalone MCP servers:** rejects any entry in `mcpServers` inside `~/.gemini/config/mcp_config.json`. AGY has no persistent disable setting for standalone MCP entries.
- **Installed plugins:** inspects `plugin.json` manifests under `~/.gemini/config/plugins/` and registered by `~/.gemini/config/plugins.json` (including inherited configs). Taking `<name>` as the `plugin.json` manifest's parent directory name, each plugin passes only when `~/.gemini/config/config.json` sets `plugins[<name>].enabled` to `false`, or when `config.json` omits `<name>` and `plugin.json` sets `disabled: true` (which also covers MCP servers packaged by disabled plugins).

The preflight does not run `agy plugin list` and does not check AGY memory because AGY has no operator-facing memory subsystem. Custom AGY agents do not mount bundled skills under `~/.gemini/antigravity-cli/builtin/skills/` during ordinary turns, though explicit slash commands such as `/swarm` and `/run-workflow` still expand built-in skill instructions when invoked.

Setting `PENTAGRAM_AGY_TOOLSET` in the environment enables a separate probe against the generated adapter before the session starts. This is an environment-variable presence check (`PENTAGRAM_AGY_TOOLSET` present in `environ`, even if empty), not a truthiness check. The probe runs `agy --new-project --add-dir <runtime_dir> --agent pentagram --model <model> --output-format stream-json --print 'Reply OK and do not call any tools.'` and fails unless the probe exits `0`, emits an `init` event with `init.agent == 'pentagram'`, and emits a `result` event with `result.status == 'SUCCESS'`. `toolset_probe_error` reports non-zero exit status, unexpected `init.agent`, invalid `result` event, non-`SUCCESS` status, missing `init`, or missing `SUCCESS` result. The variable never changes `AGY_AGENT_TOOLS`.

## Codex

The Codex launchers (`0 a luna`, `0 a sol`, and `0 a astra`) run a mandatory filesystem-only ambient-state preflight before executing `codex`. The preflight loads `~/.codex/config.toml`, `<repo>/.codex/config.toml`, and `~/.codex/<profile>.config.toml` when the home config sets a safe `profile` name (non-empty, not `.`, containing no `/`, `\`, `\x00`, or `..`, and resolving under `~/.codex`).

Each loaded TOML config must satisfy these rules:

- `profile`, `developer_instructions`, and `project_doc_fallback_filenames` must be omitted or empty (string for the first two, list for the third). Wrong value types fail preflight.
- `features.memories` and `features.plugins` must be `false` or omitted. Findings name the persistent remediation commands `codex features disable memories` and `codex features disable plugins`.
- Every top-level entry under `mcp_servers` must be a table setting `enabled = false`.
- Every home-level `~/.codex/skills/**/SKILL.md` outside `~/.codex/plugins` and `~/.codex/.tmp/plugins` must be disabled (`enabled = false` in every matching `[[skills.config]]` entry). Findings direct contributors to run bare `codex` and use `/skills`, or add `[[skills.config]]` with `enabled = false` in `~/.codex/config.toml`.

Any `~/.codex/AGENTS.md`, `~/.codex/AGENTS.override.md`, or file under `~/.codex/memories` blocks launch because Codex has no persistent setting to disable those files. Execution-policy `.rules` files and plugin cache contents under `~/.codex/plugins` and `~/.codex/.tmp/plugins` are excluded. Launcher arguments and environment controls are forwarded unchanged.

## Claude

The Claude launchers (`0 a sonnet` and `0 a fable`) run an ambient-state preflight that is filesystem-only unless `PENTAGRAM_CLAUDE_MCP_SET` is present in the environment. The preflight inspects:

- **Settings files:** `~/.claude/settings.json`, `<repo>/.claude/settings.json`, `<repo>/.claude/settings.local.json`, `/etc/claude-code/managed-settings.json`, and `/Library/Application Support/ClaudeCode/managed-settings.json`.
- **State and project MCP files:** `~/.claude.json` (must exist) and `<repo>/.mcp.json` (optional).
- **Ambient files:** `~/CLAUDE.md`, `~/.claude/CLAUDE.md`, `~/.claude/rules/**/*.md`, and `~/.claude/skills/**/SKILL.md` (excluding `~/.claude/plugins`).

Standalone memory, rule, and skill files block launch because Claude has no persistent setting to disable them (the standalone-skill scan unconditionally skips skills resolving under `~/.claude/plugins`). `autoMemoryEnabled` must be `false` in at least one loaded settings file and must never be non-`false` in any loaded file. Every entry in `enabledPlugins` must be `false`.

In `~/.claude.json`, top-level `enabledMcpServers` and `projects[<repo>].enabledMcpServers` must be empty, and top-level `mcpServers` entries must appear in top-level `disabledMcpServers`. The `projects[<repo>]` entry must exist. All `projects[<repo>].mcpServers` entries plus the hardcoded `CLAUDE_MCP_SERVERS` set (`claude.ai Gmail`, `claude.ai Google Calendar`, `claude.ai Google Drive`) must appear in `projects[<repo>].disabledMcpServers`. Those three built-in Claude.ai connectors are checked via per-project `disabledMcpServers` because Claude Code lacks a working persistent global toggle for them. When `<repo>/.mcp.json` exists, every server in its `mcpServers` must appear in `projects[<repo>].disabledMcpjsonServers` and must not appear in `projects[<repo>].enabledMcpjsonServers`.

Settings and `~/.claude.json` findings direct contributors to run bare `claude` in `<repo>` and use `/memory`, `/plugin`, or `/mcp`, or to edit the named JSON key directly. Ambient-file findings (`~/CLAUDE.md`, `~/.claude/CLAUDE.md`, `~/.claude/rules/**/*.md`, and standalone `~/.claude/skills/**/SKILL.md`) emit `(no persistent disable setting)`.

Setting `PENTAGRAM_CLAUDE_MCP_SET` in the environment enables a live MCP inventory check. Like `PENTAGRAM_AGY_TOOLSET`, this is an environment-variable presence check (`PENTAGRAM_CLAUDE_MCP_SET` present in `environ`, even if empty), not a truthiness check. It runs `claude mcp list` in `<repo>`, parses server names via `parse_mcp_list_output` (lines containing both `:` and `' - '`, a hyphen flanked by single spaces, extracting the stripped text before the first `:`), and fails with `Claude live MCP probe failed:` or `Claude live MCP server set mismatch:` if the command fails or its server set differs from `CLAUDE_MCP_SERVERS`.

## Verification boundary

Automated unit tests under `zero/agent/*_test.py` stub process execution and external probes to verify preflight and dispatch logic deterministically. Live AGY adapter and `PENTAGRAM_AGY_TOOLSET` resolution, and live Claude `PENTAGRAM_CLAUDE_MCP_SET` inventory agreement, are verified through the manual live-probe contract in [`dispatch.test.md`](dispatch.test.md).
