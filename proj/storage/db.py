from __future__ import annotations

import sqlite3
import tempfile
import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from proj.storage.schema import configure_connection, init_schema

SQLITE_INT64_MIN = -(1 << 63)
SQLITE_INT64_MAX = (1 << 63) - 1


class ProjectError(Exception):
  """Domain, validation, or storage error in the project system."""


@dataclass(frozen=True, slots=True)
class ArchiveResult:
  archive_path: Path
  archive_dir: Path | None


@dataclass(frozen=True, slots=True)
class CreateProjectResult:
  path: Path
  archive_path: Path | None
  archive_dir: Path | None


def parse_project_name(raw: str) -> str:
  if not raw:
    raise ProjectError('Project name must not be empty')
  if len(raw) > 200:
    raise ProjectError(
      f'Project name exceeds limit of 200 characters (got {len(raw)})'
    )
  if not raw.isprintable():
    raise ProjectError('Project name must contain only printable text')
  if '/' in raw or '\\' in raw:
    raise ProjectError('Project name must not contain path separators')
  if (
    raw.startswith('.')
    or raw in ('.', '..', 'archive')
    or raw.endswith('.sqlite3')
  ):
    raise ProjectError(f'Invalid project name: {raw!r}')
  return raw


def _connect_file(
  path: Path, *, readonly: bool = False
) -> sqlite3.Connection:
  if readonly:
    return sqlite3.connect(f'file:{quote(str(path))}?mode=ro', uri=True)
  return sqlite3.connect(path)


def _project_path(root: Path, name: str) -> Path:
  return root / '.tmp' / f'{parse_project_name(name)}.sqlite3'


def _project_dir(root: Path, name: str) -> Path:
  return root / '.tmp' / parse_project_name(name)


def _path_taken(path: Path) -> bool:
  return path.exists() or path.is_symlink()


def _validate_real_dir(path: Path) -> None:
  if path.is_symlink() or (path.exists() and not path.is_dir()):
    raise ProjectError(
      f'Project directory path is not a regular directory: {path}'
    )


def _ensure_real_dir(path: Path) -> None:
  _validate_real_dir(path)
  path.mkdir(parents=True, exist_ok=True)


def _has_charter_table(path: Path) -> bool:
  try:
    conn = _connect_file(path, readonly=True)
  except sqlite3.Error as exc:
    raise ProjectError(f'Cannot open SQLite file {path}: {exc}') from exc
  try:
    return (
      conn.execute(
        'SELECT 1 FROM sqlite_master '
        "WHERE type = 'table' AND name = 'charter'"
      ).fetchone()
      is not None
    )
  except sqlite3.Error as exc:
    raise ProjectError(f'Cannot read SQLite file {path}: {exc}') from exc
  finally:
    conn.close()


def _require_existing_project_file(path: Path) -> None:
  if not _path_taken(path):
    raise ProjectError(f'Project database does not exist: {path}')
  if path.is_symlink() or not path.is_file():
    raise ProjectError(f'Project path is not a regular file: {path}')


def _verify_project_conn(conn: sqlite3.Connection, path: Path) -> None:
  has_charter = conn.execute(
    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'charter'"
  ).fetchone()
  if has_charter is None:
    raise ProjectError(f'Not a project database: {path}')
  row = conn.execute('SELECT 1 FROM charter WHERE id = 1').fetchone()
  if row is None:
    raise ProjectError(f'Missing charter row in project database: {path}')


def init_charter(
  conn: sqlite3.Connection,
  *,
  details: str | None = None,
  reading_json: str = '[]',
  ref_json: str = '[]',
  now: int | None = None,
) -> None:
  ts = int(time.time()) if now is None else now
  with conn:
    conn.execute(
      'INSERT INTO charter '
      '(id, details, reading, ref, created_at, updated_at) '
      'VALUES (1, ?, ?, ?, ?, ?)',
      (details, reading_json, ref_json, ts, ts),
    )


@contextmanager
def write_tx(conn: sqlite3.Connection) -> Generator[None]:
  """Run a write transaction under SQLite BEGIN IMMEDIATE locking."""
  if conn.in_transaction:
    yield
    return
  conn.execute('BEGIN IMMEDIATE')
  try:
    yield
  except BaseException:
    conn.rollback()
    raise
  else:
    conn.commit()


@contextmanager
def open_project(
  root: Path, name: str, *, readonly: bool = False
) -> Generator[sqlite3.Connection]:
  path = _project_path(root, name)
  _require_existing_project_file(path)
  conn: sqlite3.Connection | None = None
  try:
    conn = configure_connection(_connect_file(path, readonly=readonly))
    _verify_project_conn(conn, path)
    if not readonly:
      _ensure_real_dir(_project_dir(root, name))
  except sqlite3.Error as exc:
    if conn is not None:
      conn.close()
    raise ProjectError(f'Invalid project database {path}: {exc}') from exc
  except BaseException:
    if conn is not None:
      conn.close()
    raise
  try:
    yield conn
  finally:
    conn.close()


def archive_project_db(
  root: Path, name: str, *, now: int | None = None
) -> ArchiveResult:
  path = _project_path(root, name)
  _require_existing_project_file(path)
  if not _has_charter_table(path):
    raise ProjectError(
      f'Refusing to archive non-project SQLite database: {path}'
    )
  proj_dir = _project_dir(root, name)
  _validate_real_dir(proj_dir)
  ts = int(time.time()) if now is None else now
  arch = root / '.tmp' / 'archive'
  try:
    _ensure_real_dir(arch)
  except OSError as err:
    raise ProjectError(
      f'Failed to prepare archive directory {arch}: {err}'
    ) from err
  stem = f'{name}-{ts}'
  n = 1
  while _path_taken(arch / f'{stem}.sqlite3') or _path_taken(arch / stem):
    stem = f'{name}-{ts}-{n}'
    n += 1
  dest = arch / f'{stem}.sqlite3'
  dir_dest = arch / stem
  archived_dir: Path | None = None
  try:
    path.replace(dest)
  except OSError as err:
    raise ProjectError(
      f'Failed to archive project database {path} to {dest}: {err}'
    ) from err
  if proj_dir.exists():
    try:
      proj_dir.replace(dir_dest)
      archived_dir = dir_dest
    except OSError as move_err:
      try:
        dest.replace(path)
      except OSError as rb_err:
        raise ProjectError(
          f'Partial archive state: moved database to {dest} but failed to '
          f'archive directory {proj_dir} ({move_err}) and failed to roll '
          f'back {dest} to {path} ({rb_err})'
        ) from rb_err
      raise ProjectError(
        f'Failed to archive project directory {proj_dir} to {dir_dest} '
        f'(rolled back database move): {move_err}'
      ) from move_err
  return ArchiveResult(archive_path=dest, archive_dir=archived_dir)


def create_project_db(
  root: Path,
  *,
  name: str,
  details: str | None = None,
  reading_json: str = '[]',
  ref_json: str = '[]',
  replace: bool = False,
  now: int | None = None,
) -> CreateProjectResult:
  path = _project_path(root, name)
  proj_dir = _project_dir(root, name)
  replacing = False
  if _path_taken(path):
    if path.is_symlink() or not path.is_file():
      raise ProjectError(f'Project path is not a regular file: {path}')
    if not _has_charter_table(path):
      raise ProjectError(
        f'Refusing to overwrite non-project SQLite database: {path}'
      )
    if not replace:
      raise ProjectError(f'Project already exists: {path}')
    _validate_real_dir(proj_dir)
    replacing = True
  else:
    _validate_real_dir(proj_dir)
  tmp_path: Path | None = None
  archived: ArchiveResult | None = None
  try:
    try:
      path.parent.mkdir(parents=True, exist_ok=True)
      with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=f'.{name}.', suffix='.tmp', delete=False
      ) as tmp:
        tmp_path = Path(tmp.name)
      conn = configure_connection(_connect_file(tmp_path))
      try:
        init_schema(conn)
        init_charter(
          conn,
          details=details,
          reading_json=reading_json,
          ref_json=ref_json,
          now=now,
        )
      finally:
        conn.close()
    except (OSError, sqlite3.Error) as exc:
      raise ProjectError(
        f'Failed to initialize project database {path}: {exc}'
      ) from exc
    if replacing:
      try:
        archived = archive_project_db(root, name, now=now)
      except (OSError, sqlite3.Error) as exc:
        raise ProjectError(
          f'Failed to archive existing project {name}: {exc}'
        ) from exc
    created_dir = False
    try:
      existed = _path_taken(proj_dir)
      _ensure_real_dir(proj_dir)
      created_dir = not existed
      tmp_path.replace(path)
    except BaseException as install_err:
      rmdir_err: OSError | None = None
      if created_dir:
        try:
          proj_dir.rmdir()
        except OSError as err:
          rmdir_err = err
      if archived is not None:
        rb_errors: list[str] = []
        if rmdir_err is not None:
          rb_errors.append(
            f'failed to remove created directory {proj_dir} ({rmdir_err})'
          )
        if _path_taken(path):
          rb_errors.append(
            f'cannot restore {archived.archive_path} because {path} exists'
          )
        else:
          try:
            archived.archive_path.replace(path)
          except OSError as rb_err:
            rb_errors.append(
              f'failed to restore {archived.archive_path} to '
              f'{path} ({rb_err})'
            )
        if archived.archive_dir is not None:
          if _path_taken(proj_dir):
            rb_errors.append(
              f'cannot restore {archived.archive_dir} because '
              f'{proj_dir} exists'
            )
          else:
            try:
              archived.archive_dir.replace(proj_dir)
            except OSError as rb_err:
              rb_errors.append(
                f'failed to restore {archived.archive_dir} to '
                f'{proj_dir} ({rb_err})'
              )
        if rb_errors:
          arch_desc = str(archived.archive_path)
          if archived.archive_dir is not None:
            arch_desc = f'{arch_desc} and {archived.archive_dir}'
          raise ProjectError(
            f'Failed to install replacement project {path} '
            f'({install_err}); partial archive state at {arch_desc}: '
            + '; '.join(rb_errors)
          ) from install_err
        if isinstance(install_err, (ProjectError, OSError, sqlite3.Error)):
          raise ProjectError(
            f'Failed to install replacement project {path} '
            f'(rolled back previous archive): {install_err}'
          ) from install_err
        raise
      if rmdir_err is not None and isinstance(
        install_err, (ProjectError, OSError, sqlite3.Error)
      ):
        raise ProjectError(
          f'Failed to install project database {path} ({install_err}); '
          f'failed to remove created directory {proj_dir} ({rmdir_err})'
        ) from install_err
      if isinstance(install_err, (OSError, sqlite3.Error)):
        raise ProjectError(
          f'Failed to install project database {path}: {install_err}'
        ) from install_err
      raise
  except BaseException:
    if tmp_path is not None:
      tmp_path.unlink(missing_ok=True)
    raise
  return CreateProjectResult(
    path=path,
    archive_path=archived.archive_path if archived is not None else None,
    archive_dir=archived.archive_dir if archived is not None else None,
  )


def open_project_dbs(
  root: Path,
) -> Iterator[tuple[str, sqlite3.Connection]]:
  tmp_dir = root / '.tmp'
  if not tmp_dir.is_dir():
    return
  for path in sorted(tmp_dir.iterdir(), key=lambda entry: entry.name):
    if (
      path.name.startswith('.')
      or path.is_symlink()
      or not (path.is_file() and path.name.endswith('.sqlite3'))
    ):
      continue
    conn: sqlite3.Connection | None = None
    try:
      conn = configure_connection(_connect_file(path, readonly=True))
    except sqlite3.Error as exc:
      raise ProjectError(f'Cannot open SQLite file {path}: {exc}') from exc
    try:
      has_charter = conn.execute(
        'SELECT 1 FROM sqlite_master '
        "WHERE type = 'table' AND name = 'charter'"
      ).fetchone()
      if has_charter is None:
        conn.close()
        continue
      name = parse_project_name(path.stem)
      _verify_project_conn(conn, path)
    except sqlite3.Error as exc:
      conn.close()
      raise ProjectError(f'Cannot read SQLite file {path}: {exc}') from exc
    except BaseException:
      conn.close()
      raise
    try:
      yield name, conn
    finally:
      conn.close()
