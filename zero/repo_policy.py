from __future__ import annotations

import ast
import json
import os
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import cast

from zero.lib import (
  Diagnostic,
  ZeroError,
  is_vendor_snapshot_path,
  parse_non_test_sibling_stem,
  parse_test_companion_stem,
  repo_files,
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
_GLOB_CHARS = frozenset({'*', '?', '['})
_REQUIRED_IGNORES = frozenset({'.git', '.jj'})
_BUCK_UNIGNORED_CONFIGS = frozenset({'.buckconfig.local'})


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


def _parse_gitignore(
  repo: Path, diags: list[Diagnostic]
) -> list[str] | None:
  path = repo / '.gitignore'
  if not path.is_file():
    diags.append(Diagnostic('.gitignore', 'missing .gitignore'))
    return None
  try:
    text = path.read_text(encoding='utf-8')
  except (OSError, UnicodeDecodeError) as err:
    diags.append(Diagnostic('.gitignore', f'failed to read file: {err}'))
    return None
  entries: list[str] = []
  for line in text.splitlines():
    stripped = line.strip()
    if stripped and not stripped.startswith('#'):
      entries.append(stripped)
  return entries


def _parse_buckconfig_ignore(
  repo: Path, diags: list[Diagnostic]
) -> list[str] | None:
  path = repo / '.buckconfig'
  if not path.is_file():
    diags.append(Diagnostic('.buckconfig', 'missing .buckconfig'))
    return None
  try:
    raw_lines = path.read_text(encoding='utf-8').splitlines()
  except (OSError, UnicodeDecodeError) as err:
    diags.append(Diagnostic('.buckconfig', f'failed to read file: {err}'))
    return None

  logical_lines: list[str] = []
  buf = ''
  for line in raw_lines:
    if line.endswith('\\'):
      buf += line[:-1]
    else:
      buf += line
      logical_lines.append(buf)
      buf = ''
  if buf:
    logical_lines.append(buf)

  section = ''
  for line in logical_lines:
    stripped = line.strip()
    if not stripped or stripped.startswith(('#', ';')):
      continue
    if stripped.startswith('[') and stripped.endswith(']'):
      section = stripped[1:-1].strip()
      continue
    if section == 'project' and '=' in stripped:
      key, _, value = stripped.partition('=')
      if key.strip() == 'ignore':
        return [item.strip() for item in value.split(',') if item.strip()]
  diags.append(
    Diagnostic('.buckconfig', 'missing [project] ignore setting')
  )
  return None


def _parse_watchman_ignore(
  repo: Path, diags: list[Diagnostic]
) -> list[str] | None:
  path = repo / '.watchmanconfig'
  if not path.is_file():
    diags.append(Diagnostic('.watchmanconfig', 'missing .watchmanconfig'))
    return None
  try:
    data = json.loads(path.read_text(encoding='utf-8'))
  except (OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
    diags.append(
      Diagnostic('.watchmanconfig', f'failed to read JSON: {err}')
    )
    return None
  if not isinstance(data, dict):
    diags.append(
      Diagnostic('.watchmanconfig', 'root must be a JSON object')
    )
    return None
  raw = data.get('ignore_dirs')
  if not isinstance(raw, list) or not all(
    isinstance(item, str) for item in raw
  ):
    diags.append(
      Diagnostic(
        '.watchmanconfig', 'ignore_dirs must be a list of strings'
      )
    )
    return None
  return cast(list[str], raw)


def _parse_watch_ignored_dirs(
  repo: Path, diags: list[Diagnostic]
) -> list[str] | None:
  rel = 'zero/watch.py'
  path = repo / 'zero' / 'watch.py'
  if not path.is_file():
    diags.append(Diagnostic(rel, 'missing zero/watch.py'))
    return None
  try:
    text = path.read_text(encoding='utf-8')
  except (OSError, UnicodeDecodeError) as err:
    diags.append(Diagnostic(rel, f'failed to read file: {err}'))
    return None
  try:
    tree = ast.parse(text, filename=rel)
  except SyntaxError as err:
    diags.append(
      Diagnostic(rel, f'invalid Python syntax: {err.msg}', err.lineno)
    )
    return None

  values: list[ast.expr] = []
  for stmt in tree.body:
    if isinstance(stmt, ast.Assign):
      for target in stmt.targets:
        if isinstance(target, ast.Name) and target.id == 'IGNORED_DIRS':
          values.append(stmt.value)
    elif (
      isinstance(stmt, ast.AnnAssign)
      and isinstance(stmt.target, ast.Name)
      and stmt.target.id == 'IGNORED_DIRS'
      and stmt.value is not None
    ):
      values.append(stmt.value)

  if not values:
    diags.append(Diagnostic(rel, 'missing IGNORED_DIRS definition'))
    return None
  if len(values) > 1:
    diags.append(Diagnostic(rel, 'duplicate IGNORED_DIRS definition'))
    return None

  val = values[0]
  if (
    not isinstance(val, ast.Call)
    or not isinstance(val.func, ast.Name)
    or val.func.id != 'frozenset'
    or len(val.args) != 1
    or val.keywords
    or not isinstance(val.args[0], ast.Set)
  ):
    diags.append(
      Diagnostic(
        rel,
        'IGNORED_DIRS must be a frozenset({...}) literal of strings',
        val.lineno,
      )
    )
    return None

  items: list[str] = []
  for elt in val.args[0].elts:
    if not isinstance(elt, ast.Constant) or not isinstance(elt.value, str):
      diags.append(
        Diagnostic(
          rel,
          'IGNORED_DIRS must contain only string literals',
          elt.lineno,
        )
      )
      return None
    items.append(elt.value)
  return items


def check_ignore_alignment(repo: Path) -> list[Diagnostic]:
  diags: list[Diagnostic] = []
  gitignore = _parse_gitignore(repo, diags)
  buck_ignore = _parse_buckconfig_ignore(repo, diags)
  watchman_ignore = _parse_watchman_ignore(repo, diags)
  watch_ignored = _parse_watch_ignored_dirs(repo, diags)
  if gitignore is None:
    return diags

  expected_buck = (
    {e.strip('/') for e in gitignore} - _BUCK_UNIGNORED_CONFIGS
  ) | _REQUIRED_IGNORES
  if buck_ignore is not None:
    actual_buck = {e.strip('/') for e in buck_ignore}
    if len(actual_buck) != len(buck_ignore):
      diags.append(
        Diagnostic('.buckconfig', '[project] ignore contains duplicates')
      )
    for missing in sorted(expected_buck - actual_buck):
      diags.append(
        Diagnostic(
          '.buckconfig',
          f'[project] ignore missing entry {missing!r} from .gitignore',
        )
      )
    for extra in sorted(actual_buck - expected_buck):
      msg = (
        f'[project] ignore must not exclude {extra!r}'
        if extra in _BUCK_UNIGNORED_CONFIGS
        else (
          f'[project] ignore has extra entry {extra!r} not in .gitignore'
        )
      )
      diags.append(Diagnostic('.buckconfig', msg))

  non_glob_gitignore = {
    e.strip('/') for e in gitignore if not any(c in e for c in _GLOB_CHARS)
  }
  expected_watchman = (
    non_glob_gitignore - _BUCK_UNIGNORED_CONFIGS
  ) | _REQUIRED_IGNORES
  if watchman_ignore is not None:
    actual_watchman = {e.strip('/') for e in watchman_ignore}
    if len(actual_watchman) != len(watchman_ignore):
      diags.append(
        Diagnostic('.watchmanconfig', 'ignore_dirs contains duplicates')
      )
    for missing in sorted(expected_watchman - actual_watchman):
      diags.append(
        Diagnostic(
          '.watchmanconfig',
          f'ignore_dirs missing entry {missing!r} from .gitignore',
        )
      )
    for extra in sorted(actual_watchman - expected_watchman):
      msg = (
        f'ignore_dirs must not exclude {extra!r}'
        if extra in _BUCK_UNIGNORED_CONFIGS
        else f'ignore_dirs has extra entry {extra!r} not in .gitignore'
      )
      diags.append(Diagnostic('.watchmanconfig', msg))

  expected_watch = non_glob_gitignore | _REQUIRED_IGNORES
  if watch_ignored is not None:
    for item in watch_ignored:
      if '/' in item:
        diags.append(
          Diagnostic(
            'zero/watch.py',
            f"IGNORED_DIRS entry {item!r} must not contain '/'",
          )
        )
    actual_watch = set(watch_ignored)
    if len(actual_watch) != len(watch_ignored):
      diags.append(
        Diagnostic('zero/watch.py', 'IGNORED_DIRS contains duplicates')
      )
    for missing in sorted(expected_watch - actual_watch):
      diags.append(
        Diagnostic(
          'zero/watch.py',
          f'IGNORED_DIRS missing entry {missing!r} from .gitignore',
        )
      )
    for extra in sorted(actual_watch - expected_watch):
      diags.append(
        Diagnostic(
          'zero/watch.py',
          f'IGNORED_DIRS has extra entry {extra!r} not in .gitignore',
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
  entries = repo_files(repo) if inventory is None else inventory
  paths = [rel for rel in entries if _entry_lexists(repo, rel)]
  return check_repo_paths(paths) + check_ignore_alignment(repo)
