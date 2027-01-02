from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from proj.storage import (
  ArchiveResult,
  CreateProjectResult,
  ProjectError,
  archive_project_db,
  create_project_db,
  load_task_kinds,
  open_project,
  open_project_dbs,
  parse_project_name,
  write_tx,
)
from proj.storage.tst import ram_tempdir


@pytest.fixture
def shm_root() -> Iterator[Path]:
  with ram_tempdir(prefix='proj-db-test-') as root:
    yield root


def _write_foreign_sqlite(path: Path) -> None:
  path.parent.mkdir(parents=True, exist_ok=True)
  conn = sqlite3.connect(path)
  try:
    conn.execute('CREATE TABLE plain (id INTEGER PRIMARY KEY)')
    conn.commit()
  finally:
    conn.close()


@pytest.mark.parametrize(
  ('bad', 'expected_msg'),
  [
    ('', 'Project name must not be empty'),
    (
      'x' * 201,
      'Project name exceeds limit of 200 characters (got 201)',
    ),
    ('bad\nname', 'Project name must contain only printable text'),
    ('a/b', 'Project name must not contain path separators'),
    ('a\\b', 'Project name must not contain path separators'),
    ('.', "Invalid project name: '.'"),
    ('..', "Invalid project name: '..'"),
    ('.hidden', "Invalid project name: '.hidden'"),
    ('.proj', "Invalid project name: '.proj'"),
    ('archive', "Invalid project name: 'archive'"),
    ('demo.sqlite3', "Invalid project name: 'demo.sqlite3'"),
  ],
)
def test_parse_project_name_rejects_invalid(
  bad: str, expected_msg: str
) -> None:
  with pytest.raises(ProjectError) as err:
    parse_project_name(bad)
  assert str(err.value) == expected_msg


def test_create_project_db_and_discovery_filters_non_projects(
  shm_root: Path,
) -> None:
  repo = shm_root / 'repo'
  res = create_project_db(
    repo, name='alpha', details='Alpha charter', now=100
  )
  assert res == CreateProjectResult(
    path=repo / '.tmp' / 'alpha.sqlite3',
    archive_path=None,
    archive_dir=None,
  )
  assert (repo / '.tmp' / 'alpha').is_dir()

  load_task_kinds(repo)
  _write_foreign_sqlite(repo / '.tmp' / 'other.sqlite3')
  outside = shm_root / 'outside.sqlite3'
  outside.write_bytes(res.path.read_bytes())
  (repo / '.tmp' / 'link.sqlite3').symlink_to(outside)

  create_project_db(repo, name='beta', now=200)
  discovered = [
    (
      name,
      conn.execute('SELECT details FROM charter WHERE id = 1').fetchone()[
        'details'
      ],
    )
    for name, conn in open_project_dbs(repo)
  ]
  assert discovered == [('alpha', 'Alpha charter'), ('beta', None)]


def test_write_tx_commits_and_rolls_back(shm_root: Path) -> None:
  create_project_db(shm_root, name='alpha', details='Initial', now=100)
  with open_project(shm_root, 'alpha') as conn:
    with write_tx(conn):
      conn.execute(
        'UPDATE charter SET details = ?, updated_at = 110 WHERE id = 1',
        ('Updated',),
      )
    with pytest.raises(RuntimeError), write_tx(conn):
      conn.execute(
        'UPDATE charter SET details = ?, updated_at = 120 WHERE id = 1',
        ('Rolled back',),
      )
      raise RuntimeError('boom')

  with open_project(shm_root, 'alpha', readonly=True) as conn:
    row = conn.execute(
      'SELECT details, updated_at FROM charter WHERE id = 1'
    ).fetchone()
    assert (row['details'], row['updated_at']) == ('Updated', 110)


def test_create_replace_and_archive_collision_suffixes(
  shm_root: Path,
) -> None:
  create_project_db(shm_root, name='demo', details='v1', now=100)
  note = shm_root / '.tmp' / 'demo' / 'note.txt'
  note.write_text('keep me', encoding='utf-8')

  with pytest.raises(ProjectError) as exists_err:
    create_project_db(shm_root, name='demo', details='v2', now=100)
  assert str(exists_err.value) == (
    f'Project already exists: {shm_root / ".tmp" / "demo.sqlite3"}'
  )

  replaced = create_project_db(
    shm_root, name='demo', details='v2', replace=True, now=100
  )
  assert replaced == CreateProjectResult(
    path=shm_root / '.tmp' / 'demo.sqlite3',
    archive_path=shm_root / '.tmp' / 'archive' / 'demo-100.sqlite3',
    archive_dir=shm_root / '.tmp' / 'archive' / 'demo-100',
  )
  assert replaced.archive_dir is not None
  assert (replaced.archive_dir / 'note.txt').read_text(
    encoding='utf-8'
  ) == 'keep me'
  assert not note.exists()

  arch2 = archive_project_db(shm_root, 'demo', now=100)
  assert arch2 == ArchiveResult(
    archive_path=shm_root / '.tmp' / 'archive' / 'demo-100-1.sqlite3',
    archive_dir=shm_root / '.tmp' / 'archive' / 'demo-100-1',
  )
  assert not (shm_root / '.tmp' / 'demo.sqlite3').exists()


def test_refuses_non_project_sqlite_on_open_archive_replace(
  shm_root: Path,
) -> None:
  foreign = shm_root / '.tmp' / 'foreign.sqlite3'
  _write_foreign_sqlite(foreign)

  with pytest.raises(ProjectError) as open_err:
    with open_project(shm_root, 'foreign'):
      pass
  assert str(open_err.value) == f'Not a project database: {foreign}'

  with pytest.raises(ProjectError) as arch_err:
    archive_project_db(shm_root, 'foreign')
  assert str(arch_err.value) == (
    f'Refusing to archive non-project SQLite database: {foreign}'
  )

  with pytest.raises(ProjectError) as rep_err:
    create_project_db(shm_root, name='foreign', replace=True)
  assert str(rep_err.value) == (
    f'Refusing to overwrite non-project SQLite database: {foreign}'
  )


def test_rejects_symlink_project_file_and_dir_in_colocated_container(
  shm_root: Path,
) -> None:
  repo = shm_root / 'repo'
  outside = shm_root / 'outside'
  outside.mkdir()
  outside_db = outside / 'real.sqlite3'
  outside_dir = outside / 'real_dir'
  outside_dir.mkdir()

  create_project_db(repo, name='seed', now=10)
  outside_db.write_bytes((repo / '.tmp' / 'seed.sqlite3').read_bytes())

  sym_db = repo / '.tmp' / 'symdb.sqlite3'
  sym_db.symlink_to(outside_db)
  with pytest.raises(ProjectError) as open_err:
    with open_project(repo, 'symdb'):
      pass
  assert (
    str(open_err.value) == f'Project path is not a regular file: {sym_db}'
  )
  with pytest.raises(ProjectError) as arch_err:
    archive_project_db(repo, 'symdb')
  assert (
    str(arch_err.value) == f'Project path is not a regular file: {sym_db}'
  )
  with pytest.raises(ProjectError) as rep_err:
    create_project_db(repo, name='symdb', replace=True)
  assert (
    str(rep_err.value) == f'Project path is not a regular file: {sym_db}'
  )

  sym_dir = repo / '.tmp' / 'symdir'
  sym_dir.symlink_to(outside_dir)
  with pytest.raises(ProjectError) as dir_err:
    create_project_db(repo, name='symdir')
  assert str(dir_err.value) == (
    f'Project directory path is not a regular directory: {sym_dir}'
  )


def test_archive_project_db_rolls_back_db_when_dir_move_fails(
  shm_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  create_project_db(shm_root, name='demo', details='v1', now=100)
  proj_dir = shm_root / '.tmp' / 'demo'
  note = proj_dir / 'note.txt'
  note.write_text('keep', encoding='utf-8')
  real_replace = Path.replace

  def fail_dir_move(self: Path, target: Path) -> Path:
    if self == proj_dir:
      raise OSError('disk busy')
    return real_replace(self, target)

  monkeypatch.setattr(Path, 'replace', fail_dir_move)
  with pytest.raises(ProjectError) as err:
    archive_project_db(shm_root, 'demo', now=100)

  dir_dest = shm_root / '.tmp' / 'archive' / 'demo-100'
  assert str(err.value) == (
    f'Failed to archive project directory {proj_dir} to {dir_dest} '
    '(rolled back database move): disk busy'
  )
  assert (shm_root / '.tmp' / 'demo.sqlite3').is_file()
  assert note.read_text(encoding='utf-8') == 'keep'
  assert not (shm_root / '.tmp' / 'archive' / 'demo-100.sqlite3').exists()


def test_archive_project_db_reports_partial_state_when_rollback_fails(
  shm_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  create_project_db(shm_root, name='demo', details='v1', now=100)
  proj_db = shm_root / '.tmp' / 'demo.sqlite3'
  proj_dir = shm_root / '.tmp' / 'demo'
  dest = shm_root / '.tmp' / 'archive' / 'demo-100.sqlite3'
  real_replace = Path.replace

  def fail_dir_and_rollback(self: Path, target: Path) -> Path:
    if self == proj_dir:
      raise OSError('dir move failed')
    if self == dest and target == proj_db:
      raise OSError('rollback failed')
    return real_replace(self, target)

  monkeypatch.setattr(Path, 'replace', fail_dir_and_rollback)
  with pytest.raises(ProjectError) as err:
    archive_project_db(shm_root, 'demo', now=100)

  assert str(err.value) == (
    f'Partial archive state: moved database to {dest} but failed to '
    f'archive directory {proj_dir} (dir move failed) and failed to roll '
    f'back {dest} to {proj_db} (rollback failed)'
  )


def test_create_replace_rolls_back_archive_on_install_failure(
  shm_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  create_project_db(shm_root, name='demo', details='original', now=100)
  proj_db = shm_root / '.tmp' / 'demo.sqlite3'
  note = shm_root / '.tmp' / 'demo' / 'note.txt'
  note.write_text('preserved', encoding='utf-8')
  real_replace = Path.replace

  def fail_install(self: Path, target: Path) -> Path:
    if self.name.startswith('.demo.') and target == proj_db:
      raise OSError('install denied')
    return real_replace(self, target)

  monkeypatch.setattr(Path, 'replace', fail_install)
  with pytest.raises(ProjectError) as err:
    create_project_db(
      shm_root, name='demo', details='new', replace=True, now=200
    )

  assert str(err.value) == (
    f'Failed to install replacement project {proj_db} '
    '(rolled back previous archive): install denied'
  )
  assert note.read_text(encoding='utf-8') == 'preserved'
  with open_project(shm_root, 'demo', readonly=True) as conn:
    assert (
      conn.execute('SELECT details FROM charter WHERE id = 1').fetchone()[
        'details'
      ]
      == 'original'
    )
  leftover_tmps = list((shm_root / '.tmp').glob('.demo.*.tmp'))
  assert leftover_tmps == []
