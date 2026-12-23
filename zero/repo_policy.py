from __future__ import annotations

import os
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from zero.lib import (
  Diagnostic,
  ZeroError,
  git_ls_files,
  is_vendor_snapshot_path,
  parse_non_test_sibling_stem,
  parse_test_companion_stem,
)

BANNED_BASENAMES = frozenset(
  {
    'AGENTS.md',
    'AGENTS.override.md',
    'CLAUDE.md',
    'CLAUDE.local.md',
    'GEMINI.md',
  }
)
BANNED_DIRS = frozenset({'.agents', '.claude', '.codex', '.gemini'})


def check_repo_paths(paths: Sequence[str]) -> list[Diagnostic]:
  dir_stems: dict[tuple[str, ...], set[str]] = defaultdict(set)
  for rel in paths:
    parts = PurePosixPath(rel).parts
    if not parts or is_vendor_snapshot_path(rel):
      continue
    stem = parse_non_test_sibling_stem(parts[-1])
    if stem is not None:
      dir_stems[parts[:-1]].add(stem)

  diags: list[Diagnostic] = []
  for rel in paths:
    parts = PurePosixPath(rel).parts
    if not parts:
      continue
    dirs, name = parts[:-1], parts[-1]
    in_vendor_snapshot = is_vendor_snapshot_path(rel)
    for d in dirs:
      if d in BANNED_DIRS:
        diags.append(Diagnostic(rel, f'prohibited agent directory {d!r}'))
      elif not in_vendor_snapshot and 'test' in d.lower():
        diags.append(
          Diagnostic(
            rel,
            f'prohibited test directory {d!r}; use tst for test subjects',
          )
        )
    if name in BANNED_BASENAMES:
      diags.append(
        Diagnostic(rel, f'prohibited agent instruction file {name!r}')
      )
    if not in_vendor_snapshot and 'test' in name.lower():
      stem = parse_test_companion_stem(name)
      if stem is None:
        diags.append(
          Diagnostic(
            rel,
            f'invalid test filename {name!r}; '
            'expected <stem>_test.<ext> or <stem>.test.<ext>',
          )
        )
      elif stem not in dir_stems.get(dirs, set()):
        diags.append(
          Diagnostic(
            rel,
            f'test companion {name!r} lacks non-test sibling {stem}.<ext>',
          )
        )
  return diags


def _entry_lexists(repo: Path, rel: str) -> bool:
  try:
    os.lstat(repo / rel)
  except (FileNotFoundError, NotADirectoryError):
    return False
  except OSError as err:
    raise ZeroError(f'Failed to stat {rel}: {err}') from err
  return True


def check_repo_policy(
  repo: Path, inventory: Sequence[str] | None = None
) -> list[Diagnostic]:
  entries = git_ls_files(repo) if inventory is None else inventory
  paths = [rel for rel in entries if _entry_lexists(repo, rel)]
  return check_repo_paths(paths)
