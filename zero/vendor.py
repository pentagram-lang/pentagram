from __future__ import annotations

import os
import re
import tomllib
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from zero.buck import extract_vendor_buck_targets
from zero.lib import (
  Diagnostic,
  ZeroError,
  buck_uquery,
  git_ls_untracked,
)

UqueryRunner = Callable[[Path], list[str]]
UntrackedRunner = Callable[[Path], list[str]]

ALLOWED_VENDOR_FILES = frozenset(
  {'README.md', 'dup.toml', 'BUCK', 'rules.bzl'}
)
FORBIDDEN_HYGIENE_NAMES = frozenset(
  {
    '.git',
    '.gitattributes',
    '.gitmodules',
    'AGENTS.md',
    'AGENTS.override.md',
    'CLAUDE.md',
    'CLAUDE.local.md',
    'CODEX.md',
    'GEMINI.md',
    'SKILL.md',
    '.agents',
    '.claude',
    '.codex',
    '.gemini',
  }
)
ALLOWED_LICENSES = frozenset(
  {
    '0BSD',
    'Apache-2.0',
    'BSD-2-Clause',
    'BSD-3-Clause',
    'BSL-1.0',
    'CC0-1.0',
    'ISC',
    'MIT',
    'MIT-0',
    'Unicode-3.0',
    'Unicode-DFS-2016',
    'Unlicense',
    'Zlib',
  }
)
ALLOWED_WITH_EXCEPTIONS = frozenset({('Apache-2.0', 'LLVM-exception')})

_PLACEHOLDER_JUSTIFICATION = 'minor vendored source changes needed'
_DASH_DIGIT_RE = re.compile(r'-[0-9]')
_HEX40_RE = re.compile(r'^[0-9a-f]{40}$')
_SPDX_OPS = frozenset({'AND', 'OR', 'WITH'})
_SNAPSHOT_META_KEYS = frozenset({'url', 'ref'})
_DUP_TOP_KEYS = frozenset({'version', 'duplicate'})
_DUP_ENTRY_KEYS = frozenset(
  {'name', 'snapshots', 'consumers', 'justification'}
)
_UQUERY_EXPR = 'deps(//boot/..., 100, target_deps() + exec_deps())'


@dataclass(frozen=True, slots=True)
class SpdxLicense:
  name: str


@dataclass(frozen=True, slots=True)
class SpdxWith:
  license: str
  exception: str


@dataclass(frozen=True, slots=True)
class SpdxAnd:
  left: SpdxExpr
  right: SpdxExpr


@dataclass(frozen=True, slots=True)
class SpdxOr:
  left: SpdxExpr
  right: SpdxExpr


SpdxExpr = SpdxLicense | SpdxWith | SpdxAnd | SpdxOr


def split_snapshot_name(dir_name: str) -> tuple[str, str] | None:
  if not dir_name or dir_name.startswith('.'):
    return None
  match = _DASH_DIGIT_RE.search(dir_name, 1)
  if match is None:
    return None
  idx = match.start()
  name = dir_name[:idx]
  version = dir_name[idx + 1 :]
  if not name or not version:
    return None
  return (name, version)


def _tokenize_spdx(raw: str) -> list[str]:
  normalized = raw.replace('/', ' OR ')
  tokens: list[str] = []
  i = 0
  n = len(normalized)
  while i < n:
    ch = normalized[i]
    if ch.isspace():
      i += 1
    elif ch in '()':
      tokens.append(ch)
      i += 1
    else:
      start = i
      while (
        i < n and not normalized[i].isspace() and normalized[i] not in '()'
      ):
        i += 1
      tokens.append(normalized[start:i])
  return tokens


class _SpdxParser:
  def __init__(self, tokens: list[str]) -> None:
    self._tokens = tokens
    self._pos = 0

  def _peek(self) -> str | None:
    if self._pos < len(self._tokens):
      return self._tokens[self._pos]
    return None

  def _take(self) -> str:
    tok = self._tokens[self._pos]
    self._pos += 1
    return tok

  def parse(self) -> SpdxExpr | None:
    if not self._tokens:
      return None
    expr = self._parse_or()
    if expr is None or self._pos != len(self._tokens):
      return None
    return expr

  def _parse_or(self) -> SpdxExpr | None:
    left = self._parse_and()
    if left is None:
      return None
    while self._peek() == 'OR':
      self._take()
      right = self._parse_and()
      if right is None:
        return None
      left = SpdxOr(left, right)
    return left

  def _parse_and(self) -> SpdxExpr | None:
    left = self._parse_primary()
    if left is None:
      return None
    while self._peek() == 'AND':
      self._take()
      right = self._parse_primary()
      if right is None:
        return None
      left = SpdxAnd(left, right)
    return left

  def _parse_primary(self) -> SpdxExpr | None:
    tok = self._peek()
    if tok is None:
      return None
    if tok == '(':
      self._take()
      inner = self._parse_or()
      if inner is None or self._peek() != ')':
        return None
      self._take()
      return inner
    if tok == ')' or tok in _SPDX_OPS:
      return None
    lic = self._take()
    if self._peek() == 'WITH':
      self._take()
      exc = self._peek()
      if exc is None or exc in ('(', ')') or exc in _SPDX_OPS:
        return None
      self._take()
      return SpdxWith(lic, exc)
    return SpdxLicense(lic)


def parse_spdx(raw: str) -> SpdxExpr | None:
  return _SpdxParser(_tokenize_spdx(raw)).parse()


def eval_spdx(expr: SpdxExpr) -> bool:
  if isinstance(expr, SpdxLicense):
    return expr.name in ALLOWED_LICENSES
  if isinstance(expr, SpdxWith):
    return (expr.license, expr.exception) in ALLOWED_WITH_EXCEPTIONS
  if isinstance(expr, SpdxAnd):
    return eval_spdx(expr.left) and eval_spdx(expr.right)
  return eval_spdx(expr.left) or eval_spdx(expr.right)


def _read_toml(
  path: Path, rel: str
) -> tuple[dict[str, object] | None, Diagnostic | None]:
  try:
    text = path.read_text(encoding='utf-8')
  except (OSError, UnicodeDecodeError) as err:
    return None, Diagnostic(rel, f'failed to read TOML file: {err}')
  try:
    data = tomllib.loads(text)
  except tomllib.TOMLDecodeError as err:
    return None, Diagnostic(rel, f'failed to parse TOML: {err}')
  return data, None


def _is_non_empty_stripped(value: object) -> bool:
  return isinstance(value, str) and bool(value) and value == value.strip()


def _check_snapshot_metadata(
  snapshot_dir: Path, diags: list[Diagnostic]
) -> None:
  meta_path = snapshot_dir / '.vendor.toml'
  rel = f'vendor/{snapshot_dir.name}/.vendor.toml'
  if not meta_path.is_file() or meta_path.is_symlink():
    diags.append(Diagnostic(rel, 'missing .vendor.toml snapshot metadata'))
    return
  data, err = _read_toml(meta_path, rel)
  if err is not None or data is None:
    if err is not None:
      diags.append(err)
    return
  keys = set(data.keys())
  if keys != _SNAPSHOT_META_KEYS:
    diags.append(
      Diagnostic(
        rel, 'snapshot metadata must contain strictly url and ref'
      )
    )
  if 'url' in data and not _is_non_empty_stripped(data['url']):
    diags.append(
      Diagnostic(rel, 'url must be a non-empty stripped string')
    )
  ref = data.get('ref')
  if 'ref' in data and (
    not isinstance(ref, str) or _HEX40_RE.fullmatch(ref) is None
  ):
    diags.append(
      Diagnostic(
        rel, 'ref must be a 40-character lowercase hex commit SHA'
      )
    )


def _check_layout(
  vendor_dir: Path, diags: list[Diagnostic]
) -> dict[str, list[str]]:
  groups: dict[str, list[str]] = defaultdict(list)
  try:
    entries = sorted(vendor_dir.iterdir(), key=lambda p: p.name)
  except OSError as err:
    raise ZeroError(f'Failed to list vendor/: {err}') from err
  for entry in entries:
    name = entry.name
    rel = f'vendor/{name}'
    if entry.is_symlink():
      diags.append(Diagnostic(rel, 'unexpected symlink in vendor/'))
      continue
    if entry.is_dir():
      if name.startswith('.'):
        if name not in FORBIDDEN_HYGIENE_NAMES:
          diags.append(
            Diagnostic(rel, 'unexpected hidden directory in vendor/')
          )
        continue
      parsed = split_snapshot_name(name)
      if parsed is None:
        diags.append(
          Diagnostic(
            rel, "snapshot directory must match '<name>-<version>'"
          )
        )
        continue
      groups[parsed[0]].append(name)
      _check_snapshot_metadata(entry, diags)
    elif (
      name not in ALLOWED_VENDOR_FILES
      and name not in FORBIDDEN_HYGIENE_NAMES
    ):
      diags.append(
        Diagnostic(rel, 'unexpected top-level entry in vendor/')
      )
  return dict(groups)


def _check_dup_ledger(
  vendor_dir: Path,
  snapshot_groups: dict[str, list[str]],
  diags: list[Diagnostic],
) -> None:
  dup_path = vendor_dir / 'dup.toml'
  rel = 'vendor/dup.toml'
  if not dup_path.is_file() or dup_path.is_symlink():
    diags.append(
      Diagnostic(rel, 'missing duplicate ledger vendor/dup.toml')
    )
    return
  ledger, err = _read_toml(dup_path, rel)
  if err is not None or ledger is None:
    if err is not None:
      diags.append(err)
    return

  extra_top = set(ledger.keys()) - _DUP_TOP_KEYS
  if extra_top:
    joined = ', '.join(sorted(extra_top))
    diags.append(Diagnostic(rel, f'unexpected top-level keys: {joined}'))
  if 'version' not in ledger:
    diags.append(Diagnostic(rel, 'missing required version = 1'))
  else:
    ver = ledger['version']
    if type(ver) is not int or ver != 1:
      diags.append(Diagnostic(rel, 'version must be integer 1'))

  actual_dups = {
    name: sorted(dirs)
    for name, dirs in snapshot_groups.items()
    if len(dirs) > 1
  }
  raw_entries = ledger.get('duplicate', [])
  if not isinstance(raw_entries, list):
    diags.append(Diagnostic(rel, 'duplicate must be a list of tables'))
    raw_entries = []

  seen_names: set[str] = set()
  for idx, entry in enumerate(raw_entries):
    if not isinstance(entry, dict):
      diags.append(
        Diagnostic(rel, f'duplicate[{idx}] entry must be a table')
      )
      continue
    keys = set(entry.keys())
    if keys != _DUP_ENTRY_KEYS:
      missing = sorted(_DUP_ENTRY_KEYS - keys)
      extra = sorted(keys - _DUP_ENTRY_KEYS)
      if missing:
        diags.append(
          Diagnostic(
            rel,
            f'duplicate[{idx}] missing keys: {", ".join(missing)}',
          )
        )
      if extra:
        diags.append(
          Diagnostic(
            rel,
            f'duplicate[{idx}] unexpected keys: {", ".join(extra)}',
          )
        )
    name = entry.get('name')
    if not _is_non_empty_stripped(name):
      diags.append(
        Diagnostic(
          rel, f'duplicate[{idx}] name must be a non-empty stripped string'
        )
      )
      continue
    assert isinstance(name, str)
    if name in seen_names:
      diags.append(Diagnostic(rel, f'duplicate entry {name!r} repeated'))
      continue
    seen_names.add(name)
    if name not in actual_dups:
      diags.append(
        Diagnostic(
          rel,
          f'duplicate entry {name!r} does not match any duplicated '
          'snapshot group',
        )
      )
      continue

    expected_dirs = actual_dups[name]
    snapshots = entry.get('snapshots')
    if (
      not isinstance(snapshots, list)
      or len(snapshots) < 2
      or not all(isinstance(s, str) for s in snapshots)
      or len(set(snapshots)) != len(snapshots)
      or sorted(cast(list[str], snapshots)) != expected_dirs
    ):
      diags.append(
        Diagnostic(
          rel,
          f'duplicate entry {name!r} snapshots must uniquely match '
          f'{expected_dirs!r}',
        )
      )

    consumers = entry.get('consumers')
    if (
      not isinstance(consumers, list)
      or not consumers
      or not all(_is_non_empty_stripped(c) for c in consumers)
    ):
      diags.append(
        Diagnostic(
          rel,
          f'duplicate entry {name!r} consumers must be a non-empty list '
          'of non-empty stripped strings',
        )
      )

    justification = entry.get('justification')
    if (
      not isinstance(justification, str)
      or len(justification.strip()) < 20
      or _PLACEHOLDER_JUSTIFICATION in justification.lower()
    ):
      diags.append(
        Diagnostic(
          rel,
          f'duplicate entry {name!r} justification must be at least '
          '20 characters and not a placeholder',
        )
      )

  for name in sorted(set(actual_dups.keys()) - seen_names):
    diags.append(Diagnostic(rel, f'missing duplicate entry for {name!r}'))


def _default_untracked_runner(repo: Path) -> list[str]:
  return git_ls_untracked(repo, 'vendor')


def _on_walk_error(err: OSError) -> None:
  raise ZeroError(f'Failed to read {err.filename}: {err}') from err


def _check_hygiene(
  repo: Path,
  vendor_dir: Path,
  diags: list[Diagnostic],
  untracked_runner: UntrackedRunner | None,
) -> None:
  for root_str, dirnames, filenames in os.walk(
    vendor_dir, topdown=True, followlinks=False, onerror=_on_walk_error
  ):
    root = Path(root_str)
    dirnames.sort()
    filenames.sort()
    kept_dirs: list[str] = []
    for dirname in dirnames:
      rel = (root / dirname).relative_to(repo).as_posix()
      if dirname in FORBIDDEN_HYGIENE_NAMES:
        diags.append(
          Diagnostic(rel, f'forbidden vendor directory {dirname!r}')
        )
        if dirname == '.git':
          continue
      kept_dirs.append(dirname)
    dirnames[:] = kept_dirs
    for filename in filenames:
      if filename in FORBIDDEN_HYGIENE_NAMES:
        rel = (root / filename).relative_to(repo).as_posix()
        diags.append(
          Diagnostic(rel, f'forbidden vendor file {filename!r}')
        )

  if untracked_runner is not None:
    untracked = untracked_runner(repo)
  elif (repo / '.git').exists():
    untracked = _default_untracked_runner(repo)
  else:
    untracked = []

  for rel in sorted(set(untracked)):
    diags.append(Diagnostic(rel, 'ignored or untracked file in vendor/'))


def _default_uquery_runner(repo: Path) -> list[str]:
  return buck_uquery(repo, _UQUERY_EXPR)


def _check_uquery_reachability(
  repo: Path,
  snapshot_dirs: set[str],
  diags: list[Diagnostic],
  uquery_runner: UqueryRunner | None,
) -> None:
  runner = (
    _default_uquery_runner if uquery_runner is None else uquery_runner
  )
  labels = runner(repo)
  reachable: set[str] = set()
  for label in labels:
    if label.startswith('vendor//') and not label.startswith('vendor//:'):
      rest = label.removeprefix('vendor//')
      snap = rest.split('/', 1)[0].split(':', 1)[0]
      if snap:
        reachable.add(snap)
  for snap in sorted(snapshot_dirs - reachable):
    diags.append(
      Diagnostic(f'vendor/{snap}', 'unused vendor snapshot directory')
    )


def _check_cargo_license(
  rel: str,
  name: str,
  version: str,
  raw_license: object,
  diags: list[Diagnostic],
) -> None:
  if not isinstance(raw_license, str) or not raw_license.strip():
    diags.append(
      Diagnostic(
        rel, f'vendored crate {name} {version} lacks SPDX licence'
      )
    )
    return
  expr = parse_spdx(raw_license)
  if expr is None:
    diags.append(
      Diagnostic(
        rel,
        f'vendored crate {name} {version} has invalid SPDX expression '
        f'{raw_license!r}',
      )
    )
    return
  if not eval_spdx(expr):
    diags.append(
      Diagnostic(
        rel,
        f'vendored crate {name} {version} licence {raw_license!r} is not '
        'in approved allowlist',
      )
    )


def _is_workspace_true(val: object) -> bool:
  return (
    isinstance(val, dict)
    and set(val.keys()) == {'workspace'}
    and val['workspace'] is True
  )


def _read_toml_cached(
  path: Path,
  rel: str,
  cache: dict[Path, dict[str, object] | None],
  diags: list[Diagnostic],
) -> dict[str, object] | None:
  if path in cache:
    return cache[path]
  data, err = _read_toml(path, rel)
  if err is not None:
    diags.append(err)
  cache[path] = data
  return data


def _resolve_workspace_field(
  val: object,
  start_dir: Path,
  snap_dir: Path,
  field: str,
  vendor_dir: Path,
  cache: dict[Path, dict[str, object] | None],
  diags: list[Diagnostic],
) -> object:
  if not _is_workspace_true(val):
    return val
  snap_resolved = snap_dir.resolve()
  cur = start_dir
  while cur.resolve().is_relative_to(snap_resolved):
    cand = cur / 'Cargo.toml'
    if (
      cand.is_file()
      and not cand.is_symlink()
      and cand.resolve().is_relative_to(snap_resolved)
    ):
      rel = f'vendor/{cand.relative_to(vendor_dir).as_posix()}'
      data = _read_toml_cached(cand, rel, cache, diags)
      if isinstance(data, dict):
        ws = data.get('workspace')
        ws_pkg = ws.get('package') if isinstance(ws, dict) else None
        if isinstance(ws_pkg, dict) and field in ws_pkg:
          return ws_pkg[field]
    if cur == snap_dir:
      break
    cur = cur.parent
  return None


def _check_upstream_cargo_manifest(
  buck_path: Path,
  snap_dir: Path,
  vendor_dir: Path,
  targets: list[tuple[str, str]],
  toml_cache: dict[Path, dict[str, object] | None],
  diags: list[Diagnostic],
) -> None:
  cargo_path = buck_path.parent / 'Cargo.toml'
  rel = f'vendor/{cargo_path.relative_to(vendor_dir).as_posix()}'
  snap_resolved = snap_dir.resolve()
  if not cargo_path.is_file() or cargo_path.is_symlink():
    diags.append(
      Diagnostic(rel, 'missing upstream Cargo.toml beside active BUCK')
    )
    return
  if not cargo_path.resolve().is_relative_to(snap_resolved):
    diags.append(Diagnostic(rel, 'Cargo.toml escapes snapshot directory'))
    return
  data = _read_toml_cached(cargo_path, rel, toml_cache, diags)
  if data is None:
    return
  pkg = data.get('package')
  if not isinstance(pkg, dict):
    diags.append(Diagnostic(rel, 'upstream Cargo.toml lacks [package]'))
    return

  raw_ver = _resolve_workspace_field(
    pkg.get('version'),
    buck_path.parent,
    snap_dir,
    'version',
    vendor_dir,
    toml_cache,
    diags,
  )
  raw_lic = _resolve_workspace_field(
    pkg.get('license'),
    buck_path.parent,
    snap_dir,
    'license',
    vendor_dir,
    toml_cache,
    diags,
  )
  if not isinstance(raw_ver, str) or not raw_ver.strip():
    diags.append(
      Diagnostic(rel, 'upstream Cargo.toml lacks string [package].version')
    )
  for name, buck_ver in targets:
    if (
      isinstance(raw_ver, str) and raw_ver.strip() and buck_ver != raw_ver
    ):
      diags.append(
        Diagnostic(
          rel,
          f'BUCK version {buck_ver!r} for {name} does not match upstream '
          f'Cargo.toml version {raw_ver!r}',
        )
      )
    _check_cargo_license(rel, name, buck_ver, raw_lic, diags)


def check_vendor(
  repo: Path,
  *,
  uquery_runner: UqueryRunner | None = None,
  untracked_runner: UntrackedRunner | None = None,
) -> list[Diagnostic]:
  vendor_dir = repo / 'vendor'
  if not vendor_dir.exists():
    return [Diagnostic('vendor', 'directory does not exist')]
  if not vendor_dir.is_dir():
    return [Diagnostic('vendor', 'must be a directory')]

  diags: list[Diagnostic] = []
  snapshot_groups = _check_layout(vendor_dir, diags)
  _check_dup_ledger(vendor_dir, snapshot_groups, diags)
  _check_hygiene(repo, vendor_dir, diags, untracked_runner)
  snapshot_dirs = {
    snap for dirs in snapshot_groups.values() for snap in dirs
  }
  _check_uquery_reachability(repo, snapshot_dirs, diags, uquery_runner)
  toml_cache: dict[Path, dict[str, object] | None] = {}
  for buck_path, snap_dir, targets in extract_vendor_buck_targets(
    repo, vendor_dir, snapshot_dirs
  ):
    _check_upstream_cargo_manifest(
      buck_path, snap_dir, vendor_dir, targets, toml_cache, diags
    )
  return diags
