from __future__ import annotations

import json
import os
import re
import subprocess
import tomllib
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from zero.lib import Diagnostic, ZeroError, git_ls_untracked

MetadataRunner = Callable[[Path], dict[str, object]]
UntrackedRunner = Callable[[Path], list[str]]

ALLOWED_VENDOR_FILES = frozenset({'README.md', 'dup.toml'})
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
_DEP_SECTIONS = ('dependencies', 'dev-dependencies', 'build-dependencies')
_SPDX_OPS = frozenset({'AND', 'OR', 'WITH'})
_SNAPSHOT_META_KEYS = frozenset({'url', 'ref'})
_DUP_TOP_KEYS = frozenset({'version', 'duplicate'})
_DUP_ENTRY_KEYS = frozenset(
  {'name', 'snapshots', 'consumers', 'justification'}
)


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


def _default_metadata_runner(repo: Path) -> dict[str, object]:
  try:
    proc = subprocess.run(
      [
        'cargo',
        'metadata',
        '--locked',
        '--offline',
        '--format-version=1',
      ],
      cwd=repo,
      capture_output=True,
      text=True,
      check=False,
    )
  except OSError as err:
    raise ZeroError(f'Failed to run cargo metadata: {err}') from err
  if proc.returncode != 0:
    detail = proc.stderr.strip() or f'exit code {proc.returncode}'
    raise ZeroError(f'Failed to run cargo metadata: {detail}')
  try:
    data = json.loads(proc.stdout)
  except json.JSONDecodeError as err:
    raise ZeroError(
      f'Cargo metadata produced invalid JSON: {err}'
    ) from err
  if not isinstance(data, dict):
    raise ZeroError('Cargo metadata output must be a JSON object.')
  return cast(dict[str, object], data)


def _dependency_tables(
  manifest: dict[str, object],
) -> list[tuple[str, object]]:
  tables: list[tuple[str, object]] = []
  for section in _DEP_SECTIONS:
    if section in manifest:
      tables.append((section, manifest[section]))
  targets = manifest.get('target')
  if isinstance(targets, dict):
    for target_name, target in targets.items():
      if not isinstance(target, dict):
        continue
      for section in _DEP_SECTIONS:
        if section in target:
          tables.append(
            (f'target.{target_name}.{section}', target[section])
          )
  return tables


def _check_manifest_deps(
  manifest_path: Path,
  rel: str,
  repo_resolved: Path,
  workspace_deps: set[str],
  *,
  allow_version_deps: bool,
  diags: list[Diagnostic],
) -> None:
  manifest, err = _read_toml(manifest_path, rel)
  if err is not None or manifest is None:
    if err is not None:
      diags.append(err)
    return
  for section, deps in _dependency_tables(manifest):
    if not isinstance(deps, dict):
      diags.append(Diagnostic(rel, f'[{section}] must be a table'))
      continue
    for dep_name, spec in sorted(deps.items()):
      if not isinstance(spec, dict):
        if allow_version_deps and isinstance(spec, str):
          continue
        diags.append(
          Diagnostic(
            rel, f'{section}.{dep_name} must use a local path dependency'
          )
        )
        continue
      if 'git' in spec or 'registry' in spec:
        diags.append(
          Diagnostic(
            rel, f'{section}.{dep_name} has a non-local dependency source'
          )
        )
        continue
      if spec.get('workspace') is True:
        if not allow_version_deps and dep_name not in workspace_deps:
          diags.append(
            Diagnostic(
              rel,
              f'{section}.{dep_name} references an unknown workspace '
              'dependency',
            )
          )
        continue
      dep_path = spec.get('path')
      if not isinstance(dep_path, str):
        if allow_version_deps and 'version' in spec:
          continue
        diags.append(
          Diagnostic(
            rel, f'{section}.{dep_name} must use a local path dependency'
          )
        )
        continue
      resolved = (manifest_path.parent / dep_path).resolve()
      if (
        not resolved.is_relative_to(repo_resolved)
        or not (resolved / 'Cargo.toml').is_file()
      ):
        diags.append(
          Diagnostic(
            rel,
            f'{section}.{dep_name} points outside local Cargo closure',
          )
        )


def _parse_patch_table(
  root_manifest: dict[str, object],
  repo_resolved: Path,
  vendor_resolved: Path,
  diags: list[Diagnostic],
) -> tuple[dict[tuple[str, str], Path], dict[Path, str]]:
  patch_root = root_manifest.get('patch')
  patch_table = (
    patch_root.get('crates-io') if isinstance(patch_root, dict) else None
  )
  if not isinstance(patch_table, dict):
    diags.append(
      Diagnostic('Cargo.toml', '[patch.crates-io] must be a table')
    )
    return {}, {}

  by_identity: dict[tuple[str, str], Path] = {}
  by_manifest: dict[Path, str] = {}
  for alias, spec in sorted(patch_table.items()):
    if not isinstance(spec, dict):
      diags.append(
        Diagnostic(
          'Cargo.toml', f'patch.crates-io.{alias} must be a table'
        )
      )
      continue
    if 'git' in spec or 'registry' in spec:
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} has a non-local source',
        )
      )
      continue
    patch_path = spec.get('path')
    if not isinstance(patch_path, str) or not patch_path.strip():
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} must specify a string path',
        )
      )
      continue
    resolved_dir = (repo_resolved / patch_path).resolve()
    target_manifest = (resolved_dir / 'Cargo.toml').resolve()
    if (
      not resolved_dir.is_relative_to(vendor_resolved)
      or resolved_dir == vendor_resolved
      or not target_manifest.is_relative_to(vendor_resolved)
      or not target_manifest.is_file()
    ):
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} path must resolve to a Cargo crate '
          'inside vendor/',
        )
      )
      continue
    target_rel = target_manifest.relative_to(repo_resolved).as_posix()
    target_data, err = _read_toml(target_manifest, target_rel)
    if err is not None or target_data is None:
      if err is not None:
        diags.append(err)
      continue
    pkg = target_data.get('package')
    if not isinstance(pkg, dict):
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} target lacks [package] table',
        )
      )
      continue
    pkg_name = pkg.get('name')
    has_valid_name = isinstance(pkg_name, str) and bool(pkg_name.strip())
    if not has_valid_name:
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} target lacks a string [package].name',
        )
      )
    pkg_ver = pkg.get('version')
    is_ws_ver = (
      isinstance(pkg_ver, dict)
      and set(pkg_ver.keys()) == {'workspace'}
      and pkg_ver['workspace'] is True
    )
    if not isinstance(pkg_ver, str) and not is_ws_ver:
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} target [package].version must be a '
          'string or { workspace = true }',
        )
      )
    if 'package' in spec:
      spec_pkg = spec['package']
      if not isinstance(spec_pkg, str):
        diags.append(
          Diagnostic(
            'Cargo.toml',
            f'patch.crates-io.{alias} package field must be a string',
          )
        )
      elif has_valid_name and spec_pkg != pkg_name:
        diags.append(
          Diagnostic(
            'Cargo.toml',
            f'patch.crates-io.{alias} package {spec_pkg!r} does not '
            f'match target {pkg_name!r}',
          )
        )
    if target_manifest in by_manifest:
      prev = by_manifest[target_manifest]
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} duplicates target manifest already '
          f'patched by {prev}',
        )
      )
      continue
    by_manifest[target_manifest] = alias
    if has_valid_name and isinstance(pkg_ver, str):
      assert isinstance(pkg_name, str)
      identity = (pkg_name, pkg_ver)
      if identity in by_identity:
        diags.append(
          Diagnostic(
            'Cargo.toml',
            f'patch.crates-io.{alias} duplicates package '
            f'{pkg_name} {pkg_ver}',
          )
        )
        continue
      by_identity[identity] = target_manifest
  return by_identity, by_manifest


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


def _check_cargo_lock(
  repo: Path,
  metadata_ids: set[tuple[str, str]],
  diags: list[Diagnostic],
) -> None:
  lock_path = repo / 'Cargo.lock'
  rel = 'Cargo.lock'
  if not lock_path.is_file():
    diags.append(Diagnostic(rel, 'missing Cargo.lock'))
    return
  lock_data, err = _read_toml(lock_path, rel)
  if err is not None or lock_data is None:
    if err is not None:
      diags.append(err)
    return
  packages = lock_data.get('package', [])
  if not isinstance(packages, list):
    diags.append(Diagnostic(rel, 'package must be a list of tables'))
    return

  lock_ids: set[tuple[str, str]] = set()
  for idx, entry in enumerate(packages):
    if not isinstance(entry, dict):
      diags.append(Diagnostic(rel, f'package[{idx}] must be a table'))
      continue
    name = entry.get('name')
    version = entry.get('version')
    source = entry.get('source')
    if not isinstance(name, str) or not isinstance(version, str):
      diags.append(
        Diagnostic(
          rel, f'package[{idx}] must have string name and version'
        )
      )
      continue
    if source is not None:
      diags.append(
        Diagnostic(
          rel,
          f'package {name} {version} has non-local source {source!r}',
        )
      )
    lock_ids.add((name, version))

  for name, version in sorted(metadata_ids - lock_ids):
    diags.append(
      Diagnostic(
        rel,
        f'missing package {name} {version} reported by cargo metadata',
      )
    )
  for name, version in sorted(lock_ids - metadata_ids):
    diags.append(
      Diagnostic(
        rel,
        f'extra package {name} {version} not reported by cargo metadata',
      )
    )


def _check_cargo_closure(
  repo: Path,
  vendor_dir: Path,
  snapshot_dirs: set[str],
  diags: list[Diagnostic],
  metadata_runner: MetadataRunner | None,
) -> None:
  repo_resolved = repo.resolve()
  vendor_resolved = vendor_dir.resolve()
  root_manifest_path = repo / 'Cargo.toml'
  if not root_manifest_path.is_file():
    diags.append(Diagnostic('Cargo.toml', 'missing root Cargo.toml'))
    return
  root_manifest, err = _read_toml(root_manifest_path, 'Cargo.toml')
  if err is not None or root_manifest is None:
    if err is not None:
      diags.append(err)
    return

  workspace = root_manifest.get('workspace')
  if not isinstance(workspace, dict):
    diags.append(Diagnostic('Cargo.toml', '[workspace] must be a table'))
    workspace = {}

  exclude = workspace.get('exclude')
  if not isinstance(exclude, list) or 'vendor' not in exclude:
    diags.append(
      Diagnostic('Cargo.toml', '[workspace].exclude must contain "vendor"')
    )

  ws_deps_raw = workspace.get('dependencies')
  workspace_deps: set[str] = set()
  if 'dependencies' in workspace and not isinstance(ws_deps_raw, dict):
    diags.append(
      Diagnostic('Cargo.toml', '[workspace.dependencies] must be a table')
    )
  elif isinstance(ws_deps_raw, dict):
    workspace_deps = set(ws_deps_raw.keys())
    for dep_name, spec in sorted(ws_deps_raw.items()):
      if not isinstance(spec, dict):
        continue
      if 'git' in spec or 'registry' in spec:
        diags.append(
          Diagnostic(
            'Cargo.toml',
            f'workspace.dependencies.{dep_name} has a non-local source',
          )
        )
      elif 'path' in spec:
        dep_path = spec['path']
        if not isinstance(dep_path, str):
          diags.append(
            Diagnostic(
              'Cargo.toml',
              f'workspace.dependencies.{dep_name} path must be a string',
            )
          )
          continue
        resolved = (repo_resolved / dep_path).resolve()
        if (
          not resolved.is_relative_to(repo_resolved)
          or resolved.is_relative_to(vendor_resolved)
          or not (resolved / 'Cargo.toml').is_file()
        ):
          diags.append(
            Diagnostic(
              'Cargo.toml',
              f'workspace.dependencies.{dep_name} must not directly '
              'reference vendor/, an external path, or a missing crate',
            )
          )

  members_raw = workspace.get('members', [])
  member_dirs: set[Path] = set()
  if isinstance(members_raw, list):
    for member in members_raw:
      if isinstance(member, str):
        member_dirs.add((repo_resolved / member).resolve())

  patch_by_id, patch_by_manifest = _parse_patch_table(
    root_manifest, repo_resolved, vendor_resolved, diags
  )

  runner = (
    _default_metadata_runner
    if metadata_runner is None
    else metadata_runner
  )
  metadata = runner(repo)
  packages_raw = metadata.get('packages')
  if not isinstance(packages_raw, list):
    raise ZeroError('Cargo metadata packages must be a list.')

  metadata_ids: set[tuple[str, str]] = set()
  manifest_to_id: dict[Path, tuple[str, str]] = {}
  active_vendored: dict[tuple[str, str], Path] = {}
  active_vendored_manifests: set[Path] = set()
  used_snapshots: set[str] = set()

  for idx, pkg in enumerate(packages_raw):
    if not isinstance(pkg, dict):
      raise ZeroError(f'Cargo metadata packages[{idx}] must be an object.')
    name = pkg.get('name')
    version = pkg.get('version')
    manifest_raw = pkg.get('manifest_path')
    if (
      not isinstance(name, str)
      or not isinstance(version, str)
      or not isinstance(manifest_raw, str)
    ):
      raise ZeroError(
        f'Cargo metadata packages[{idx}] must contain string name, '
        'version, and manifest_path.'
      )
    identity = (name, version)
    metadata_ids.add(identity)
    if pkg.get('source') is not None:
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'cargo metadata package {name} {version} has non-local source '
          f'{pkg["source"]!r}',
        )
      )
    manifest = Path(manifest_raw).resolve()
    manifest_to_id[manifest] = identity
    rel = (
      manifest.relative_to(repo_resolved).as_posix()
      if manifest.is_relative_to(repo_resolved)
      else manifest.as_posix()
    )
    if manifest.is_relative_to(vendor_resolved):
      active_vendored[identity] = manifest
      active_vendored_manifests.add(manifest)
      snap_parts = manifest.relative_to(vendor_resolved).parts
      if snap_parts:
        used_snapshots.add(snap_parts[0])
      _check_manifest_deps(
        manifest,
        rel,
        repo_resolved,
        workspace_deps,
        allow_version_deps=True,
        diags=diags,
      )
      _check_cargo_license(rel, name, version, pkg.get('license'), diags)
    elif (
      manifest.parent == repo_resolved or manifest.parent in member_dirs
    ):
      _check_manifest_deps(
        manifest,
        rel,
        repo_resolved,
        workspace_deps,
        allow_version_deps=False,
        diags=diags,
      )
    else:
      diags.append(
        Diagnostic(
          rel,
          f'cargo package {name} {version} is outside repository and '
          'vendor/',
        )
      )

  resolved_patch_by_id = dict(patch_by_id)
  for manifest, alias in sorted(
    patch_by_manifest.items(), key=lambda item: item[1]
  ):
    if manifest not in manifest_to_id:
      continue
    identity = manifest_to_id[manifest]
    existing = resolved_patch_by_id.get(identity)
    if existing is not None and existing != manifest:
      name, version = identity
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'patch.crates-io.{alias} duplicates package {name} {version}',
        )
      )
    else:
      resolved_patch_by_id[identity] = manifest

  for identity, manifest in sorted(active_vendored.items()):
    name, version = identity
    if manifest not in patch_by_manifest:
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'missing [patch.crates-io] entry for {name} {version}',
        )
      )
    elif (
      identity in resolved_patch_by_id
      and resolved_patch_by_id[identity] != manifest
    ):
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'[patch.crates-io] entry for {name} {version} does not match '
          'active manifest',
        )
      )

  reported_unused: set[Path] = set()
  for identity, manifest in sorted(resolved_patch_by_id.items()):
    name, version = identity
    if identity not in active_vendored:
      reported_unused.add(manifest)
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'unused [patch.crates-io] entry for {name} {version}',
        )
      )
  for manifest, alias in sorted(patch_by_manifest.items()):
    if (
      manifest not in active_vendored_manifests
      and manifest not in reported_unused
    ):
      diags.append(
        Diagnostic(
          'Cargo.toml',
          f'unused [patch.crates-io] entry {alias!r}',
        )
      )

  for snap in sorted(snapshot_dirs - used_snapshots):
    diags.append(
      Diagnostic(f'vendor/{snap}', 'unused vendor snapshot directory')
    )

  _check_cargo_lock(repo, metadata_ids, diags)


def check_vendor(
  repo: Path,
  *,
  metadata_runner: MetadataRunner | None = None,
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
  _check_cargo_closure(
    repo, vendor_dir, snapshot_dirs, diags, metadata_runner
  )
  return diags
