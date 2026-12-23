from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from zero.lib import (
  PYTEST_PARALLEL_THRESHOLD,
  Diagnostic,
  ZeroError,
  btest_cmd,
  cargo_package_args,
  clippy_cmd,
  core_test_cmd,
  count_pytest_tests,
  dprint_cmd,
  find_repo_root,
  git_ls_untracked,
  is_vendor_snapshot_path,
  nix_files,
  nix_fmt_cmd,
  parse_dot_test_companion_stem,
  parse_non_test_sibling_stem,
  parse_test_companion_stem,
  py_fmt_cmd,
  py_lint_cmd,
  pytest_cmd,
  repo_files,
  run_cmd,
  run_timed_cmd,
  rust_fmt_cmd,
  timed_step,
  ty_check_cmd,
)
from zero.tst import (
  init_git_repo,
  ram_tempdir,
  run_git,
  scrub_git_environ,
)


@pytest.fixture
def shm_dir() -> Iterator[Path]:
  with ram_tempdir(prefix='zero-lib-test-') as root:
    yield root


def test_diagnostic_format() -> None:
  assert Diagnostic('a.py', 'bad').format() == 'a.py: bad'
  assert Diagnostic('a.py', 'bad', 12).format() == 'a.py:12: bad'


def test_find_repo_root(shm_dir: Path) -> None:
  repo = shm_dir / 'repo'
  nested = repo / 'a' / 'b'
  nested.mkdir(parents=True)
  (repo / 'zero').mkdir()

  with pytest.raises(
    ZeroError,
    match=r'zero/__main__\.py not found in parent directories\.',
  ):
    find_repo_root(nested)

  (repo / 'zero' / '__main__.py').mkdir()
  with pytest.raises(ZeroError):
    find_repo_root(nested)

  (repo / 'zero' / '__main__.py').rmdir()
  (repo / 'zero' / '__main__.py').write_text('', encoding='utf-8')
  assert find_repo_root(nested) == repo.resolve()


def test_timed_step_and_runners(
  capsys: pytest.CaptureFixture[str], shm_dir: Path
) -> None:
  assert timed_step('ok', lambda: True) is True
  assert timed_step('bad', lambda: False) is False

  seen: list[tuple[tuple[str, ...], Path | None]] = []

  def fake_runner(cmd: Sequence[str], cwd: Path | None) -> int:
    seen.append((tuple(cmd), cwd))
    return 0 if list(cmd) == ['echo', 'hi'] else 2

  assert run_timed_cmd(
    'echo', ['echo', 'hi'], cwd=shm_dir, runner=fake_runner
  )
  assert (
    run_timed_cmd('fail', ['false'], cwd=None, runner=fake_runner) is False
  )
  assert seen == [(('echo', 'hi'), shm_dir), (('false',), None)]

  rc = run_cmd([sys.executable, '-c', 'raise SystemExit(3)'], cwd=shm_dir)
  assert rc == 3

  out_lines = capsys.readouterr().out.splitlines()
  assert len(out_lines) == 5
  assert out_lines[0].startswith('[PASS] ok (')
  assert out_lines[1].startswith('[FAIL] bad (')
  assert out_lines[2].startswith('[PASS] echo (')
  assert out_lines[3].startswith('[FAIL] fail (')
  assert out_lines[4].startswith('Running: ')


def test_repo_files_git_ls_untracked_and_nix_files(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  home = shm_dir / 'home'
  home.mkdir()
  repo = shm_dir / 'repo'
  env = scrub_git_environ(monkeypatch, home)
  init_git_repo(repo, env=env)
  (repo / '.gitignore').write_text(
    'ignored.nix\nvendor/ignored.o\n', encoding='utf-8'
  )
  (repo / 'a.nix').write_text('{}\n', encoding='utf-8')
  (repo / 'deleted.nix').write_text('{}\n', encoding='utf-8')
  (repo / 'ignored.nix').write_text('{}\n', encoding='utf-8')
  (repo / 'sub').mkdir()
  (repo / 'sub' / 'b.nix').write_text('{}\n', encoding='utf-8')
  (repo / 'vendor').mkdir()
  (repo / 'vendor' / 'top.nix').write_text('{}\n', encoding='utf-8')
  (repo / 'vendor' / 'ignored.o').write_text('bin\n', encoding='utf-8')
  (repo / 'vendor' / 'foo-1.0.0').mkdir()
  (repo / 'vendor' / 'foo-1.0.0' / 'flake.nix').write_text(
    '{}\n', encoding='utf-8'
  )
  (repo / 'link.nix').symlink_to('a.nix')
  (repo / 'readme.md').write_text('# Hi\n', encoding='utf-8')

  run_git(['add', 'a.nix', 'deleted.nix'], repo=repo, env=env)
  (repo / 'deleted.nix').unlink()

  inv = repo_files(repo)
  assert inv == [
    '.gitignore',
    'a.nix',
    'link.nix',
    'readme.md',
    'sub/b.nix',
    'vendor/foo-1.0.0/flake.nix',
    'vendor/top.nix',
  ]
  assert git_ls_untracked(repo, 'vendor') == [
    'vendor/foo-1.0.0/flake.nix',
    'vendor/ignored.o',
    'vendor/top.nix',
  ]
  assert nix_files(repo, [*inv, 'deleted.nix']) == [
    'a.nix',
    'sub/b.nix',
    'vendor/top.nix',
  ]
  assert nix_files(repo) == ['a.nix', 'sub/b.nix', 'vendor/top.nix']

  (repo / 'plain.txt').write_text('file', encoding='utf-8')
  assert nix_files(repo, ['plain.txt/missing.nix']) == []

  locked = repo / 'a.nix'
  real_lstat = Path.lstat

  def deny_lstat(self: Path) -> os.stat_result:
    if self == locked:
      raise PermissionError(13, 'denied')
    return real_lstat(self)

  monkeypatch.setattr(Path, 'lstat', deny_lstat)
  with pytest.raises(ZeroError, match=r'Failed to stat a\.nix: .*denied'):
    nix_files(repo, ['a.nix'])


def test_repo_files_filtering_and_vendor_scope(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  home = shm_dir / 'home'
  home.mkdir()
  scrub_git_environ(monkeypatch, home)
  xdg = shm_dir / 'xdg'
  monkeypatch.setenv('XDG_CONFIG_HOME', str(xdg))
  for ignore_path, pattern in (
    (home / '.config' / 'git' / 'ignore', 'home_git.txt\n'),
    (home / '.config' / 'fd' / 'ignore', 'home_fd.txt\n'),
    (xdg / 'git' / 'ignore', 'xdg_git.txt\n'),
    (xdg / 'fd' / 'ignore', 'xdg_fd.txt\n'),
    (shm_dir / '.gitignore', 'parent_ignored.txt\n'),
  ):
    ignore_path.parent.mkdir(parents=True, exist_ok=True)
    ignore_path.write_text(pattern, encoding='utf-8')

  plain = shm_dir / 'no-gitignore'
  plain.mkdir()
  (plain / 'keep.txt').write_text('ok', encoding='utf-8')
  assert repo_files(plain) == ['keep.txt']

  repo = shm_dir / 'repo'
  (repo / '.git' / 'info').mkdir(parents=True)
  (repo / '.git' / 'HEAD').write_text('ref: refs/heads/main\n', 'utf-8')
  (repo / '.git' / 'info' / 'exclude').write_text(
    'local_exclude.txt\n', encoding='utf-8'
  )
  (repo / '.jj').mkdir()
  (repo / '.jj' / 'repo').write_text('state', encoding='utf-8')
  (repo / '.hidden' / 'nested').mkdir(parents=True)
  (repo / '.hidden' / 'nested' / 'secret.md').write_text('# S\n', 'utf-8')
  (repo / '.ignore').write_text('AGENTS.md\n', encoding='utf-8')
  (repo / '.fdignore').write_text('CLAUDE.md\n', encoding='utf-8')
  (repo / '.rgignore').write_text('GEMINI.md\n', encoding='utf-8')
  for name in (
    '-a.nix',
    '-dash.md',
    'AGENTS.md',
    'CLAUDE.md',
    'GEMINI.md',
    'home_fd.txt',
    'home_git.txt',
    'local_exclude.txt',
    'parent_ignored.txt',
    'real.txt',
    'xdg_fd.txt',
    'xdg_git.txt',
  ):
    (repo / name).write_text('data', encoding='utf-8')
  (repo / '-sub').mkdir()
  (repo / '-sub' / 'a.md').write_text('# Dash\n', encoding='utf-8')
  (repo / 'target_dir').mkdir()
  (repo / 'target_dir' / 'inside.txt').write_text('in', encoding='utf-8')
  (repo / 'file_link').symlink_to('real.txt')
  (repo / 'dir_link').symlink_to('target_dir')
  (repo / 'broken_link').symlink_to('does-not-exist')

  snap = repo / 'vendor' / 'foo-1.0.0'
  (snap / '.git').mkdir(parents=True)
  (snap / '.git' / 'config').write_text('[core]\n', encoding='utf-8')
  (snap / '.gitignore').write_text('ignored_by_vendor.rs\n', 'utf-8')
  (snap / 'ignored_by_vendor.rs').write_text('fn f() {}\n', 'utf-8')
  (repo / 'vendor' / 'README.md').write_text('# Vendor\n', 'utf-8')
  (repo / 'vendor' / 'dup.toml').write_text('version = 1\n', 'utf-8')

  base_expected = [
    '-a.nix',
    '-dash.md',
    '-sub/a.md',
    '.fdignore',
    '.hidden/nested/secret.md',
    '.ignore',
    '.rgignore',
    'AGENTS.md',
    'CLAUDE.md',
    'GEMINI.md',
    'broken_link',
    'dir_link',
    'file_link',
    'home_fd.txt',
    'home_git.txt',
    'local_exclude.txt',
    'parent_ignored.txt',
    'real.txt',
    'target_dir/inside.txt',
    'vendor/README.md',
    'vendor/dup.toml',
    'xdg_fd.txt',
    'xdg_git.txt',
  ]
  vendor_expected = [
    'vendor/foo-1.0.0/.git/config',
    'vendor/foo-1.0.0/.gitignore',
    'vendor/foo-1.0.0/ignored_by_vendor.rs',
  ]
  assert repo_files(repo) == sorted([*base_expected, *vendor_expected])
  assert repo_files(repo, exclude_vendor_snapshots=True) == base_expected

  (repo / '.gitignore').write_text('ignored_root.txt\n', encoding='utf-8')
  (repo / 'ignored_root.txt').write_text('skip', encoding='utf-8')
  assert repo_files(repo) == sorted(
    ['.gitignore', *base_expected, *vendor_expected]
  )

  rel_repo = shm_dir / 'rel-repo'
  (rel_repo / '-sub').mkdir(parents=True)
  (rel_repo / '.gitignore').write_text('skip.txt\n', encoding='utf-8')
  (rel_repo / 'keep.txt').write_text('ok', encoding='utf-8')
  (rel_repo / 'skip.txt').write_text('skip', encoding='utf-8')
  (rel_repo / '-dash.md').write_text('# Dash\n', encoding='utf-8')
  (rel_repo / '-sub' / 'a.md').write_text('# Sub\n', encoding='utf-8')
  monkeypatch.chdir(shm_dir)
  assert repo_files(Path('rel-repo')) == [
    '-dash.md',
    '-sub/a.md',
    '.gitignore',
    'keep.txt',
  ]


def test_is_vendor_snapshot_path() -> None:
  assert is_vendor_snapshot_path('vendor/foo-1.0.0/Cargo.toml') is True
  assert is_vendor_snapshot_path('vendor/foo-1.0.0/src/lib.rs') is True
  assert is_vendor_snapshot_path('./vendor/foo-1.0.0/a.md') is True
  assert is_vendor_snapshot_path('vendor/.claude/foo') is True
  assert is_vendor_snapshot_path('vendor/foo-1.0.0/./a.rs') is True
  assert is_vendor_snapshot_path('vendor/foo-1.0.0/sub/../lib.rs') is True

  assert is_vendor_snapshot_path('vendor/README.md') is False
  assert is_vendor_snapshot_path('vendor/dup.toml') is False
  assert is_vendor_snapshot_path('vendor/foo-1.0.0') is False
  assert is_vendor_snapshot_path('vendor') is False
  assert is_vendor_snapshot_path('vendor/') is False
  assert is_vendor_snapshot_path('vendor/a/../README.md') is False
  assert is_vendor_snapshot_path('vendor/../foo/bar.md') is False
  assert is_vendor_snapshot_path('vendor/foo-1.0.0/..') is False
  assert is_vendor_snapshot_path('sub/vendor/foo-1.0.0/a.md') is False
  assert is_vendor_snapshot_path('/vendor/foo-1.0.0/a.md') is False
  assert is_vendor_snapshot_path('') is False


def test_run_cmd_oserror_and_repo_files_error(
  capsys: pytest.CaptureFixture[str],
  shm_dir: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  rc = run_cmd(['nonexistent-zero-binary-xyz'], cwd=shm_dir)
  assert rc == 127
  captured = capsys.readouterr()
  assert captured.err.startswith('Error: ')

  home = shm_dir / 'home'
  home.mkdir()
  scrub_git_environ(monkeypatch, home)
  non_git = shm_dir / 'non-git'
  non_git.mkdir()
  with pytest.raises(
    ZeroError, match=r'Failed to run git ls-files: .*not a git repository'
  ):
    git_ls_untracked(non_git, 'vendor')

  missing = shm_dir / 'missing'
  with pytest.raises(ZeroError, match='Failed to run fd:'):
    repo_files(missing)

  broken_gi = shm_dir / 'broken-gi'
  broken_gi.mkdir()
  (broken_gi / '.gitignore').symlink_to('missing-ignore')
  with pytest.raises(
    ZeroError, match=r'Failed to read \.gitignore: broken symbolic link\.'
  ):
    repo_files(broken_gi)

  loop_gi = shm_dir / 'loop-gi'
  loop_gi.mkdir()
  (loop_gi / '.gitignore').symlink_to('.gitignore')
  with pytest.raises(ZeroError, match=r'Failed to stat \.gitignore:'):
    repo_files(loop_gi)

  dir_gi = shm_dir / 'dir-gi'
  (dir_gi / '.gitignore').mkdir(parents=True)
  with pytest.raises(
    ZeroError,
    match=r'Failed to read \.gitignore: expected a regular file\.',
  ):
    repo_files(dir_gi)

  def nonzero_run(
    cmd: Sequence[str], *, cwd: Path, capture_output: bool, check: bool
  ) -> subprocess.CompletedProcess[bytes]:
    del cwd, capture_output, check
    return subprocess.CompletedProcess(
      args=list(cmd), returncode=2, stdout=b'', stderr=b''
    )

  monkeypatch.setattr('zero.lib.subprocess.run', nonzero_run)
  with pytest.raises(ZeroError, match='Failed to run fd: exit code 2'):
    repo_files(shm_dir)

  def stderr_on_zero_run(
    cmd: Sequence[str], *, cwd: Path, capture_output: bool, check: bool
  ) -> subprocess.CompletedProcess[bytes]:
    del cwd, capture_output, check
    assert '--show-errors' in cmd
    return subprocess.CompletedProcess(
      args=list(cmd),
      returncode=0,
      stdout=b'a.txt\x00',
      stderr=b'[fd error]: permission denied\n',
    )

  monkeypatch.setattr('zero.lib.subprocess.run', stderr_on_zero_run)
  with pytest.raises(
    ZeroError, match=r'Failed to run fd: \[fd error\]: permission denied'
  ):
    repo_files(shm_dir)

  def whitespace_stderr_on_zero_run(
    cmd: Sequence[str], *, cwd: Path, capture_output: bool, check: bool
  ) -> subprocess.CompletedProcess[bytes]:
    del cwd, capture_output, check
    return subprocess.CompletedProcess(
      args=list(cmd),
      returncode=0,
      stdout=b'./-dash.md\x00a.txt\x00',
      stderr=b'  \n\t',
    )

  monkeypatch.setattr(
    'zero.lib.subprocess.run', whitespace_stderr_on_zero_run
  )
  assert repo_files(shm_dir) == ['-dash.md', 'a.txt']

  def bad_utf8_run(
    cmd: Sequence[str], *, cwd: Path, capture_output: bool, check: bool
  ) -> subprocess.CompletedProcess[bytes]:
    del cwd, capture_output, check
    return subprocess.CompletedProcess(
      args=list(cmd), returncode=0, stdout=b'\xff\xfe\x00', stderr=b''
    )

  monkeypatch.setattr('zero.lib.subprocess.run', bad_utf8_run)
  with pytest.raises(ZeroError, match='Failed to run fd:'):
    repo_files(shm_dir)


def test_filename_grammar_and_command_builders() -> None:
  assert parse_non_test_sibling_stem('cli.py') == 'cli'
  assert parse_non_test_sibling_stem('cli_test.py') is None
  assert parse_non_test_sibling_stem('a.b.py') is None
  assert parse_non_test_sibling_stem('.hidden') is None
  assert parse_non_test_sibling_stem('foo.test') is None

  assert (
    parse_dot_test_companion_stem('guide.test.md', ext='md') == 'guide'
  )
  assert (
    parse_dot_test_companion_stem('guide.test.penta', ext='md') is None
  )
  assert parse_dot_test_companion_stem('guide.test.penta') == 'guide'
  assert parse_dot_test_companion_stem('a.b.test.md', ext='md') is None
  assert parse_dot_test_companion_stem('test.test.md', ext='md') is None

  assert parse_test_companion_stem('cli_test.py') == 'cli'
  assert parse_test_companion_stem('math.test.penta') == 'math'
  assert parse_test_companion_stem('test_test.py') is None
  assert parse_test_companion_stem('foo_test.test') is None
  assert parse_test_companion_stem('foo.Test.md') is None

  assert cargo_package_args(None) == []
  assert cargo_package_args('') == []
  assert cargo_package_args('boot_shell') == ['-p', 'boot_shell']
  assert rust_fmt_cmd(check=False) == ('cargo', 'fmt')
  assert rust_fmt_cmd(check=True) == ('cargo', 'fmt', '--', '--check')
  assert py_fmt_cmd(check=False) == ('ruff', 'format')
  assert py_fmt_cmd(check=True) == ('ruff', 'format', '--check')
  assert dprint_cmd(check=False) == ('dprint', 'fmt')
  assert dprint_cmd(check=True) == ('dprint', 'check')
  assert nix_fmt_cmd(['a.nix'], check=False) == ('nixfmt', '--', 'a.nix')
  assert nix_fmt_cmd(['a.nix'], check=True) == (
    'nixfmt',
    '--check',
    '--',
    'a.nix',
  )
  assert py_lint_cmd() == ('ruff', 'check')
  assert py_lint_cmd(fix=True) == ('ruff', 'check', '--fix')
  assert clippy_cmd('boot_shell') == (
    'cargo',
    'clippy',
    '--offline',
    '--locked',
    '-p',
    'boot_shell',
    '--all-targets',
    '--all-features',
    '--',
    '-D',
    'warnings',
  )
  assert ty_check_cmd('/py') == (
    'ty',
    'check',
    '--python',
    '/py',
    '--error-on-warning',
  )
  assert pytest_cmd('ztest') == ('pytest', '-n', 'auto', 'zero')
  assert pytest_cmd('ztest', test_count=PYTEST_PARALLEL_THRESHOLD - 1) == (
    'pytest',
    'zero',
  )
  assert pytest_cmd('ztest', test_count=PYTEST_PARALLEL_THRESHOLD) == (
    'pytest',
    '-n',
    'auto',
    'zero',
  )
  assert pytest_cmd('ztest', test_count=1, parallel=True) == (
    'pytest',
    '-n',
    'auto',
    'zero',
  )
  assert pytest_cmd(
    'ztest', test_count=PYTEST_PARALLEL_THRESHOLD, parallel=False
  ) == ('pytest', 'zero')
  assert pytest_cmd(
    'ptest',
    keyword='db',
    marker='fast',
    test_count=PYTEST_PARALLEL_THRESHOLD,
  ) == (
    'pytest',
    '-k',
    'db',
    '-m',
    'fast',
    'proj',
  )
  assert btest_cmd() == (
    'cargo',
    '--config',
    'build.rustflags=["-D", "warnings"]',
    'test',
    '--offline',
    '--locked',
    '--',
    '-Z',
    'unstable-options',
    '--report-time',
  )
  assert btest_cmd('boot_shell', 't', nocapture=True, exact=True) == (
    'cargo',
    '--config',
    'build.rustflags=["-D", "warnings"]',
    'test',
    '--offline',
    '--locked',
    '-p',
    'boot_shell',
    't',
    '--',
    '-Z',
    'unstable-options',
    '--report-time',
    '--nocapture',
    '--exact',
  )
  assert core_test_cmd() == (
    'cargo',
    'run',
    '--offline',
    '--locked',
    '-p',
    'boot_shell',
    '--',
    'test',
    'core',
  )
  assert core_test_cmd('core/math.test.penta') == (
    'cargo',
    'run',
    '--offline',
    '--locked',
    '-p',
    'boot_shell',
    '--',
    'test',
    'core/math.test.penta',
  )
  err = ZeroError('boom', exit_code=2)
  assert str(err) == 'boom'
  assert err.exit_code == 2


def test_count_pytest_tests(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  assert count_pytest_tests(shm_dir, 'missing') == 0

  suite = shm_dir / 'zero'
  nested = suite / 'agent'
  nested.mkdir(parents=True)
  (suite / 'helper.py').write_text(
    'def test_ignored_non_test_file() -> None:\n  pass\n',
    encoding='utf-8',
  )
  (suite / 'a_test.py').write_text(
    'def helper() -> None:\n'
    '  def test_nested_not_top_level() -> None:\n'
    '    pass\n'
    'def test_one() -> None:\n'
    '  pass\n'
    'def test_two() -> None:\n'
    '  pass\n',
    encoding='utf-8',
  )
  (nested / 'b_test.py').write_text(
    'def test_three() -> None:\n  pass\n',
    encoding='utf-8',
  )
  assert count_pytest_tests(shm_dir, 'zero') == 3

  bad_file = nested / 'bad_test.py'
  bad_file.write_bytes(b'\xff\xfe')
  with pytest.raises(
    ZeroError, match=r'Failed to read zero/agent/bad_test\.py:'
  ):
    count_pytest_tests(shm_dir, 'zero')

  bad_file.unlink()
  target = suite / 'a_test.py'
  real_read_text = Path.read_text

  def deny_read(
    self: Path,
    encoding: str | None = None,
    errors: str | None = None,
    newline: str | None = None,
  ) -> str:
    if self == target:
      raise PermissionError(13, 'denied')
    return real_read_text(
      self, encoding=encoding, errors=errors, newline=newline
    )

  monkeypatch.setattr(Path, 'read_text', deny_read)
  with pytest.raises(
    ZeroError, match=r'Failed to read zero/a_test\.py: .*denied'
  ):
    count_pytest_tests(shm_dir, 'zero')
