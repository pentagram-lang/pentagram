from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Never

from zero.lib import ZeroError

ExecVp = Callable[[str, Sequence[str]], Never]


def _default_execvp(file: str, args: Sequence[str]) -> Never:
  os.execvp(file, list(args))


def run_boot(
  args: Sequence[str],
  *,
  repo: Path | None = None,
  execvp: ExecVp = _default_execvp,
) -> Never:
  try:
    if repo is not None:
      os.chdir(repo)
    execvp(
      'cargo',
      [
        'cargo',
        'run',
        '--offline',
        '--locked',
        '-p',
        'boot_shell',
        '--',
        *args,
      ],
    )
  except OSError as err:
    raise ZeroError(f'Failed to launch boot_shell: {err}') from err
