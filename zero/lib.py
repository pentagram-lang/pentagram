from __future__ import annotations

import posixpath
import re
import shlex
import stat
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

Runner = Callable[[Sequence[str], Path | None], int]
PYTEST_SUITE_DIRS: Mapping[str, str] = {'ztest': 'zero', 'ptest': 'proj'}
PYTEST_PARALLEL_THRESHOLD = 32
_TEST_DEF_RE = re.compile(r'^def test_', re.MULTILINE)


class ZeroError(Exception):
  def __init__(self, message: str = '', exit_code: int = 1) -> None:
    super().__init__(message)
    self.exit_code = exit_code


@dataclass(frozen=True, slots=True)
class Diagnostic:
  path: str
  message: str
  line: int | None = None

  def format(self) -> str:
    if self.line is not None:
      return f'{self.path}:{self.line}: {self.message}'
    return f'{self.path}: {self.message}'


def find_repo_root(start: Path | None = None) -> Path:
  base = (Path.cwd() if start is None else start).resolve()
  for candidate in (base, *base.parents):
    if (candidate / 'zero' / '__main__.py').is_file():
      return candidate
  raise ZeroError('zero/__main__.py not found in parent directories.')


def run_cmd(cmd: Sequence[str], cwd: Path | None = None) -> int:
  print(f'Running: {shlex.join(cmd)}', flush=True)
  try:
    return subprocess.run(cmd, cwd=cwd, check=False).returncode
  except OSError as err:
    print(f'Error: {err}', file=sys.stderr, flush=True)
    return 127


def timed_step(label: str, action: Callable[[], bool]) -> bool:
  start = time.perf_counter()
  ok = action()
  elapsed = time.perf_counter() - start
  status = 'PASS' if ok else 'FAIL'
  print(f'[{status}] {label} ({elapsed:.2f}s)', flush=True)
  return ok


def run_timed_cmd(
  label: str,
  cmd: Sequence[str],
  *,
  cwd: Path | None = None,
  runner: Runner = run_cmd,
) -> bool:
  return timed_step(label, lambda: runner(cmd, cwd) == 0)


def git_ls_untracked(repo: Path, pathspec: str) -> list[str]:
  try:
    proc = subprocess.run(
      ['git', '-C', str(repo), 'ls-files', '-z', '-o', '--', pathspec],
      capture_output=True,
      check=False,
    )
  except OSError as err:
    raise ZeroError(f'Failed to run git ls-files: {err}') from err
  if proc.returncode != 0:
    detail = (
      proc.stderr.decode('utf-8', errors='replace').strip()
      or f'exit code {proc.returncode}'
    )
    raise ZeroError(f'Failed to run git ls-files: {detail}')
  try:
    return sorted(
      {
        entry.decode('utf-8')
        for entry in proc.stdout.split(b'\x00')
        if entry
      }
    )
  except UnicodeDecodeError as err:
    raise ZeroError(f'Failed to run git ls-files: {err}') from err


def repo_files(
  repo: Path, *, exclude_vendor_snapshots: bool = False
) -> list[str]:
  gitignore = repo / '.gitignore'
  try:
    gitignore_stat = gitignore.stat()
  except FileNotFoundError:
    if gitignore.is_symlink():
      raise ZeroError(
        'Failed to read .gitignore: broken symbolic link.'
      ) from None
    has_gitignore = False
  except OSError as err:
    raise ZeroError(f'Failed to stat .gitignore: {err}') from err
  else:
    if not stat.S_ISREG(gitignore_stat.st_mode):
      raise ZeroError(
        'Failed to read .gitignore: expected a regular file.'
      )
    has_gitignore = True
  cmd = [
    'fd',
    '--hidden',
    '--no-ignore',
    '--show-errors',
    '--type',
    'f',
    '--type',
    'l',
    '--print0',
    '--strip-cwd-prefix=always',
    '--path-separator',
    '/',
    '--exclude',
    '/.git',
    '--exclude',
    '/.jj',
  ]
  if has_gitignore:
    cmd.extend(['--ignore-file', '.gitignore'])
  if exclude_vendor_snapshots:
    cmd.extend(['--exclude', '/vendor/*/'])
  try:
    proc = subprocess.run(
      cmd,
      cwd=repo,
      capture_output=True,
      check=False,
    )
  except OSError as err:
    raise ZeroError(f'Failed to run fd: {err}') from err
  stderr_text = proc.stderr.decode('utf-8', errors='replace').strip()
  if proc.returncode != 0 or stderr_text:
    detail = stderr_text or f'exit code {proc.returncode}'
    raise ZeroError(f'Failed to run fd: {detail}')
  try:
    return sorted(
      {
        entry.decode('utf-8').removeprefix('./')
        for entry in proc.stdout.split(b'\x00')
        if entry
      }
    )
  except UnicodeDecodeError as err:
    raise ZeroError(f'Failed to run fd: {err}') from err


def is_vendor_snapshot_path(rel: str) -> bool:
  if not rel:
    return False
  parts = PurePosixPath(posixpath.normpath(rel)).parts
  return len(parts) >= 3 and parts[0] == 'vendor'


def nix_files(
  repo: Path, inventory: Sequence[str] | None = None
) -> list[str]:
  paths = (
    repo_files(repo, exclude_vendor_snapshots=True)
    if inventory is None
    else inventory
  )
  kept: list[str] = []
  for rel in paths:
    if not rel.endswith('.nix') or is_vendor_snapshot_path(rel):
      continue
    p = repo / rel
    try:
      lst = p.lstat()
      if stat.S_ISLNK(lst.st_mode):
        continue
      is_regular = stat.S_ISREG(lst.st_mode)
    except (FileNotFoundError, NotADirectoryError):
      continue
    except OSError as err:
      raise ZeroError(f'Failed to stat {rel}: {err}') from err
    if is_regular:
      kept.append(rel)
  return kept


def is_starlark_path(rel_or_name: str) -> bool:
  name = PurePosixPath(rel_or_name).name
  return name in ('BUCK', 'PACKAGE') or name.endswith(('.bzl', '.bxl'))


def is_pentagram_vendor_buck(path: Path, rel: str) -> bool:
  try:
    text = path.read_text(encoding='utf-8', errors='replace')
  except OSError as err:
    raise ZeroError(f'Failed to read {rel}: {err}') from err
  for line in text.splitlines():
    stripped = line.strip()
    if stripped and not stripped.startswith('#'):
      return stripped.startswith(
        ('load("//:rules.bzl"', "load('//:rules.bzl'")
      )
  return False


def starlark_files(
  repo: Path, inventory: Sequence[str] | None = None
) -> tuple[list[str], list[str]]:
  paths = repo_files(repo) if inventory is None else inventory
  build_bzl: set[str] = set()
  bxl: set[str] = set()
  for rel in paths:
    if not is_starlark_path(rel):
      continue
    name = PurePosixPath(rel).name
    in_vendor = is_vendor_snapshot_path(rel)
    if in_vendor and name != 'BUCK':
      continue
    p = repo / rel
    try:
      lst = p.lstat()
      if stat.S_ISLNK(lst.st_mode):
        continue
      is_regular = stat.S_ISREG(lst.st_mode)
    except (FileNotFoundError, NotADirectoryError):
      continue
    except OSError as err:
      raise ZeroError(f'Failed to stat {rel}: {err}') from err
    if not is_regular:
      continue
    if in_vendor and not is_pentagram_vendor_buck(p, rel):
      continue
    if name.endswith('.bxl'):
      bxl.add(rel)
    else:
      build_bzl.add(rel)
  return sorted(build_bzl), sorted(bxl)


def read_workspace(repo: Path) -> tuple[str, ...]:
  path = repo / 'workspace.bzl'
  try:
    data = tomllib.loads(path.read_text(encoding='utf-8'))
  except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as err:
    raise ZeroError(f'Failed to read workspace.bzl: {err}') from err
  if 'rust_members' not in data:
    return ()
  raw = data['rust_members']
  if not isinstance(raw, list):
    raise ZeroError(
      "Invalid workspace.bzl 'rust_members': "
      'expected list of relative paths.'
    )
  members: list[str] = []
  for item in raw:
    if not isinstance(item, str) or not item.strip():
      raise ZeroError(
        "Invalid workspace.bzl 'rust_members': "
        'expected list of non-empty strings.'
      )
    rel = PurePosixPath(item)
    if rel.is_absolute() or '..' in rel.parts:
      raise ZeroError(
        "Invalid workspace.bzl 'rust_members': "
        f'path must be relative without "..": {item!r}.'
      )
    members.append(item)
  return tuple(members)


def buck_uquery(repo: Path, expr: str) -> list[str]:
  try:
    proc = subprocess.run(
      ['buck2', 'uquery', expr],
      cwd=repo,
      capture_output=True,
      check=False,
    )
  except OSError as err:
    raise ZeroError(f'buck2 uquery failed: {err}') from err
  if proc.returncode != 0:
    detail = (
      proc.stderr.decode('utf-8', errors='replace').strip()
      or f'exit code {proc.returncode}'
    )
    raise ZeroError(f'buck2 uquery failed: {detail}')
  try:
    return sorted(
      {
        stripped
        for line in proc.stdout.decode('utf-8').splitlines()
        if (stripped := line.strip())
      }
    )
  except UnicodeDecodeError as err:
    raise ZeroError(f'buck2 uquery failed: {err}') from err


def resolve_boot_package_target(
  repo: Path, package: str, suffix: str
) -> str:
  raw = package.strip()
  if not raw:
    raise ZeroError('Package name must not be empty.')
  if raw.startswith(('//', 'root//')):
    norm = raw.removeprefix('root')
    pkg_part, sep, target = norm.removeprefix('//').partition(':')
    if not pkg_part or '..' in PurePosixPath(pkg_part).parts:
      raise ZeroError(f'Invalid Buck2 target: {package!r}.')
    if sep:
      if not target.strip():
        raise ZeroError(f'Invalid Buck2 target: {package!r}.')
      return norm
    if norm.endswith('...'):
      return norm
    return f'{norm}:{suffix}'
  members = read_workspace(repo)
  if raw in members:
    return f'//{raw}:{suffix}'
  if raw.startswith('boot_'):
    candidate = f'boot/{raw.removeprefix("boot_")}'
    if candidate in members:
      return f'//{candidate}:{suffix}'
  candidate = f'boot/{raw}'
  if candidate in members:
    return f'//{candidate}:{suffix}'
  raise ZeroError(
    f'Unknown package {package!r}. Expected one of: {", ".join(members)}.'
  )


def parse_non_test_sibling_stem(name: str) -> str | None:
  parts = name.split('.')
  if len(parts) != 2:
    return None
  stem, ext = parts
  if (
    not stem or not ext or 'test' in stem.lower() or 'test' in ext.lower()
  ):
    return None
  return stem


def parse_dot_test_companion_stem(
  name: str, *, ext: str | None = None
) -> str | None:
  parts = name.split('.')
  if len(parts) != 3:
    return None
  stem, marker, found_ext = parts
  if (
    marker != 'test'
    or not stem
    or not found_ext
    or 'test' in stem.lower()
    or 'test' in found_ext.lower()
  ):
    return None
  if ext is not None and found_ext != ext:
    return None
  return stem


def parse_test_companion_stem(name: str) -> str | None:
  dot_stem = parse_dot_test_companion_stem(name)
  if dot_stem is not None:
    return dot_stem
  parts = name.split('.')
  if len(parts) != 2:
    return None
  base, ext = parts
  if not base.endswith('_test') or not ext or 'test' in ext.lower():
    return None
  stem = base[:-5]
  return stem if stem and 'test' not in stem.lower() else None


def py_fmt_cmd(*, check: bool = True) -> tuple[str, ...]:
  return ('ruff', 'format', *(['--check'] if check else []))


def dprint_cmd(*, check: bool = True) -> tuple[str, ...]:
  return ('dprint', 'check' if check else 'fmt')


def nix_fmt_cmd(
  nix_paths: Sequence[str], *, check: bool = True
) -> tuple[str, ...]:
  return ('nixfmt', *(['--check'] if check else []), '--', *nix_paths)


def buildifier_cmd(
  paths: Sequence[str], *, check: bool = True, type_bzl: bool = False
) -> tuple[str, ...]:
  return (
    'buildifier',
    '-mode=check' if check else '-mode=fix',
    *(['-type=bzl'] if type_bzl else []),
    '--',
    *paths,
  )


def buck_fmt_check_cmd() -> tuple[str, ...]:
  return ('buck2', 'bxl', '-m', 'debug', 'buck//format.bxl:check')


def buck_fmt_diff_cmd() -> tuple[str, ...]:
  return ('buck2', 'bxl', '-m', 'debug', 'buck//format.bxl:diff')


def apply_buck_fmt_diffs(repo: Path, *, runner: Runner = run_cmd) -> bool:
  try:
    proc = subprocess.run(
      list(buck_fmt_diff_cmd()),
      cwd=repo,
      capture_output=True,
      check=False,
    )
  except OSError as err:
    raise ZeroError(f'buck-fmt diff failed: {err}') from err
  if proc.returncode != 0:
    detail = (
      proc.stderr.decode('utf-8', errors='replace').strip()
      or f'exit code {proc.returncode}'
    )
    raise ZeroError(f'buck-fmt diff failed: {detail}')
  try:
    raw_paths = [
      stripped
      for line in proc.stdout.decode('utf-8').splitlines()
      if (stripped := line.strip())
    ]
  except UnicodeDecodeError as err:
    raise ZeroError(f'buck-fmt diff failed: {err}') from err
  seen: set[Path] = set()
  applied = 0
  try:
    for diff_path in raw_paths:
      p = repo / diff_path
      try:
        resolved = p.resolve()
      except OSError as err:
        raise ZeroError(f'Failed to resolve {diff_path}: {err}') from err
      if resolved in seen:
        continue
      seen.add(resolved)
      try:
        if not p.is_file() or p.stat().st_size == 0:
          continue
      except OSError as err:
        raise ZeroError(f'Failed to stat {diff_path}: {err}') from err
      if runner(['git', 'apply', '--', diff_path], repo) != 0:
        return False
      applied += 1
  finally:
    if applied > 0:
      print(f'Applied format diffs to {applied} package(s).', flush=True)
  return True


def py_lint_cmd(*, fix: bool = False) -> tuple[str, ...]:
  return ('ruff', 'check', *(['--fix'] if fix else []))


def buck_lint_cmd(target: str | None = None) -> tuple[str, ...]:
  extra: tuple[str, ...] = ()
  if target:
    resolved = f'root{target}' if target.startswith('//') else target
    extra = ('--', '--target', resolved)
  return ('buck2', 'bxl', '-m', 'debug', 'buck//clippy.bxl:check', *extra)


def ty_check_cmd(python_prefix: str | None = None) -> tuple[str, ...]:
  prefix = sys.prefix if python_prefix is None else python_prefix
  return ('ty', 'check', '--python', prefix, '--error-on-warning')


def count_pytest_tests(repo: Path, suite_dir: str) -> int:
  root = repo / suite_dir
  if not root.is_dir():
    return 0
  count = 0
  for path in sorted(root.rglob('*_test.py')):
    if not path.is_file():
      continue
    try:
      text = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as err:
      rel = path.relative_to(repo).as_posix()
      raise ZeroError(f'Failed to read {rel}: {err}') from err
    count += len(_TEST_DEF_RE.findall(text))
  return count


def pytest_cmd(
  suite: str,
  *,
  keyword: str | None = None,
  marker: str | None = None,
  targets: Sequence[str] = (),
  parallel: bool | None = None,
  test_count: int | None = None,
) -> tuple[str, ...]:
  suite_dir = PYTEST_SUITE_DIRS[suite]
  filtered = bool(keyword or marker or targets)
  if parallel is not None:
    use_parallel = parallel
  elif filtered:
    use_parallel = False
  elif test_count is not None:
    use_parallel = test_count >= PYTEST_PARALLEL_THRESHOLD
  else:
    use_parallel = True
  return (
    'pytest',
    *(['-p', 'xdist', '-n', 'auto'] if use_parallel else []),
    *(['-k', keyword] if keyword else []),
    *(['-m', marker] if marker else []),
    *(targets or (suite_dir,)),
  )


def btest_cmd(
  target: str = '//boot/...',
  test_name: str | None = None,
  *,
  release: bool = False,
  nocapture: bool = False,
  exact: bool = False,
) -> tuple[str, ...]:
  mode = 'release' if release else 'debug'
  test_args: list[str] = []
  if test_name:
    test_args.append(f'--test-arg={test_name}')
  if exact:
    test_args.append('--test-arg=--exact')
  if nocapture:
    test_args.append('--test-arg=--nocapture')
  return (
    'buck2',
    'test',
    '-m',
    mode,
    target,
    *(['--', *test_args] if test_args else []),
  )


def core_test_cmd(
  path: str = 'core', *, release: bool = False
) -> tuple[str, ...]:
  mode = 'release' if release else 'debug'
  return (
    'buck2',
    'run',
    '-m',
    mode,
    '//boot/shell:boot_shell',
    '--',
    'test',
    path,
  )


def boot_shell_build_cmd(
  *, release: bool = False, show_output: bool = False
) -> tuple[str, ...]:
  mode = 'release' if release else 'debug'
  return (
    'buck2',
    'build',
    '-m',
    mode,
    *(['--show-output'] if show_output else []),
    '//boot/shell:boot_shell',
  )


def resolve_boot_shell_bin(repo: Path, *, release: bool = False) -> Path:
  try:
    proc = subprocess.run(
      list(boot_shell_build_cmd(release=release, show_output=True)),
      cwd=repo,
      capture_output=True,
      check=False,
    )
  except OSError as err:
    raise ZeroError(f'Failed to build boot_shell: {err}') from err
  if proc.returncode != 0:
    detail = (
      proc.stderr.decode('utf-8', errors='replace').strip()
      or f'exit code {proc.returncode}'
    )
    raise ZeroError(f'Failed to build boot_shell: {detail}')
  try:
    stdout = proc.stdout.decode('utf-8')
  except UnicodeDecodeError as err:
    raise ZeroError(f'Failed to build boot_shell: {err}') from err
  for line in stdout.splitlines():
    parts = line.strip().split(None, 1)
    if len(parts) == 2 and parts[0].endswith('//boot/shell:boot_shell'):
      out_path = Path(parts[1])
      return out_path if out_path.is_absolute() else repo / out_path
  raise ZeroError(
    'Failed to resolve boot_shell output path from buck2 build.'
  )
