from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import textwrap
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Never

import click
import pytest
from click.testing import CliRunner

from proj.db import create_project_db
from zero.cli import (
  AliasedGroup,
  cli,
  do_check_all,
  do_check_btest,
  do_check_commit,
  do_check_fmt,
  do_check_lint,
  do_check_pytest,
  do_check_test,
  do_fix,
  main,
  validate_nodeid,
)
from zero.lib import (
  PYTEST_PARALLEL_THRESHOLD,
  Diagnostic,
  ZeroError,
  btest_cmd,
  repo_files,
)
from zero.tst import (
  init_git_repo,
  ram_tempdir,
  run_git,
  scrub_git_environ,
)

_BUCK_FMT_CMD = ['buck2', 'bxl', '-m', 'debug', 'buck//format.bxl:check']
_BUCK_LINT_CMD = ['buck2', 'bxl', '-m', 'debug', 'buck//clippy.bxl:check']
_CORE_TEST_CMD = [
  'buck2',
  'run',
  '-m',
  'debug',
  '//boot/shell:boot_shell',
  '--',
  'test',
  'core',
]


@pytest.fixture
def shm_repo(monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
  with ram_tempdir(prefix='zero-cli-test-') as root:
    home = root / 'home'
    home.mkdir()
    repo = root / 'repo'
    env = scrub_git_environ(monkeypatch, home)
    init_git_repo(repo, env=env)
    (repo / '.gitignore').write_text(
      '__pycache__\n/.buckconfig.local\n/.tmp/\n/buck-out\n/result-*\n',
      encoding='utf-8',
    )
    (repo / '.buckconfig').write_text(
      '[project]\n  ignore = .git, .jj, .tmp, __pycache__, buck-out, '
      'result-*\n',
      encoding='utf-8',
    )
    (repo / '.watchmanconfig').write_text(
      '{"ignore_dirs": [".git", ".jj", "/.tmp", "__pycache__", '
      '"/buck-out"]}\n',
      encoding='utf-8',
    )
    (repo / 'zero').mkdir()
    (repo / 'zero' / '__main__.py').write_text('', encoding='utf-8')
    (repo / 'zero' / 'watch.py').write_text(
      "IGNORED_DIRS = frozenset({'.buckconfig.local', '.git', '.jj', "
      "'.tmp', '__pycache__', 'buck-out'})\n",
      encoding='utf-8',
    )
    (repo / 'README.md').write_text('# Root\n', encoding='utf-8')
    (repo / 'a.nix').write_text('{}\n', encoding='utf-8')
    (repo / 'workspace.bzl').write_text(
      'rust_members = ["boot/lex", "boot/shell"]\n', encoding='utf-8'
    )
    (repo / 'buck').mkdir()
    (repo / 'buck' / 'format.bxl').write_text('', encoding='utf-8')
    run_git(
      [
        'add',
        '.buckconfig',
        '.gitignore',
        '.watchmanconfig',
        'README.md',
        'a.nix',
        'buck/format.bxl',
        'workspace.bzl',
        'zero/__main__.py',
        'zero/watch.py',
      ],
      repo=repo,
      env=env,
    )
    run_git(['commit', '-q', '-m', 'feat: init'], repo=repo, env=env)
    yield repo


def test_help_and_check_option_errors(shm_repo: Path) -> None:
  runner = CliRunner()
  bare = runner.invoke(cli, [], obj=shm_repo)
  help_sub = runner.invoke(cli, ['help'], obj=shm_repo)
  help_flag = runner.invoke(cli, ['--help'], obj=shm_repo)
  assert bare.exit_code == 0
  assert help_sub.exit_code == 0
  assert help_flag.exit_code == 0
  assert bare.output == help_sub.output
  assert bare.output == help_flag.output

  extra = runner.invoke(cli, ['help', 'extra'], obj=shm_repo)
  assert extra.exit_code == 2

  for args in (['check', '--skip-commit', 'fmt'], ['c', '-s', 'f']):
    res = runner.invoke(cli, args, obj=shm_repo)
    assert res.exit_code != 0
    assert (
      '--skip-commit cannot be combined with a subcommand.' in res.output
    )

  for args in (
    ['check', '--release', 'btest'],
    ['c', '--debug', 'test'],
  ):
    res = runner.invoke(cli, args, obj=shm_repo)
    assert res.exit_code != 0
    assert (
      '--release/--debug cannot be combined with a subcommand.'
      in res.output
    )


def test_cli_help_renders_aliases_and_descriptions(shm_repo: Path) -> None:
  runner = CliRunner()

  root = runner.invoke(cli, ['--help'], obj=shm_repo)
  assert root.exit_code == 0
  for expected in (
    'Pentagram repository command plane.',
    '-w, --watch',
    'agent (a)',
    'check (c)',
    'fix (f)',
    'proj (p)',
    'run (r)',
    'watch (w)',
    'forwards all trailing arguments',
  ):
    assert expected in root.output

  agent = runner.invoke(cli, ['agent', '--help'], obj=shm_repo)
  assert agent.exit_code == 0
  for expected in (
    'agy-argon-yolo (argon)',
    'agy-carbon-yolo (carbon)',
    'agy-flash-yolo (flash)',
    'claude-fable-yolo (fable)',
    'claude-sonnet-yolo (sonnet)',
    'codex-astra-yolo (astra)',
    'codex-luna-yolo (luna)',
    'codex-sol-yolo (sol)',
    '--dangerously-skip-permissions',
    '--dangerously-bypass-approvals-and-sandbox',
    'forwards all trailing arguments',
  ):
    assert expected in agent.output

  fix_help = runner.invoke(cli, ['fix', '--help'], obj=shm_repo)
  assert fix_help.exit_code == 0
  assert 'Format Python, Markdown/JSON/TOML, Nix, Starlark' in (
    fix_help.output
  )
  assert 'Commands:' not in fix_help.output

  check_help = runner.invoke(cli, ['check', '--help'], obj=shm_repo)
  assert check_help.exit_code == 0
  for expected in (
    '-s, --skip-commit',
    '--release / --debug',
    'btest (bt)',
    'buck (b)',
    'changelog (ch)',
    'commit (m)',
    'doc (d)',
    'fmt (f)',
    'history (h)',
    'lint (l)',
    'policy (p)',
    'test (t)',
    'vendor (v)',
  ):
    assert expected in check_help.output

  ztest_help = runner.invoke(
    cli, ['check', 'ztest', '--help'], obj=shm_repo
  )
  assert ztest_help.exit_code == 0
  assert "'<file>_test.py::<test>'" in ztest_help.output
  assert "'zero/<file>_test.py::<test>'" in ztest_help.output

  ptest_help = runner.invoke(
    cli, ['check', 'ptest', '--help'], obj=shm_repo
  )
  assert ptest_help.exit_code == 0
  assert "'proj/<file>_test.py::<test>'" in ptest_help.output

  btest_help = runner.invoke(
    cli, ['check', 'btest', '--help'], obj=shm_repo
  )
  assert btest_help.exit_code == 0
  assert '--release / --debug' in btest_help.output

  test_help = runner.invoke(cli, ['check', 'test', '--help'], obj=shm_repo)
  assert test_help.exit_code == 0
  assert test_help.output == (
    'Usage: 0 check test [OPTIONS] [PATH]\n'
    '\n'
    '  Run core .penta language tests via boot_shell '
    '(optional PATH, defaults to\n'
    "  'core').\n"
    '\n'
    'Options:\n'
    '  --release / --debug  Build and run boot_shell in release or debug '
    'mode.\n'
    '  --help               Show this message and exit.\n'
  )


def test_fix_aborts_on_first_failure(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  calls: list[list[str]] = []
  buck_diff_calls = 0

  def fake_apply_diffs(repo: Path, *, runner: object = None) -> bool:
    nonlocal buck_diff_calls
    del runner
    assert repo == shm_repo
    buck_diff_calls += 1
    return True

  monkeypatch.setattr('zero.cli.apply_buck_fmt_diffs', fake_apply_diffs)

  def fail_ruff(cmd: Sequence[str], cwd: Path | None) -> int:
    assert cwd == shm_repo
    calls.append(list(cmd))
    return 1 if cmd[:2] == ['ruff', 'format'] else 0

  assert do_fix(shm_repo, runner=fail_ruff) is False
  assert calls == [['ruff', 'format']]
  assert buck_diff_calls == 0

  calls.clear()
  assert (
    do_fix(shm_repo, runner=lambda cmd, _cwd: calls.append(list(cmd)) or 0)
    is True
  )
  assert calls == [
    ['ruff', 'format'],
    ['dprint', 'fmt'],
    ['nixfmt', '--', 'a.nix'],
    ['buildifier', '-mode=fix', '--', 'workspace.bzl'],
    ['buildifier', '-mode=fix', '-type=bzl', '--', 'buck/format.bxl'],
  ]
  assert buck_diff_calls == 1

  def fail_diffs(_repo: Path, *, runner: object = None) -> bool:
    del runner
    raise ZeroError('buck-fmt diff failed: boom')

  monkeypatch.setattr('zero.cli.apply_buck_fmt_diffs', fail_diffs)
  assert do_fix(shm_repo, runner=lambda _cmd, _cwd: 0) is False


def test_check_non_short_circuit_and_skip_commit(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  calls: list[list[str]] = []
  buck_calls: list[Path] = []
  vendor_calls: list[Path] = []

  def fake_check_buck(repo: Path) -> list[Diagnostic]:
    buck_calls.append(repo)
    return []

  def fake_check_vendor(repo: Path) -> list[Diagnostic]:
    vendor_calls.append(repo)
    return []

  monkeypatch.setattr('zero.cli.check_buck', fake_check_buck)
  monkeypatch.setattr('zero.cli.check_vendor', fake_check_vendor)

  def fail_first(cmd: Sequence[str], _cwd: Path | None) -> int:
    calls.append(list(cmd))
    return 1 if cmd[0] in ('buck2', 'ruff') else 0

  assert do_check_fmt(shm_repo, runner=fail_first) is False
  assert calls == [
    ['ruff', 'format', '--check'],
    ['dprint', 'check'],
    ['nixfmt', '--check', '--', 'a.nix'],
    ['buildifier', '-mode=check', '--', 'workspace.bzl'],
    ['buildifier', '-mode=check', '-type=bzl', '--', 'buck/format.bxl'],
    _BUCK_FMT_CMD,
  ]

  calls.clear()
  assert do_check_lint(shm_repo, 'boot_shell', runner=fail_first) is False
  assert calls == [
    ['ruff', 'check'],
    [
      'buck2',
      'bxl',
      '-m',
      'debug',
      'buck//clippy.bxl:check',
      '--',
      '--target',
      'root//boot/shell:clippy',
    ],
  ]

  calls.clear()
  assert do_check_lint(shm_repo, 'unknown', runner=fail_first) is False
  assert calls == [['ruff', 'check']]

  calls.clear()
  assert (
    do_check_all(shm_repo, skip_commit=False, runner=fail_first) is False
  )
  expected_all = [
    ['ruff', 'format', '--check'],
    ['dprint', 'check'],
    ['nixfmt', '--check', '--', 'a.nix'],
    ['buildifier', '-mode=check', '--', 'workspace.bzl'],
    ['buildifier', '-mode=check', '-type=bzl', '--', 'buck/format.bxl'],
    _BUCK_FMT_CMD,
    ['ruff', 'check'],
    _BUCK_LINT_CMD,
    ['ty', 'check', '--python', sys.prefix, '--error-on-warning'],
    ['pytest', 'zero'],
    ['pytest', 'proj'],
    list(btest_cmd()),
    _CORE_TEST_CMD,
    ['cog', 'check'],
  ]
  assert calls == expected_all
  assert buck_calls == [shm_repo]
  assert vendor_calls == [shm_repo]

  run_git(
    ['commit', '--allow-empty', '-q', '-m', 'wip: bad'],
    repo=shm_repo,
  )
  calls.clear()
  ok = do_check_all(
    shm_repo,
    skip_commit=True,
    release=True,
    runner=lambda cmd, _cwd: calls.append(list(cmd)) or 0,
  )
  assert ok is True
  expected_release = [
    *expected_all[:-3],
    list(btest_cmd(release=True)),
    [
      'buck2',
      'run',
      '-m',
      'release',
      '//boot/shell:boot_shell',
      '--',
      'test',
      'core',
    ],
  ]
  assert calls == expected_release
  assert buck_calls == [shm_repo, shm_repo]
  assert vendor_calls == [shm_repo, shm_repo]
  assert (
    do_check_all(
      shm_repo,
      skip_commit=False,
      runner=lambda cmd, _cwd: calls.append(list(cmd)) or 0,
    )
    is False
  )
  assert buck_calls == [shm_repo, shm_repo, shm_repo]
  assert vendor_calls == [shm_repo, shm_repo, shm_repo]


def test_check_commit_displays_head_sha_and_subject(
  shm_repo: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  sha = run_git(
    ['rev-parse', '--short', 'HEAD'],
    repo=shm_repo,
    capture_output=True,
  ).stdout.strip()
  assert do_check_commit(shm_repo) is True
  captured = capsys.readouterr()
  out_lines = captured.out.splitlines()
  assert out_lines[0] == f'Checking HEAD {sha}: feat: init'
  assert out_lines[1].startswith('[PASS] commit-msg (')
  assert captured.err == ''

  run_git(
    ['commit', '--allow-empty', '-q', '-m', 'wip: temp'],
    repo=shm_repo,
  )
  bad_sha = run_git(
    ['rev-parse', '--short', 'HEAD'],
    repo=shm_repo,
    capture_output=True,
  ).stdout.strip()
  assert do_check_commit(shm_repo) is False
  bad_captured = capsys.readouterr()
  bad_out = bad_captured.out.splitlines()
  assert bad_out[0] == f'Checking HEAD {bad_sha}: wip: temp'
  assert bad_out[1].startswith('[FAIL] commit-msg (')
  assert (
    bad_captured.err
    == 'COMMIT_EDITMSG:1: subject must match Conventional Commit format '
    'without trailing "."\n'
  )


def test_pytest_nodeid_validation_and_btest_argv(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  assert validate_nodeid('zero', 'lib_test.py::test_x') == (
    'zero/lib_test.py::test_x'
  )
  assert validate_nodeid('zero', 'zero/lib_test.py::test_x') == (
    'zero/lib_test.py::test_x'
  )
  assert validate_nodeid('zero', 'zero/agent/agy_test.py::test_a') == (
    'zero/agent/agy_test.py::test_a'
  )
  assert validate_nodeid('zero', 'zero/zero/lib_test.py::test_x') == (
    'zero/zero/lib_test.py::test_x'
  )
  bad_nodeids = (
    'lib_test.py',
    '::test_x',
    'lib_test.py::',
    '/abs_test.py::test_x',
    '../up_test.py::test_x',
    'zero/../up_test.py::test_x',
    'zero/::test_x',
    'lib.py::test_x',
    'zero/lib.py::test_x',
  )
  for raw in bad_nodeids:
    with pytest.raises(ZeroError) as err_info:
      validate_nodeid('zero', raw)
    assert str(err_info.value) == (
      f'Invalid node ID: {raw!r}. '
      "Expected '<file>_test.py::<test>' or "
      "'zero/<file>_test.py::<test>'."
    )

  calls: list[list[str]] = []

  def rec(cmd: Sequence[str], _cwd: Path | None) -> int:
    calls.append(list(cmd))
    return 0

  assert do_check_pytest('ztest', shm_repo, runner=rec) is True
  assert (
    do_check_pytest('ztest', shm_repo, parallel=True, runner=rec) is True
  )
  many_tests = '\n'.join(
    f'def test_{i}() -> None:\n  pass\n'
    for i in range(PYTEST_PARALLEL_THRESHOLD)
  )
  (shm_repo / 'zero' / 'many_test.py').write_text(
    many_tests, encoding='utf-8'
  )
  assert do_check_pytest('ztest', shm_repo, runner=rec) is True
  assert (
    do_check_pytest('ztest', shm_repo, parallel=False, runner=rec) is True
  )
  assert (
    do_check_pytest(
      'ptest', shm_repo, keyword='db', marker='fast', runner=rec
    )
    is True
  )
  assert (
    do_check_pytest(
      'ztest',
      shm_repo,
      nodeids=('zero/lib_test.py::test_a',),
      parallel=True,
      runner=rec,
    )
    is True
  )
  assert do_check_btest(shm_repo, runner=rec) is True
  assert (
    do_check_btest(
      shm_repo,
      'boot_shell',
      'test_x',
      release=True,
      nocapture=True,
      exact=True,
      runner=rec,
    )
    is True
  )
  assert do_check_test(shm_repo, runner=rec) is True
  assert (
    do_check_test(
      shm_repo, 'core/math.test.penta', release=True, runner=rec
    )
    is True
  )

  test_calls: list[tuple[str, bool]] = []

  def fake_check_test(
    repo: Path,
    path: str = 'core',
    *,
    release: bool = False,
    runner: object = None,
  ) -> bool:
    del runner
    assert repo == shm_repo
    test_calls.append((path, release))
    return True

  monkeypatch.setattr('zero.cli.do_check_test', fake_check_test)
  runner = CliRunner()
  assert runner.invoke(cli, ['check', 'test'], obj=shm_repo).exit_code == 0
  assert (
    runner.invoke(
      cli, ['c', 't', '--release', 'core/sub.test.penta'], obj=shm_repo
    ).exit_code
    == 0
  )
  assert test_calls == [('core', False), ('core/sub.test.penta', True)]

  assert calls == [
    ['pytest', 'zero'],
    ['pytest', '-n', 'auto', 'zero'],
    ['pytest', '-n', 'auto', 'zero'],
    ['pytest', 'zero'],
    ['pytest', '-k', 'db', '-m', 'fast', 'proj'],
    ['pytest', '-n', 'auto', 'zero/lib_test.py::test_a'],
    list(btest_cmd()),
    list(
      btest_cmd(
        '//boot/shell:test',
        'test_x',
        release=True,
        nocapture=True,
        exact=True,
      )
    ),
    _CORE_TEST_CMD,
    [
      'buck2',
      'run',
      '-m',
      'release',
      '//boot/shell:boot_shell',
      '--',
      'test',
      'core/math.test.penta',
    ],
  ]


def test_run_passthrough_proj_mount_and_main_chdir(
  shm_repo: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  seen_run: list[tuple[tuple[str, ...], Path | None]] = []

  def fake_run_boot(
    args: Sequence[str], *, repo: Path | None = None
  ) -> Never:
    seen_run.append((tuple(args), repo))
    raise SystemExit(0)

  monkeypatch.setattr('zero.cli.run_boot', fake_run_boot)
  runner = CliRunner()
  for args in (['r', '--help', '--watch', 'core'], ['r', '--', '--help']):
    res = runner.invoke(cli, args, obj=shm_repo)
    assert res.exit_code == 0
  assert seen_run == [
    (('--help', '--watch', 'core'), shm_repo),
    (('--', '--help'), shm_repo),
  ]

  proj_res = runner.invoke(cli, ['p', 'list'], obj=shm_repo)
  assert proj_res.exit_code == 0
  assert proj_res.output == (
    'Name  Status  Objective  Summary  Next action\n'
    '----  ------  ---------  -------  -----------\n'
  )

  nested = shm_repo / 'nested'
  nested.mkdir()
  prev = Path.cwd()
  os.chdir(nested)
  try:
    with pytest.raises(SystemExit) as ok_exit:
      main(['help'])
    assert ok_exit.value.code == 0
    assert Path.cwd() == nested.resolve()

    with pytest.raises(SystemExit) as err_exit:
      main(['help', 'extra'])
    assert err_exit.value.code == 2
    assert Path.cwd() == nested.resolve()
  finally:
    os.chdir(prev)

  with ram_tempdir(prefix='zero-no-repo-') as outside:
    os.chdir(outside)
    try:
      capsys.readouterr()
      with pytest.raises(SystemExit) as missing_exit:
        main(['help'])
      assert missing_exit.value.code == 1
      assert capsys.readouterr().err == (
        'Error: zero/__main__.py not found in parent directories.\n'
      )
    finally:
      os.chdir(prev)


def test_check_all_handles_unborn_head_without_aborting(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='zero-unborn-') as root:
    home = root / 'home'
    home.mkdir()
    unborn = root / 'repo'
    env = scrub_git_environ(monkeypatch, home)
    init_git_repo(unborn, env=env)
    (unborn / 'README.md').write_text('# Root\n', encoding='utf-8')
    monkeypatch.setattr('zero.cli.check_buck', lambda _repo: [])
    monkeypatch.setattr('zero.cli.check_vendor', lambda _repo: [])
    calls: list[list[str]] = []
    ok = do_check_all(
      unborn,
      skip_commit=False,
      runner=lambda cmd, _cwd: calls.append(list(cmd)) or 0,
    )
    assert ok is False
    assert calls == [
      ['ruff', 'format', '--check'],
      ['dprint', 'check'],
      _BUCK_FMT_CMD,
      ['ruff', 'check'],
      _BUCK_LINT_CMD,
      ['ty', 'check', '--python', sys.prefix, '--error-on-warning'],
      ['pytest', 'zero'],
      ['pytest', 'proj'],
      list(btest_cmd()),
      _CORE_TEST_CMD,
      ['cog', 'check'],
    ]


def test_check_all_contains_count_pytest_tests_error(
  shm_repo: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  bad_test = shm_repo / 'zero' / 'bad_test.py'
  bad_test.write_bytes(b'\xff\xfe')
  monkeypatch.setattr('zero.cli.check_buck', lambda _repo: [])
  monkeypatch.setattr('zero.cli.check_vendor', lambda _repo: [])
  calls: list[list[str]] = []
  ok = do_check_all(
    shm_repo,
    skip_commit=True,
    runner=lambda cmd, _cwd: calls.append(list(cmd)) or 0,
  )
  assert ok is False
  captured = capsys.readouterr()
  assert '[FAIL] ztest (' in captured.out
  assert '[PASS] ptest (' in captured.out
  assert 'Error: Failed to read zero/bad_test.py:' in captured.err
  assert calls == [
    ['ruff', 'format', '--check'],
    ['dprint', 'check'],
    ['nixfmt', '--check', '--', 'a.nix'],
    ['buildifier', '-mode=check', '--', 'workspace.bzl'],
    ['buildifier', '-mode=check', '-type=bzl', '--', 'buck/format.bxl'],
    _BUCK_FMT_CMD,
    ['ruff', 'check'],
    _BUCK_LINT_CMD,
    ['ty', 'check', '--python', sys.prefix, '--error-on-warning'],
    ['pytest', 'proj'],
    list(btest_cmd()),
    _CORE_TEST_CMD,
  ]


def test_agent_passthrough_and_aliases(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  seen: list[tuple[str, tuple[str, ...], Path | None]] = []

  def fake_launch(
    target: str, args: Sequence[str], *, repo: Path | None = None
  ) -> None:
    seen.append((target, tuple(args), repo))

  monkeypatch.setattr('zero.cli.launch_agent', fake_launch)
  runner = CliRunner()

  help_res = runner.invoke(cli, ['agent', '--help'], obj=shm_repo)
  assert help_res.exit_code == 0
  for target in (
    'agy-argon-yolo',
    'agy-carbon-yolo',
    'agy-flash-yolo',
    'claude-fable-yolo',
    'claude-sonnet-yolo',
    'codex-astra-yolo',
    'codex-luna-yolo',
    'codex-sol-yolo',
  ):
    assert target in help_res.output

  for cli_args in (
    ['a', 'flash', '--help', '--foo', 'bar'],
    ['a', 'flash', '--', '--foo'],
    ['agent', 'codex-luna-yolo', '--cd', 'x'],
    ['a', 'sonnet', '--continue'],
    ['a', 'argon'],
    ['a', 'carbon'],
    ['a', 'sol'],
    ['a', 'astra'],
    ['a', 'fable'],
  ):
    res = runner.invoke(cli, cli_args, obj=shm_repo)
    assert res.exit_code == 0

  assert seen == [
    ('agy-flash-yolo', ('--help', '--foo', 'bar'), shm_repo),
    ('agy-flash-yolo', ('--', '--foo'), shm_repo),
    ('codex-luna-yolo', ('--cd', 'x'), shm_repo),
    ('claude-sonnet-yolo', ('--continue',), shm_repo),
    ('agy-argon-yolo', (), shm_repo),
    ('agy-carbon-yolo', (), shm_repo),
    ('codex-sol-yolo', (), shm_repo),
    ('codex-astra-yolo', (), shm_repo),
    ('claude-fable-yolo', (), shm_repo),
  ]

  bad = runner.invoke(cli, ['a', 'unknown'], obj=shm_repo)
  assert bad.exit_code == 2

  def exit_launch(
    _target: str, _args: Sequence[str], *, repo: Path | None = None
  ) -> None:
    raise ZeroError(exit_code=143)

  monkeypatch.setattr('zero.cli.launch_agent', exit_launch)
  sig_res = runner.invoke(cli, ['a', 'flash'], obj=shm_repo)
  assert sig_res.exit_code == 143
  assert sig_res.output == ''

  def fail_launch(
    _target: str, _args: Sequence[str], *, repo: Path | None = None
  ) -> None:
    raise ZeroError('preflight failed')

  monkeypatch.setattr('zero.cli.launch_agent', fail_launch)
  err_res = runner.invoke(cli, ['a', 'flash'], obj=shm_repo)
  assert err_res.exit_code == 1
  assert err_res.output == 'Error: preflight failed\n'


def test_watch_cli_wiring(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  seen: list[Path] = []
  return_codes = iter([0, 0, 1])

  def fake_run_watch(repo: Path) -> int:
    seen.append(repo)
    return next(return_codes)

  monkeypatch.setattr('zero.cli.run_watch', fake_run_watch)
  runner = CliRunner()

  for args in (['watch'], ['w'], ['-w']):
    res = runner.invoke(cli, args, obj=shm_repo)
    expected_code = 1 if args == ['-w'] else 0
    assert res.exit_code == expected_code

  assert seen == [shm_repo, shm_repo, shm_repo]

  bad = runner.invoke(cli, ['-w', 'check'], obj=shm_repo)
  assert bad.exit_code != 0
  assert '--watch cannot be combined with a subcommand.' in bad.output


def test_aliased_group_and_zero_error_cli_boundary(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  @click.group(cls=AliasedGroup, aliases={'c': 'check'})
  def group() -> None:
    pass

  @group.command('check')
  def check_cmd() -> None:
    click.echo('ran-check')

  @group.command('fail')
  def fail_cmd() -> None:
    raise ZeroError('custom error', exit_code=3)

  @group.command('silent')
  def silent_cmd() -> None:
    raise ZeroError('', exit_code=4)

  runner = CliRunner()
  assert runner.invoke(group, ['check']).output == 'ran-check\n'
  assert runner.invoke(group, ['c']).output == 'ran-check\n'
  assert runner.invoke(group, ['ch']).exit_code == 2
  assert 'check (c)' in runner.invoke(group, ['--help']).output

  fail_res = runner.invoke(group, ['fail'])
  assert fail_res.exit_code == 3
  assert fail_res.output == 'Error: custom error\n'

  silent_res = runner.invoke(group, ['silent'])
  assert silent_res.exit_code == 4
  assert silent_res.output == ''

  def fail_run_boot(
    _args: Sequence[str], *, repo: Path | None = None
  ) -> Never:
    assert repo == shm_repo
    raise ZeroError('Failed to launch boot_shell: missing')

  monkeypatch.setattr('zero.cli.run_boot', fail_run_boot)
  run_res = runner.invoke(cli, ['r'], obj=shm_repo)
  assert run_res.exit_code == 1
  assert run_res.output == 'Error: Failed to launch boot_shell: missing\n'


def test_check_all_reuses_single_repo_files_inventory(
  shm_repo: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  ls_calls = 0

  def counting_ls(
    repo: Path, *, exclude_vendor_snapshots: bool = False
  ) -> list[str]:
    nonlocal ls_calls
    ls_calls += 1
    assert exclude_vendor_snapshots is False
    return repo_files(repo)

  def forbidden_ls(
    _repo: Path, *, exclude_vendor_snapshots: bool = False
  ) -> list[str]:
    del exclude_vendor_snapshots
    raise AssertionError('unexpected duplicate repo_files call')

  monkeypatch.setattr('zero.cli.repo_files', counting_ls)
  monkeypatch.setattr('zero.lib.repo_files', forbidden_ls)
  monkeypatch.setattr('zero.repo_policy.repo_files', forbidden_ls)
  monkeypatch.setattr('zero.doc_lint.repo_files', forbidden_ls)
  monkeypatch.setattr('zero.cli.check_buck', lambda _repo: [])
  monkeypatch.setattr('zero.cli.check_vendor', lambda _repo: [])

  ok = do_check_all(
    shm_repo, skip_commit=True, runner=lambda _cmd, _cwd: 0
  )
  assert ok is True
  assert ls_calls == 1

  fail_calls = 0

  def failing_ls(
    _repo: Path, *, exclude_vendor_snapshots: bool = False
  ) -> list[str]:
    del exclude_vendor_snapshots
    nonlocal fail_calls
    fail_calls += 1
    raise ZeroError('Failed to run fd: broken')

  monkeypatch.setattr('zero.cli.repo_files', failing_ls)
  monkeypatch.setattr('zero.lib.repo_files', failing_ls)
  capsys.readouterr()
  fmt_cmds: list[list[str]] = []
  assert (
    do_check_fmt(
      shm_repo,
      runner=lambda cmd, _cwd: fmt_cmds.append(list(cmd)) or 0,
    )
    is False
  )
  fmt_captured = capsys.readouterr()
  assert fail_calls == 1
  assert fmt_captured.err == 'Error: Failed to run fd: broken\n' * 2
  assert '[FAIL] nix-fmt (' in fmt_captured.out
  assert '[FAIL] starlark-fmt (' in fmt_captured.out
  assert fmt_cmds == [
    ['ruff', 'format', '--check'],
    ['dprint', 'check'],
    _BUCK_FMT_CMD,
  ]

  fail_calls = 0
  monkeypatch.setattr('zero.lib.repo_files', forbidden_ls)
  cmds: list[list[str]] = []
  ok_fail = do_check_all(
    shm_repo,
    skip_commit=True,
    runner=lambda cmd, _cwd: cmds.append(list(cmd)) or 0,
  )
  all_captured = capsys.readouterr()
  assert ok_fail is False
  assert fail_calls == 1
  assert all_captured.err == 'Error: Failed to run fd: broken\n' * 4
  assert '[FAIL] nix-fmt (' in all_captured.out
  assert '[FAIL] starlark-fmt (' in all_captured.out
  assert '[FAIL] repo-policy (' in all_captured.out
  assert '[FAIL] doc-lint (' in all_captured.out
  assert cmds == [
    ['ruff', 'format', '--check'],
    ['dprint', 'check'],
    _BUCK_FMT_CMD,
    ['ruff', 'check'],
    _BUCK_LINT_CMD,
    ['ty', 'check', '--python', sys.prefix, '--error-on-warning'],
    ['pytest', 'zero'],
    ['pytest', 'proj'],
    list(btest_cmd()),
    _CORE_TEST_CMD,
  ]


def _extract_nix_zero_launcher(repo_root: Path) -> str:
  nix_src = (repo_root / 'nix' / 'zero.nix').read_text(encoding='utf-8')
  start_marker = 'final.writeShellScript "zero" \'\'\n'
  end_marker = "\n      '';"
  start = nix_src.index(start_marker) + len(start_marker)
  end = nix_src.index(end_marker, start)
  body = textwrap.dedent(nix_src[start:end]).replace("''$", '$')
  return body.replace(
    '${final.pentagram-python}/bin/python3',
    shlex.quote(sys.executable),
  )


def test_nix_zero_launcher_wrapper() -> None:
  repo_root = Path(__file__).resolve().parent.parent
  script_body = _extract_nix_zero_launcher(repo_root)
  with ram_tempdir(prefix='zero-nix-launcher-') as container:
    launcher = container / 'zero'
    launcher.write_text(f'#!/usr/bin/env bash\n{script_body}\n', 'utf-8')
    launcher.chmod(0o755)

    fake_bin = container / 'fake-bin'
    fake_bin.mkdir()
    bogus_py = fake_bin / 'python3'
    bogus_py.write_text(
      '#!/usr/bin/env bash\necho "shadowed python3" >&2\nexit 99\n',
      encoding='utf-8',
    )
    bogus_py.chmod(0o755)

    repo = container / 'repo'
    nested = repo / 'sub' / 'deep'
    nested.mkdir(parents=True)
    outside = container / 'outside'
    outside.mkdir()
    (repo / 'zero').mkdir()
    (repo / 'zero' / '__init__.py').write_text('', encoding='utf-8')
    (repo / 'zero' / '__main__.py').write_text(
      'import json, os, sys\n'
      'print(json.dumps({\n'
      '  "cwd": os.getcwd(),\n'
      '  "argv": sys.argv[1:],\n'
      '  "executable": sys.executable,\n'
      '  "pythonpath": os.environ.get("PYTHONPATH", ""),\n'
      '}))\n',
      encoding='utf-8',
    )

    base_env = {
      'PATH': f'{fake_bin}:{os.environ["PATH"]}',
      'PYTHONSAFEPATH': '1',
    }

    with_extra = subprocess.run(
      ['bash', str(launcher), 'check', '--skip-commit'],
      cwd=nested,
      env={**base_env, 'PYTHONPATH': '/existing/path'},
      capture_output=True,
      text=True,
      check=False,
    )
    assert with_extra.returncode == 0
    assert with_extra.stderr == ''
    assert json.loads(with_extra.stdout) == {
      'cwd': str(repo.resolve()),
      'argv': ['check', '--skip-commit'],
      'executable': sys.executable,
      'pythonpath': f'{repo.resolve()}:/existing/path',
    }

    without_extra = subprocess.run(
      ['bash', str(launcher), 'help'],
      cwd=nested,
      env=base_env,
      capture_output=True,
      text=True,
      check=False,
    )
    assert without_extra.returncode == 0
    assert without_extra.stderr == ''
    assert json.loads(without_extra.stdout) == {
      'cwd': str(repo.resolve()),
      'argv': ['help'],
      'executable': sys.executable,
      'pythonpath': str(repo.resolve()),
    }

    missing = subprocess.run(
      ['bash', str(launcher), 'help'],
      cwd=outside,
      env=base_env,
      capture_output=True,
      text=True,
      check=False,
    )
    assert missing.returncode == 1
    assert missing.stdout == ''
    assert missing.stderr == (
      'Error: zero/__main__.py not found in parent directories.\n'
    )


def test_main_wires_default_root_to_proj_from_subdirectory(
  shm_repo: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  create_project_db(shm_repo, name='wired', objective='Verify root wiring')
  nested = shm_repo / 'sub' / 'dir'
  nested.mkdir(parents=True)
  prev = Path.cwd()
  os.chdir(nested)
  try:
    capsys.readouterr()
    with pytest.raises(SystemExit) as update_exit:
      main(['proj', 'update', 'wired', '--summary', 'Updated via main'])
    assert update_exit.value.code == 0
    assert Path.cwd() == nested.resolve()

    capsys.readouterr()
    with pytest.raises(SystemExit) as list_exit:
      main(['p', 'list'])
    assert list_exit.value.code == 0
    assert Path.cwd() == nested.resolve()
    assert capsys.readouterr().out == (
      'Name   Status  Objective           Summary           Next action\n'
      '-----  ------  ------------------  ----------------  -----------\n'
      'wired  active  Verify root wiring  Updated via main  -\n'
    )
    assert not (nested / '.tmp').exists()
  finally:
    os.chdir(prev)


def test_check_vendor_subcommand_and_alias(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  seen: list[Path] = []
  results: list[list[Diagnostic] | ZeroError] = [
    [],
    [Diagnostic('vendor', 'directory does not exist')],
    ZeroError('Failed to run buck2 uquery: boom'),
  ]

  def fake_check_vendor(repo: Path) -> list[Diagnostic]:
    seen.append(repo)
    outcome = results.pop(0)
    if isinstance(outcome, ZeroError):
      raise outcome
    return outcome

  monkeypatch.setattr('zero.cli.check_vendor', fake_check_vendor)
  runner = CliRunner()

  ok = runner.invoke(cli, ['check', 'vendor'], obj=shm_repo)
  assert ok.exit_code == 0
  assert '[PASS] vendor (' in ok.output

  fail = runner.invoke(cli, ['c', 'v'], obj=shm_repo)
  assert fail.exit_code == 1
  assert 'vendor: directory does not exist' in fail.output
  assert '[FAIL] vendor (' in fail.output

  err = runner.invoke(cli, ['c', 'v'], obj=shm_repo)
  assert err.exit_code == 1
  assert 'Error: Failed to run buck2 uquery: boom' in err.output
  assert '[FAIL] vendor (' in err.output
  assert seen == [shm_repo, shm_repo, shm_repo]


def test_check_buck_subcommand_and_alias(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  seen: list[Path] = []
  results: list[list[Diagnostic] | ZeroError] = [
    [],
    [Diagnostic('vendor/BUCK', 'missing vendor/BUCK alias file')],
    ZeroError('Failed to read vendor: denied'),
  ]

  def fake_check_buck(repo: Path) -> list[Diagnostic]:
    seen.append(repo)
    outcome = results.pop(0)
    if isinstance(outcome, ZeroError):
      raise outcome
    return outcome

  monkeypatch.setattr('zero.cli.check_buck', fake_check_buck)
  runner = CliRunner()

  ok = runner.invoke(cli, ['check', 'buck'], obj=shm_repo)
  assert ok.exit_code == 0
  assert '[PASS] buck (' in ok.output

  fail = runner.invoke(cli, ['c', 'b'], obj=shm_repo)
  assert fail.exit_code == 1
  assert 'vendor/BUCK: missing vendor/BUCK alias file' in fail.output
  assert '[FAIL] buck (' in fail.output

  err = runner.invoke(cli, ['c', 'b'], obj=shm_repo)
  assert err.exit_code == 1
  assert 'Error: Failed to read vendor: denied' in err.output
  assert '[FAIL] buck (' in err.output
  assert seen == [shm_repo, shm_repo, shm_repo]
