from __future__ import annotations

import ast
import os
import tomllib
from pathlib import Path, PurePosixPath

from zero.lib import (
  Diagnostic,
  ZeroError,
  is_pentagram_vendor_buck,
  read_workspace,
)

_SORTED_LIST_ATTRS = ('deps', 'features', 'extra_srcs', 'rustc_flags')


def _is_non_empty_stripped(value: object) -> bool:
  return isinstance(value, str) and bool(value) and value.strip() == value


def _on_walk_error(err: OSError) -> None:
  raise ZeroError(f'Failed to read {err.filename}: {err}') from err


def _parse_buck_ast(
  path: Path, rel: str, diags: list[Diagnostic]
) -> ast.Module | None:
  try:
    text = path.read_text(encoding='utf-8')
  except (OSError, UnicodeDecodeError) as err:
    diags.append(Diagnostic(rel, f'failed to read BUCK file: {err}'))
    return None
  try:
    return ast.parse(text, filename=rel)
  except SyntaxError as err:
    diags.append(
      Diagnostic(rel, f'failed to parse BUCK file: {err.msg}', err.lineno)
    )
    return None


def _str_literal(node: ast.expr) -> str | None:
  if isinstance(node, ast.Constant) and isinstance(node.value, str):
    return node.value
  return None


def _non_empty_str_literal(node: ast.expr) -> str | None:
  val = _str_literal(node)
  return val if val is not None and _is_non_empty_stripped(val) else None


def _check_load_call(
  call: ast.Call,
  rel: str,
  expected_module: str,
  allowed_symbols: frozenset[str],
  diags: list[Diagnostic],
  *,
  exact_symbols: tuple[str, ...] | None = None,
) -> None:
  if call.keywords:
    diags.append(
      Diagnostic(rel, 'load() must not use keyword arguments', call.lineno)
    )
    return
  str_args: list[str] = []
  for arg in call.args:
    val = _str_literal(arg)
    if val is None:
      diags.append(
        Diagnostic(rel, 'load() arguments must be strings', call.lineno)
      )
      return
    str_args.append(val)
  if len(str_args) < 2:
    diags.append(
      Diagnostic(
        rel,
        f'load() must load from {expected_module!r} with at least one '
        'symbol',
        call.lineno,
      )
    )
    return
  if str_args[0] != expected_module:
    diags.append(
      Diagnostic(
        rel,
        f'load() must reference {expected_module!r}, got {str_args[0]!r}',
        call.lineno,
      )
    )
    return
  symbols = tuple(str_args[1:])
  if exact_symbols is not None:
    if symbols != exact_symbols:
      expected = ', '.join(repr(s) for s in exact_symbols)
      diags.append(
        Diagnostic(
          rel,
          f'load() must import strictly ({expected}) from '
          f'{expected_module!r}',
          call.lineno,
        )
      )
  else:
    disallowed = [s for s in symbols if s not in allowed_symbols]
    if disallowed:
      joined = ', '.join(repr(s) for s in disallowed)
      diags.append(
        Diagnostic(
          rel,
          f'load() imports disallowed symbol(s) {joined} from '
          f'{expected_module!r}',
          call.lineno,
        )
      )


def _check_string_list_node(
  node: ast.expr,
  rel: str,
  attr: str,
  diags: list[Diagnostic],
  *,
  allow_select: bool,
  allow_add: bool,
) -> list[str]:
  if isinstance(node, ast.List):
    vals: list[str] = []
    ok = True
    for elt in node.elts:
      s = _str_literal(elt)
      if s is None:
        diags.append(
          Diagnostic(
            rel, f'{attr} entries must be string literals', elt.lineno
          )
        )
        ok = False
      else:
        vals.append(s)
    if ok and vals != sorted(vals):
      diags.append(
        Diagnostic(rel, f'{attr} list must be sorted', node.lineno)
      )
    return vals
  if (
    allow_select
    and isinstance(node, ast.Call)
    and isinstance(node.func, ast.Name)
    and node.func.id == 'select'
  ):
    if (
      len(node.args) != 1
      or node.keywords
      or not isinstance(node.args[0], ast.Dict)
    ):
      diags.append(
        Diagnostic(
          rel,
          f'{attr} select() must take a single dict literal',
          node.lineno,
        )
      )
      return []
    collected: list[str] = []
    sel_dict = node.args[0]
    for key, val in zip(sel_dict.keys, sel_dict.values, strict=True):
      if key is None or _str_literal(key) is None:
        diags.append(
          Diagnostic(
            rel,
            f'{attr} select() keys must be string literals',
            node.lineno,
          )
        )
      collected.extend(
        _check_string_list_node(
          val,
          rel,
          f'{attr} select branch',
          diags,
          allow_select=False,
          allow_add=False,
        )
      )
    return collected
  if (
    allow_add
    and isinstance(node, ast.BinOp)
    and isinstance(node.op, ast.Add)
  ):
    left = _check_string_list_node(
      node.left,
      rel,
      attr,
      diags,
      allow_select=allow_select,
      allow_add=True,
    )
    right = _check_string_list_node(
      node.right,
      rel,
      attr,
      diags,
      allow_select=allow_select,
      allow_add=True,
    )
    return [*left, *right]
  diags.append(
    Diagnostic(rel, f'{attr} must be a list of strings', node.lineno)
  )
  return []


def _extract_rule_kwargs(
  call: ast.Call, rel: str, rule: str, diags: list[Diagnostic]
) -> dict[str, ast.expr] | None:
  if call.args:
    diags.append(
      Diagnostic(
        rel, f'{rule}() must not use positional arguments', call.lineno
      )
    )
  kwargs: dict[str, ast.expr] = {}
  for kw in call.keywords:
    if kw.arg is None:
      diags.append(
        Diagnostic(
          rel, f'{rule}() must not use **kwargs unpacking', call.lineno
        )
      )
      return None
    kwargs[kw.arg] = kw.value
  return kwargs


def _check_vendor_dep_ref(
  rel: str,
  dep: str,
  line: int,
  dup_snapshots: set[str],
  actual_aliases: dict[str, str] | None,
  diags: list[Diagnostic],
) -> None:
  if dep.startswith('//:'):
    alias_name = dep.removeprefix('//:')
    if not alias_name:
      diags.append(
        Diagnostic(rel, f'invalid empty alias dependency {dep!r}', line)
      )
    elif actual_aliases is not None and alias_name not in actual_aliases:
      diags.append(
        Diagnostic(
          rel,
          f'dependency {dep!r} references unknown alias in vendor/BUCK',
          line,
        )
      )
    return
  if dep.startswith('//'):
    rest = dep.removeprefix('//')
    pkg_part, sep, target = rest.partition(':')
    pkg_segments = pkg_part.split('/')
    pkg_path = PurePosixPath(pkg_part)
    snap = pkg_segments[0]
    if (
      not pkg_part
      or '' in pkg_segments
      or '..' in pkg_path.parts
      or '.' in pkg_segments
      or not sep
      or not target.strip()
      or snap not in dup_snapshots
    ):
      diags.append(
        Diagnostic(
          rel,
          f'dependency {dep!r} must use canonical unversioned '
          "'//:<alias>' form",
          line,
        )
      )
    return
  diags.append(
    Diagnostic(
      rel,
      f"dependency {dep!r} must use canonical unversioned '//:<alias>' "
      'form',
      line,
    )
  )


def _check_vendor_buck_root(
  vendor_dir: Path, diags: list[Diagnostic]
) -> dict[str, str] | None:
  buck_path = vendor_dir / 'BUCK'
  rel = 'vendor/BUCK'
  if not buck_path.is_file() or buck_path.is_symlink():
    diags.append(Diagnostic(rel, 'missing vendor/BUCK alias file'))
    return None
  tree = _parse_buck_ast(buck_path, rel, diags)
  if tree is None:
    return None

  aliases: dict[str, str] = {}
  names: list[str] = []
  for stmt in tree.body:
    if (
      not isinstance(stmt, ast.Expr)
      or not isinstance(stmt.value, ast.Call)
      or not isinstance(stmt.value.func, ast.Name)
    ):
      diags.append(
        Diagnostic(
          rel,
          'only load() and alias() statements are allowed in vendor/BUCK',
          stmt.lineno,
        )
      )
      continue
    call = stmt.value
    assert isinstance(call.func, ast.Name)
    fn_name = call.func.id
    if fn_name == 'load':
      _check_load_call(
        call,
        rel,
        '//:rules.bzl',
        frozenset({'alias'}),
        diags,
        exact_symbols=('alias',),
      )
      continue
    if fn_name != 'alias':
      diags.append(
        Diagnostic(
          rel,
          f'unexpected call {fn_name}() in vendor/BUCK',
          call.lineno,
        )
      )
      continue
    kwargs = _extract_rule_kwargs(call, rel, 'alias', diags)
    if kwargs is None:
      continue
    if set(kwargs.keys()) != {'name', 'actual'}:
      diags.append(
        Diagnostic(
          rel,
          'alias() must specify strictly name and actual',
          call.lineno,
        )
      )
      continue
    alias_name = _non_empty_str_literal(kwargs['name'])
    actual = _non_empty_str_literal(kwargs['actual'])
    if alias_name is None or actual is None:
      diags.append(
        Diagnostic(
          rel,
          'alias() name and actual must be non-empty stripped strings',
          call.lineno,
        )
      )
      continue
    if alias_name in aliases:
      diags.append(
        Diagnostic(rel, f'duplicate alias {alias_name!r}', call.lineno)
      )
      continue
    names.append(alias_name)
    aliases[alias_name] = actual

  if names != sorted(names):
    diags.append(Diagnostic(rel, 'alias entries must be sorted by name'))
  return aliases


def _vendor_snapshot_dirs(vendor_dir: Path) -> set[str]:
  if not vendor_dir.is_dir():
    return set()
  try:
    entries = list(vendor_dir.iterdir())
  except OSError as err:
    raise ZeroError(f'Failed to read {vendor_dir}: {err}') from err
  return {
    entry.name
    for entry in entries
    if entry.is_dir() and not entry.is_symlink()
  }


def _read_dup_snapshots(
  vendor_dir: Path, snapshot_dirs: set[str]
) -> set[str]:
  dup_path = vendor_dir / 'dup.toml'
  if not dup_path.is_file() or dup_path.is_symlink():
    return set()
  try:
    ledger = tomllib.loads(dup_path.read_text(encoding='utf-8'))
  except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
    return set()
  raw_entries = ledger.get('duplicate', [])
  if not isinstance(raw_entries, list):
    return set()
  dup_snapshots: set[str] = set()
  for entry in raw_entries:
    if not isinstance(entry, dict):
      continue
    snapshots = entry.get('snapshots')
    if (
      isinstance(snapshots, list)
      and all(isinstance(s, str) for s in snapshots)
      and len(set(snapshots)) >= 2
      and all(s in snapshot_dirs for s in snapshots)
    ):
      dup_snapshots.update(snapshots)
  return dup_snapshots


def extract_vendor_buck_targets(
  repo: Path, vendor_dir: Path, snapshot_dirs: set[str]
) -> list[tuple[Path, Path, list[tuple[str, str]]]]:
  results: list[tuple[Path, Path, list[tuple[str, str]]]] = []
  for snap in sorted(snapshot_dirs):
    snap_dir = vendor_dir / snap
    for root_str, dirnames, filenames in os.walk(
      snap_dir, topdown=True, followlinks=False, onerror=_on_walk_error
    ):
      root = Path(root_str)
      dirnames[:] = sorted(d for d in dirnames if d != '.git')
      if 'BUCK' not in filenames:
        continue
      buck_path = root / 'BUCK'
      if buck_path.is_symlink():
        continue
      rel = buck_path.relative_to(repo).as_posix()
      if not is_pentagram_vendor_buck(buck_path, rel):
        continue
      try:
        text = buck_path.read_text(encoding='utf-8')
      except OSError as err:
        raise ZeroError(f'Failed to read {rel}: {err}') from err
      except UnicodeDecodeError:
        continue
      try:
        tree = ast.parse(text, filename=rel)
      except SyntaxError:
        continue
      targets: list[tuple[str, str]] = []
      for stmt in tree.body:
        if (
          not isinstance(stmt, ast.Expr)
          or not isinstance(stmt.value, ast.Call)
          or not isinstance(stmt.value.func, ast.Name)
          or stmt.value.func.id != 'rust_library'
        ):
          continue
        kwargs: dict[str, ast.expr] = {}
        unpacked = False
        for kw in stmt.value.keywords:
          if kw.arg is None:
            unpacked = True
            break
          kwargs[kw.arg] = kw.value
        if unpacked:
          continue
        name_node = kwargs.get('name')
        ver_node = kwargs.get('version')
        name = _non_empty_str_literal(name_node) if name_node else None
        version = _non_empty_str_literal(ver_node) if ver_node else None
        if name is not None and version is not None:
          targets.append((name, version))
      if targets:
        results.append((buck_path, snap_dir, targets))
  return results


def _check_active_vendor_crates(
  repo: Path,
  vendor_dir: Path,
  snapshot_dirs: set[str],
  dup_snapshots: set[str],
  actual_aliases: dict[str, str] | None,
  diags: list[Diagnostic],
) -> dict[str, str]:
  expected_aliases: dict[str, str] = {}

  for snap in sorted(snapshot_dirs):
    snap_dir = vendor_dir / snap
    for root_str, dirnames, filenames in os.walk(
      snap_dir, topdown=True, followlinks=False, onerror=_on_walk_error
    ):
      root = Path(root_str)
      dirnames[:] = sorted(d for d in dirnames if d != '.git')
      if 'BUCK' not in filenames:
        continue
      buck_path = root / 'BUCK'
      rel = buck_path.relative_to(repo).as_posix()
      if buck_path.is_symlink():
        diags.append(Diagnostic(rel, 'BUCK file must not be a symlink'))
        continue
      if not is_pentagram_vendor_buck(buck_path, rel):
        continue
      tree = _parse_buck_ast(buck_path, rel, diags)
      if tree is None:
        continue

      rel_dir = root.relative_to(vendor_dir).as_posix()
      for stmt in tree.body:
        if (
          not isinstance(stmt, ast.Expr)
          or not isinstance(stmt.value, ast.Call)
          or not isinstance(stmt.value.func, ast.Name)
        ):
          diags.append(
            Diagnostic(
              rel,
              'only load() and rust_library() statements are allowed',
              stmt.lineno,
            )
          )
          continue
        call = stmt.value
        assert isinstance(call.func, ast.Name)
        fn_name = call.func.id
        if fn_name == 'load':
          _check_load_call(
            call, rel, '//:rules.bzl', frozenset({'rust_library'}), diags
          )
          continue
        if fn_name != 'rust_library':
          diags.append(
            Diagnostic(
              rel,
              f'unexpected rule {fn_name}() in vendor BUCK',
              call.lineno,
            )
          )
          continue
        kwargs = _extract_rule_kwargs(call, rel, 'rust_library', diags)
        if kwargs is None:
          continue
        if 'visibility' in kwargs:
          diags.append(
            Diagnostic(
              rel,
              'rust_library() must not specify visibility',
              call.lineno,
            )
          )
        name_node = kwargs.get('name')
        ver_node = kwargs.get('version')
        name = _non_empty_str_literal(name_node) if name_node else None
        version = _non_empty_str_literal(ver_node) if ver_node else None
        if name is None:
          diags.append(
            Diagnostic(
              rel,
              'rust_library() name must be a non-empty stripped string',
              call.lineno,
            )
          )
        if version is None:
          diags.append(
            Diagnostic(
              rel,
              'rust_library() version must be a non-empty stripped string',
              call.lineno,
            )
          )
        if name is not None and version is not None:
          actual_target = f'//{rel_dir}:{name}'
          alias_keys = [name]
          if '-' in name:
            alias_keys.append(name.replace('-', '_'))
          for alias_key in alias_keys:
            prev = expected_aliases.get(alias_key)
            if prev is not None and prev != actual_target:
              diags.append(
                Diagnostic(
                  rel,
                  f'alias {alias_key!r} collides between {prev} and '
                  f'{actual_target}',
                  call.lineno,
                )
              )
            else:
              expected_aliases[alias_key] = actual_target

        for attr in _SORTED_LIST_ATTRS:
          if attr not in kwargs:
            continue
          vals = _check_string_list_node(
            kwargs[attr],
            rel,
            attr,
            diags,
            allow_select=True,
            allow_add=True,
          )
          if attr == 'deps':
            for dep in vals:
              _check_vendor_dep_ref(
                rel,
                dep,
                kwargs[attr].lineno,
                dup_snapshots,
                actual_aliases,
                diags,
              )

        if 'named_deps' in kwargs:
          nd_node = kwargs['named_deps']
          if not isinstance(nd_node, ast.Dict):
            diags.append(
              Diagnostic(
                rel,
                'named_deps must be a dict literal of string deps',
                nd_node.lineno,
              )
            )
          else:
            for key_node, val_node in zip(
              nd_node.keys, nd_node.values, strict=True
            ):
              if key_node is None or _str_literal(key_node) is None:
                diags.append(
                  Diagnostic(
                    rel,
                    'named_deps keys must be string literals',
                    nd_node.lineno,
                  )
                )
              dep = _str_literal(val_node)
              if dep is None:
                diags.append(
                  Diagnostic(
                    rel,
                    'named_deps values must be string literals',
                    val_node.lineno,
                  )
                )
              else:
                _check_vendor_dep_ref(
                  rel,
                  dep,
                  val_node.lineno,
                  dup_snapshots,
                  actual_aliases,
                  diags,
                )

  return expected_aliases


def _check_alias_parity(
  expected: dict[str, str],
  actual: dict[str, str],
  diags: list[Diagnostic],
) -> None:
  rel = 'vendor/BUCK'
  for name in sorted(set(expected.keys()) - set(actual.keys())):
    diags.append(
      Diagnostic(rel, f'missing alias {name!r} -> {expected[name]}')
    )
  for name in sorted(set(actual.keys()) - set(expected.keys())):
    diags.append(
      Diagnostic(rel, f'extra alias {name!r} -> {actual[name]}')
    )
  for name in sorted(set(expected.keys()) & set(actual.keys())):
    if expected[name] != actual[name]:
      diags.append(
        Diagnostic(
          rel,
          f'alias {name!r} points to {actual[name]}, expected '
          f'{expected[name]}',
        )
      )


def _check_boot_packages(
  repo: Path,
  actual_aliases: dict[str, str] | None,
  diags: list[Diagnostic],
) -> None:
  ws_members = read_workspace(repo)
  if list(ws_members) != sorted(ws_members):
    diags.append(
      Diagnostic('workspace.bzl', 'rust_members must be sorted')
    )
  if len(set(ws_members)) != len(ws_members):
    diags.append(
      Diagnostic(
        'workspace.bzl', 'rust_members must not contain duplicates'
      )
    )

  boot_dir = repo / 'boot'
  boot_dirs: set[str] = set()
  if boot_dir.is_dir():
    try:
      entries = sorted(boot_dir.iterdir(), key=lambda p: p.name)
    except OSError as err:
      raise ZeroError(f'Failed to read {boot_dir}: {err}') from err
    for entry in entries:
      if entry.is_dir() and (entry / 'BUCK').is_file():
        boot_dirs.add(f'boot/{entry.name}')

  ws_set = set(ws_members)
  for missing in sorted(boot_dirs - ws_set):
    diags.append(
      Diagnostic(
        'workspace.bzl', f'rust_members missing boot package {missing!r}'
      )
    )
  for extra in sorted(ws_set - boot_dirs):
    diags.append(
      Diagnostic(
        'workspace.bzl',
        f'rust_members entry {extra!r} has no matching boot/*/BUCK',
      )
    )

  allowed_rules = frozenset({'rust_library', 'rust_binary'})
  for rel_dir in sorted(boot_dirs):
    buck_path = repo / rel_dir / 'BUCK'
    rel = f'{rel_dir}/BUCK'
    tree = _parse_buck_ast(buck_path, rel, diags)
    if tree is None:
      continue
    for stmt in tree.body:
      if (
        not isinstance(stmt, ast.Expr)
        or not isinstance(stmt.value, ast.Call)
        or not isinstance(stmt.value.func, ast.Name)
      ):
        diags.append(
          Diagnostic(
            rel,
            'only load(), rust_library(), and rust_binary() statements '
            'are allowed',
            stmt.lineno,
          )
        )
        continue
      call = stmt.value
      assert isinstance(call.func, ast.Name)
      fn_name = call.func.id
      if fn_name == 'load':
        _check_load_call(
          call, rel, '@buck//:rules.bzl', allowed_rules, diags
        )
        continue
      if fn_name not in allowed_rules:
        diags.append(
          Diagnostic(
            rel,
            f'unexpected rule {fn_name}() in boot BUCK',
            call.lineno,
          )
        )
        continue
      kwargs = _extract_rule_kwargs(call, rel, fn_name, diags)
      if kwargs is None:
        continue
      name_node = kwargs.get('name')
      if name_node is None or _non_empty_str_literal(name_node) is None:
        diags.append(
          Diagnostic(
            rel,
            f'{fn_name}() name must be a non-empty stripped string',
            call.lineno,
          )
        )
      for attr in ('deps', 'test_deps'):
        if attr not in kwargs:
          continue
        deps = _check_string_list_node(
          kwargs[attr],
          rel,
          attr,
          diags,
          allow_select=False,
          allow_add=False,
        )
        for dep in deps:
          if dep.startswith('//boot/'):
            rest = dep.removeprefix('//')
            pkg_part, sep, target = rest.partition(':')
            pkg_segments = pkg_part.split('/')
            if (
              not sep
              or not target.strip()
              or len(pkg_segments) != 2
              or pkg_segments[0] != 'boot'
              or not pkg_segments[1]
              or pkg_segments[1] in ('.', '..')
              or pkg_part not in boot_dirs
            ):
              diags.append(
                Diagnostic(
                  rel,
                  f'{attr} dependency {dep!r} must reference a valid '
                  '//boot/<member>:<target>',
                  kwargs[attr].lineno,
                )
              )
            continue
          if dep.startswith('vendor//:'):
            alias_name = dep.removeprefix('vendor//:')
            if not alias_name:
              diags.append(
                Diagnostic(
                  rel,
                  f'{attr} has empty vendor alias {dep!r}',
                  kwargs[attr].lineno,
                )
              )
            elif (
              actual_aliases is not None
              and alias_name not in actual_aliases
            ):
              diags.append(
                Diagnostic(
                  rel,
                  f'{attr} dependency {dep!r} references unknown alias '
                  'in vendor/BUCK',
                  kwargs[attr].lineno,
                )
              )
            continue
          diags.append(
            Diagnostic(
              rel,
              f'{attr} dependency {dep!r} must reference //boot/... or '
              'unversioned vendor//:<alias>',
              kwargs[attr].lineno,
            )
          )


def check_buck(repo: Path) -> list[Diagnostic]:
  diags: list[Diagnostic] = []
  vendor_dir = repo / 'vendor'
  actual_aliases = _check_vendor_buck_root(vendor_dir, diags)
  snapshot_dirs = _vendor_snapshot_dirs(vendor_dir)
  dup_snapshots = _read_dup_snapshots(vendor_dir, snapshot_dirs)
  expected_aliases = _check_active_vendor_crates(
    repo, vendor_dir, snapshot_dirs, dup_snapshots, actual_aliases, diags
  )
  if actual_aliases is not None:
    _check_alias_parity(expected_aliases, actual_aliases, diags)
  _check_boot_packages(repo, actual_aliases, diags)
  return diags
