from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Never

import click

from proj.cli import project_group
from zero.agent import (
  AGENT_ALIASES,
  AGENT_CONFIGURATIONS,
)
from zero.agent import launch as launch_agent
from zero.boot import run_boot
from zero.commit_message import check_commit_message, read_head_commit
from zero.doc_lint import check_docs
from zero.lib import (
  PYTEST_SUITE_DIRS,
  Diagnostic,
  Runner,
  ZeroError,
  btest_cmd,
  clippy_cmd,
  core_test_cmd,
  count_pytest_tests,
  dprint_cmd,
  find_repo_root,
  git_ls_files,
  nix_files,
  nix_fmt_cmd,
  py_fmt_cmd,
  py_lint_cmd,
  pytest_cmd,
  run_cmd,
  run_timed_cmd,
  rust_fmt_cmd,
  timed_step,
  ty_check_cmd,
)
from zero.repo_policy import check_repo_policy
from zero.vendor import check_vendor
from zero.watch import run_watch


def _raise_click_error(err: ZeroError) -> Never:
  message = str(err)
  if message:
    click.ClickException(message).show()
  raise click.exceptions.Exit(err.exit_code) from err


class AliasedGroup(click.Group):
  def __init__(
    self,
    name: str | None = None,
    commands: (
      MutableMapping[str, click.Command] | Sequence[click.Command] | None
    ) = None,
    aliases: Mapping[str, str] | None = None,
    *,
    invoke_without_command: bool = False,
    no_args_is_help: bool | None = None,
    subcommand_metavar: str | None = None,
    chain: bool = False,
    result_callback: Callable[..., object] | None = None,
    **attrs: object,
  ) -> None:
    super().__init__(
      name=name,
      commands=commands,
      invoke_without_command=invoke_without_command,
      no_args_is_help=no_args_is_help,
      subcommand_metavar=subcommand_metavar,
      chain=chain,
      result_callback=result_callback,
      **attrs,
    )
    self._aliases = dict(aliases) if aliases else {}

  def get_command(
    self, ctx: click.Context, cmd_name: str
  ) -> click.Command | None:
    target = self._aliases.get(cmd_name, cmd_name)
    return super().get_command(ctx, target)

  def _aliases_for(self, target: str) -> tuple[str, ...]:
    return tuple(
      alias for alias, mapped in self._aliases.items() if mapped == target
    )

  def format_commands(
    self, ctx: click.Context, formatter: click.HelpFormatter
  ) -> None:
    commands: list[tuple[str, click.Command]] = []
    for subcommand in self.list_commands(ctx):
      cmd = self.get_command(ctx, subcommand)
      if cmd is None or cmd.hidden:
        continue
      aliases = self._aliases_for(subcommand)
      label = (
        f'{subcommand} ({", ".join(aliases)})' if aliases else subcommand
      )
      commands.append((label, cmd))

    if not commands:
      return
    limit = formatter.width - 6 - max(len(label) for label, _ in commands)
    rows = [
      (label, cmd.get_short_help_str(limit)) for label, cmd in commands
    ]
    if rows:
      with formatter.section('Commands'):
        formatter.write_dl(rows)

  def invoke(self, ctx: click.Context) -> object:
    try:
      return super().invoke(ctx)
    except ZeroError as err:
      _raise_click_error(err)


def _repo(ctx: click.Context) -> Path:
  if isinstance(ctx.obj, Path):
    return ctx.obj
  return find_repo_root()


def _exit_on_fail(ok: bool) -> None:
  if not ok:
    sys.exit(1)


def _run_steps(
  steps: Sequence[tuple[str, Sequence[str]]],
  *,
  cwd: Path,
  runner: Runner,
  fail_fast: bool,
) -> bool:
  ok = True
  for label, cmd in steps:
    if not run_timed_cmd(label, list(cmd), cwd=cwd, runner=runner):
      if fail_fast:
        return False
      ok = False
  return ok


def _run_diag_check(
  label: str, check_fn: Callable[[], list[Diagnostic]]
) -> bool:
  def _step() -> bool:
    try:
      diags = check_fn()
    except ZeroError as err:
      click.echo(f'Error: {err}', err=True)
      return False
    for diag in diags:
      click.echo(diag.format(), err=True)
    return not diags

  return timed_step(label, _step)


def _resolve_fmt_steps(
  repo: Path,
  *,
  check: bool,
  inventory: Sequence[str] | ZeroError | None = None,
) -> tuple[list[tuple[str, tuple[str, ...]]], ZeroError | None]:
  steps: list[tuple[str, tuple[str, ...]]] = [
    ('rust-fmt', rust_fmt_cmd(check=check)),
    ('py-fmt', py_fmt_cmd(check=check)),
    ('dprint', dprint_cmd(check=check)),
  ]
  if isinstance(inventory, ZeroError):
    return steps, inventory
  try:
    nix_paths = nix_files(repo, inventory)
  except ZeroError as err:
    return steps, err
  if nix_paths:
    steps.append(('nix-fmt', nix_fmt_cmd(nix_paths, check=check)))
  return steps, None


def do_fix_fmt(repo: Path, runner: Runner = run_cmd) -> bool:
  def _step() -> bool:
    steps, nix_err = _resolve_fmt_steps(repo, check=False)
    if nix_err is not None:
      click.echo(f'Error: {nix_err}', err=True)
      return False
    return _run_steps(steps, cwd=repo, runner=runner, fail_fast=True)

  return timed_step('fix-fmt', _step)


def do_fix_lint(
  repo: Path, package: str | None = None, runner: Runner = run_cmd
) -> bool:
  pkg_fixit = ['-p', package] if package else ['--workspace']
  steps: list[tuple[str, Sequence[str]]] = [
    ('py-lint', py_lint_cmd(fix=True)),
    (
      'fixit',
      (
        'cargo',
        'fixit',
        '--clippy',
        '--broken-code',
        '--allow-dirty',
        '--allow-staged',
        '--all-targets',
        '--all-features',
        *pkg_fixit,
      ),
    ),
    ('clippy', clippy_cmd(package)),
  ]
  return timed_step(
    'fix-lint',
    lambda: _run_steps(steps, cwd=repo, runner=runner, fail_fast=True),
  )


def do_fix_all(repo: Path, runner: Runner = run_cmd) -> bool:
  return timed_step(
    'fix',
    lambda: do_fix_lint(repo, None, runner) and do_fix_fmt(repo, runner),
  )


def do_check_fmt(
  repo: Path,
  runner: Runner = run_cmd,
  *,
  inventory: Sequence[str] | ZeroError | None = None,
) -> bool:
  def _step() -> bool:
    steps, nix_err = _resolve_fmt_steps(
      repo, check=True, inventory=inventory
    )
    ok = _run_steps(steps, cwd=repo, runner=runner, fail_fast=False)
    if nix_err is not None:
      _inventory_fail_step('nix-fmt', nix_err)()
      ok = False
    return ok

  return timed_step('check-fmt', _step)


def do_check_lint(
  repo: Path, package: str | None = None, runner: Runner = run_cmd
) -> bool:
  steps: list[tuple[str, Sequence[str]]] = [
    ('py-lint', py_lint_cmd()),
    ('clippy', clippy_cmd(package)),
  ]
  return timed_step(
    'check-lint',
    lambda: _run_steps(steps, cwd=repo, runner=runner, fail_fast=False),
  )


def do_check_type(repo: Path, runner: Runner = run_cmd) -> bool:
  return run_timed_cmd(
    'type',
    list(ty_check_cmd()),
    cwd=repo,
    runner=runner,
  )


def do_check_policy(
  repo: Path, *, inventory: Sequence[str] | None = None
) -> bool:
  return _run_diag_check(
    'repo-policy', lambda: check_repo_policy(repo, inventory)
  )


def do_check_doc(
  repo: Path, *, inventory: Sequence[str] | None = None
) -> bool:
  return _run_diag_check('doc-lint', lambda: check_docs(repo, inventory))


def do_check_vendor(repo: Path) -> bool:
  return _run_diag_check('vendor', lambda: check_vendor(repo))


def do_check_commit(repo: Path) -> bool:
  def _step() -> bool:
    try:
      head = read_head_commit(repo)
    except ZeroError as err:
      click.echo(f'Error: {err}', err=True)
      return False
    subject_display = head.subject or '(empty subject)'
    click.echo(f'Checking HEAD {head.short_sha}: {subject_display}')
    diags = check_commit_message(head.message)
    for diag in diags:
      click.echo(diag.format(), err=True)
    return not diags

  return timed_step('commit-msg', _step)


def validate_nodeid(suite_dir: str, raw: str) -> str:
  hint = (
    f'Invalid node ID: {raw!r}. '
    f"Expected '<file>_test.py::<test>' or "
    f"'{suite_dir}/<file>_test.py::<test>'."
  )
  rel_file, sep, selector = raw.partition('::')
  if not sep or not rel_file or not selector:
    raise ZeroError(hint)
  rel_path = PurePosixPath(rel_file)
  if rel_path.is_absolute() or '..' in rel_path.parts:
    raise ZeroError(hint)
  norm = rel_path.as_posix()
  prefix = f'{suite_dir}/'
  if norm.startswith(prefix):
    norm = norm.removeprefix(prefix)
  if not norm or not norm.endswith('_test.py'):
    raise ZeroError(hint)
  return f'{suite_dir}/{norm}::{selector}'


def do_check_pytest(
  suite: str,
  repo: Path,
  *,
  keyword: str | None = None,
  marker: str | None = None,
  nodeids: Sequence[str] = (),
  parallel: bool | None = None,
  runner: Runner = run_cmd,
) -> bool:
  suite_dir = PYTEST_SUITE_DIRS[suite]
  rewritten = [validate_nodeid(suite_dir, nid) for nid in nodeids]
  filtered = bool(keyword or marker or rewritten)

  def _step() -> bool:
    try:
      test_count = (
        count_pytest_tests(repo, suite_dir)
        if parallel is None and not filtered
        else None
      )
    except ZeroError as err:
      click.echo(f'Error: {err}', err=True)
      return False
    cmd = list(
      pytest_cmd(
        suite,
        keyword=keyword,
        marker=marker,
        targets=rewritten,
        parallel=parallel,
        test_count=test_count,
      )
    )
    return runner(cmd, repo) == 0

  return timed_step(suite, _step)


def do_check_btest(
  repo: Path,
  package: str | None = None,
  test_name: str | None = None,
  *,
  nocapture: bool = False,
  exact: bool = False,
  runner: Runner = run_cmd,
) -> bool:
  cmd = list(
    btest_cmd(
      package,
      test_name,
      nocapture=nocapture,
      exact=exact,
    )
  )
  return run_timed_cmd('btest', cmd, cwd=repo, runner=runner)


def do_check_test(
  repo: Path, path: str = 'core', *, runner: Runner = run_cmd
) -> bool:
  return run_timed_cmd(
    'test',
    list(core_test_cmd(path)),
    cwd=repo,
    runner=runner,
  )


def do_check_history(repo: Path, runner: Runner = run_cmd) -> bool:
  return run_timed_cmd(
    'history', ['cog', 'check'], cwd=repo, runner=runner
  )


def do_check_changelog(repo: Path, runner: Runner = run_cmd) -> bool:
  return run_timed_cmd(
    'changelog', ['git', 'cliff'], cwd=repo, runner=runner
  )


def _inventory_fail_step(label: str, err: ZeroError) -> Callable[[], bool]:
  def _run() -> bool:
    def _emit() -> bool:
      click.echo(f'Error: {err}', err=True)
      return False

    return timed_step(label, _emit)

  return _run


def do_check_all(
  repo: Path, *, skip_commit: bool = False, runner: Runner = run_cmd
) -> bool:
  def _step() -> bool:
    inv: list[str] | ZeroError
    try:
      inv = git_ls_files(repo)
    except ZeroError as err:
      inv = err

    if isinstance(inv, ZeroError):
      inv_err = inv

      def fmt_step() -> bool:
        return do_check_fmt(repo, runner, inventory=inv_err)

      policy_step = _inventory_fail_step('repo-policy', inv_err)
      doc_step = _inventory_fail_step('doc-lint', inv_err)
    else:
      inv_seq: Sequence[str] = inv

      def fmt_step() -> bool:
        return do_check_fmt(repo, runner, inventory=inv_seq)

      def policy_step() -> bool:
        return do_check_policy(repo, inventory=inv_seq)

      def doc_step() -> bool:
        return do_check_doc(repo, inventory=inv_seq)

    checks: list[Callable[[], bool]] = [
      fmt_step,
      lambda: do_check_lint(repo, runner=runner),
      lambda: do_check_type(repo, runner),
      policy_step,
      doc_step,
      lambda: do_check_vendor(repo),
      lambda: do_check_pytest('ztest', repo, runner=runner),
      lambda: do_check_pytest('ptest', repo, runner=runner),
      lambda: do_check_btest(repo, runner=runner),
      lambda: do_check_test(repo, runner=runner),
    ]
    if not skip_commit:
      checks.append(lambda: do_check_commit(repo))
      checks.append(lambda: do_check_history(repo, runner))
    ok = True
    for check in checks:
      if not check():
        ok = False
    return ok

  return timed_step('check', _step)


@click.group(
  cls=AliasedGroup,
  name='0',
  aliases={
    'f': 'fix',
    'c': 'check',
    'r': 'run',
    'p': 'proj',
    'a': 'agent',
    'w': 'watch',
  },
  invoke_without_command=True,
  help='Pentagram repository command plane.',
)
@click.option(
  '-w',
  '--watch',
  is_flag=True,
  help='Watch repository changes via Watchman and run incremental checks.',
)
@click.pass_context
def cli(ctx: click.Context, watch: bool) -> None:
  if not isinstance(ctx.obj, Path):
    ctx.obj = find_repo_root()
  if watch and ctx.invoked_subcommand is not None:
    raise click.ClickException(
      '--watch cannot be combined with a subcommand.'
    )
  if watch:
    _exit_on_fail(run_watch(_repo(ctx)) == 0)
    return
  if ctx.invoked_subcommand is None:
    click.echo(ctx.get_help())


@cli.command(
  'watch',
  help='Watch repository changes via Watchman and run incremental checks.',
  short_help='Watch changes via Watchman and run incremental checks.',
)
@click.pass_context
def watch_cmd(ctx: click.Context) -> None:
  _exit_on_fail(run_watch(_repo(ctx)) == 0)


@cli.command('help', help='Show root command-plane help.')
@click.pass_context
def help_cmd(ctx: click.Context) -> None:
  assert ctx.parent is not None
  click.echo(ctx.parent.get_help())


cli.add_command(project_group, name='proj')


@cli.group(
  'agent',
  cls=AliasedGroup,
  aliases=AGENT_ALIASES,
  help=(
    'Launch a configured coding agent under sys.md after ambient-state '
    'preflight. Targets bypass interactive permission prompts '
    '(--dangerously-skip-permissions for AGY and Claude; '
    '--dangerously-bypass-approvals-and-sandbox for Codex) and forward '
    'all trailing arguments (including -- and --help) verbatim.'
  ),
  short_help='Launch a configured coding agent under sys.md.',
)
def agent_group() -> None:
  pass


class _PassthroughCommand(click.Command):
  def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
    ctx.args = list(args)
    return []


def _make_agent_command(target_name: str) -> click.Command:
  config = AGENT_CONFIGURATIONS[target_name]
  bypass_flag = (
    '--dangerously-bypass-approvals-and-sandbox'
    if config.executable == 'codex'
    else '--dangerously-skip-permissions'
  )
  description = (
    f'Launch {config.executable} ({config.model}) with {bypass_flag}; '
    'forwards all trailing arguments (including -- and --help) verbatim.'
  )

  @click.command(
    target_name,
    cls=_PassthroughCommand,
    help=description,
    short_help=description,
  )
  @click.pass_context
  def _agent_cmd(ctx: click.Context) -> None:
    launch_agent(target_name, tuple(ctx.args), repo=_repo(ctx))

  return _agent_cmd


for _target in AGENT_CONFIGURATIONS:
  agent_group.add_command(_make_agent_command(_target))


@cli.command(
  'run',
  cls=_PassthroughCommand,
  help=(
    'Run boot_shell; forwards all trailing arguments '
    '(including -- and --help) verbatim.'
  ),
  short_help=(
    'Run boot_shell (forwards all trailing arguments, '
    'including -- and --help, verbatim).'
  ),
)
@click.pass_context
def run_cmd_entry(ctx: click.Context) -> None:
  run_boot(tuple(ctx.args), repo=_repo(ctx))


@cli.group(
  'fix',
  cls=AliasedGroup,
  aliases={'f': 'fmt', 'l': 'lint'},
  invoke_without_command=True,
  help='Apply lint fixes and format the codebase.',
)
@click.pass_context
def fix_group(ctx: click.Context) -> None:
  if ctx.invoked_subcommand is None:
    _exit_on_fail(do_fix_all(_repo(ctx)))


@fix_group.command(
  'fmt',
  help='Format Rust, Python, Markdown/JSON/TOML, and Nix files.',
)
@click.pass_context
def fix_fmt_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_fix_fmt(_repo(ctx)))


@fix_group.command(
  'lint',
  help=(
    'Apply Ruff and Cargo fixit lint fixes, then run Clippy '
    '(optionally scoped to Cargo PACKAGE).'
  ),
  short_help='Apply Python and Rust lint fixes.',
)
@click.argument('package', required=False)
@click.pass_context
def fix_lint_cmd(ctx: click.Context, package: str | None) -> None:
  _exit_on_fail(do_fix_lint(_repo(ctx), package))


@cli.group(
  'check',
  cls=AliasedGroup,
  aliases={
    'f': 'fmt',
    'l': 'lint',
    'p': 'policy',
    'd': 'doc',
    'v': 'vendor',
    'bt': 'btest',
    't': 'test',
    'm': 'commit',
    'h': 'history',
    'ch': 'changelog',
  },
  invoke_without_command=True,
  help='Run repository checks (all checks when no subcommand is given).',
)
@click.option(
  '-s',
  '--skip-commit',
  is_flag=True,
  help='Skip commit message and history checks (grouped 0 check only).',
)
@click.pass_context
def check_group(ctx: click.Context, skip_commit: bool) -> None:
  if skip_commit and ctx.invoked_subcommand is not None:
    raise click.ClickException(
      '--skip-commit cannot be combined with a subcommand.'
    )
  if ctx.invoked_subcommand is None:
    _exit_on_fail(do_check_all(_repo(ctx), skip_commit=skip_commit))


@check_group.command(
  'fmt',
  help='Check Rust, Python, Markdown/JSON/TOML, and Nix formatting.',
  short_help='Check Rust, Python, Markdown, and Nix formatting.',
)
@click.pass_context
def check_fmt_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_fmt(_repo(ctx)))


@check_group.command(
  'lint',
  help=(
    'Run Ruff and Clippy lint checks (optionally scoped to Cargo PACKAGE).'
  ),
  short_help='Run Python and Rust lint checks.',
)
@click.argument('package', required=False)
@click.pass_context
def check_lint_cmd(ctx: click.Context, package: str | None) -> None:
  _exit_on_fail(do_check_lint(_repo(ctx), package))


@check_group.command(
  'type',
  help='Run ty static type checking across Python code and tests.',
)
@click.pass_context
def check_type_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_type(_repo(ctx)))


@check_group.command(
  'policy',
  help='Check repository file and directory naming policy.',
)
@click.pass_context
def check_policy_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_policy(_repo(ctx)))


@check_group.command(
  'doc',
  help='Validate Markdown headings, links, indexes, and test companions.',
  short_help='Validate Markdown docs, links, indexes, and companions.',
)
@click.pass_context
def check_doc_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_doc(_repo(ctx)))


@check_group.command(
  'vendor',
  help=(
    'Validate vendored Cargo snapshots, dup.toml, hygiene, '
    'manifest closure, and SPDX licences.'
  ),
  short_help='Validate vendored Cargo snapshots and closure.',
)
@click.pass_context
def check_vendor_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_vendor(_repo(ctx)))


def _pytest_command(suite: str, description: str) -> click.Command:
  suite_dir = PYTEST_SUITE_DIRS[suite]

  @click.command(suite, help=description)
  @click.option(
    '-k',
    'keyword',
    default=None,
    help='Filter tests by pytest keyword expression.',
  )
  @click.option(
    '-m',
    'marker',
    default=None,
    help='Filter tests by pytest marker expression.',
  )
  @click.option(
    '--nodeid',
    'nodeids',
    multiple=True,
    help=(
      "Select a test node ID ('<file>_test.py::<test>' or "
      f"'{suite_dir}/<file>_test.py::<test>'); repeatable."
    ),
  )
  @click.option(
    '--parallel/--no-parallel',
    default=None,
    help=(
      'Force pytest-xdist parallel workers or single-process execution.'
    ),
  )
  @click.pass_context
  def _cmd(
    ctx: click.Context,
    keyword: str | None,
    marker: str | None,
    nodeids: tuple[str, ...],
    parallel: bool | None,
  ) -> None:
    _exit_on_fail(
      do_check_pytest(
        suite,
        _repo(ctx),
        keyword=keyword,
        marker=marker,
        nodeids=nodeids,
        parallel=parallel,
      )
    )

  return _cmd


check_group.add_command(
  _pytest_command('ztest', 'Run command-plane Python tests in zero/.'),
  name='ztest',
)
check_group.add_command(
  _pytest_command('ptest', 'Run project workflow Python tests in proj/.'),
  name='ptest',
)


@check_group.command(
  'btest',
  help=(
    'Run Rust bootstrap tests with warnings denied and per-test timings '
    '(optional PACKAGE and TEST_NAME).'
  ),
  short_help='Run Rust bootstrap tests.',
)
@click.argument('package', required=False)
@click.argument('test_name', required=False)
@click.option(
  '-n',
  '--nocapture',
  is_flag=True,
  help='Show stdout and stderr from passing Rust tests.',
)
@click.option(
  '--exact',
  is_flag=True,
  help='Match TEST_NAME exactly instead of by substring.',
)
@click.pass_context
def check_btest_cmd(
  ctx: click.Context,
  package: str | None,
  test_name: str | None,
  nocapture: bool,
  exact: bool,
) -> None:
  _exit_on_fail(
    do_check_btest(
      _repo(ctx),
      package,
      test_name,
      nocapture=nocapture,
      exact=exact,
    )
  )


@check_group.command(
  'test',
  help=(
    'Run core .penta language tests via boot_shell '
    "(optional PATH, defaults to 'core')."
  ),
  short_help='Run core .penta language tests.',
)
@click.argument('path', required=False, default='core')
@click.pass_context
def check_test_cmd(ctx: click.Context, path: str) -> None:
  _exit_on_fail(do_check_test(_repo(ctx), path))


@check_group.command(
  'commit',
  help='Validate the exported Git HEAD commit message.',
)
@click.pass_context
def check_commit_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_commit(_repo(ctx)))


@check_group.command(
  'history',
  help='Validate exported Git history with Cocogitto (cog check).',
)
@click.pass_context
def check_history_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_history(_repo(ctx)))


@check_group.command(
  'changelog',
  help='Generate changelog preview via git cliff.',
)
@click.pass_context
def check_changelog_cmd(ctx: click.Context) -> None:
  _exit_on_fail(do_check_changelog(_repo(ctx)))


def main(argv: Sequence[str] | None = None) -> None:
  try:
    repo = find_repo_root()
    prev = Path.cwd()
    os.chdir(repo)
  except ZeroError as err:
    if str(err):
      click.ClickException(str(err)).show()
    sys.exit(err.exit_code)
  except OSError as err:
    click.ClickException(str(err)).show()
    sys.exit(1)
  try:
    cli.main(
      args=list(argv) if argv is not None else None,
      prog_name='0',
      obj=repo,
    )
  finally:
    os.chdir(prev)
