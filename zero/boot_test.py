from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Never

import pytest

from zero.boot import run_boot
from zero.lib import ZeroError
from zero.tst import ram_tempdir


class _ExecCalled(BaseException):
  def __init__(self, file: str, argv: list[str], cwd: Path) -> None:
    self.file = file
    self.argv = argv
    self.cwd = cwd


def _fake_execvp(file: str, argv: Sequence[str]) -> Never:
  raise _ExecCalled(file, list(argv), Path.cwd())


def test_run_boot_forwards_args() -> None:
  with pytest.raises(_ExecCalled) as exc_info:
    run_boot(['--watch', 'core'], execvp=_fake_execvp)
  assert (exc_info.value.file, exc_info.value.argv) == (
    'cargo',
    [
      'cargo',
      'run',
      '--offline',
      '--locked',
      '-p',
      'boot_shell',
      '--',
      '--watch',
      'core',
    ],
  )

  with pytest.raises(_ExecCalled) as empty_exc:
    run_boot([], execvp=_fake_execvp)
  assert (empty_exc.value.file, empty_exc.value.argv) == (
    'cargo',
    ['cargo', 'run', '--offline', '--locked', '-p', 'boot_shell', '--'],
  )


def test_run_boot_chdirs_to_repo_and_wraps_os_error(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='zero-boot-test-') as root:
    repo = root / 'repo'
    repo.mkdir()
    prev = Path.cwd()
    try:
      with pytest.raises(_ExecCalled) as exc_info:
        run_boot(['--help'], repo=repo, execvp=_fake_execvp)
      assert exc_info.value.cwd == repo.resolve()
      assert (exc_info.value.file, exc_info.value.argv) == (
        'cargo',
        [
          'cargo',
          'run',
          '--offline',
          '--locked',
          '-p',
          'boot_shell',
          '--',
          '--help',
        ],
      )
    finally:
      os.chdir(prev)

  def fail_execvp(_file: str, _argv: Sequence[str]) -> Never:
    raise FileNotFoundError('cargo not found')

  with pytest.raises(
    ZeroError,
    match=r'^Failed to launch boot_shell: cargo not found$',
  ):
    run_boot([], execvp=fail_execvp)

  def fail_chdir(_path: object) -> None:
    raise PermissionError('denied')

  monkeypatch.setattr('zero.boot.os.chdir', fail_chdir)
  with pytest.raises(
    ZeroError,
    match=r'^Failed to launch boot_shell: denied$',
  ):
    run_boot([], repo=Path('/nonexistent'), execvp=_fake_execvp)
