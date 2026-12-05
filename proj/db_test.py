from __future__ import annotations

import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from proj.db import (
  DEFAULT_TASK_KINDS,
  SCHEMA_VERSION,
  ProjectError,
  archive_project_db,
  connect_memory,
  create_project_db,
  ensure_project_dirs,
  init_project,
  is_substantive,
  iter_project_dbs,
  open_project,
  parse_project_name,
  require_substantive,
)


@pytest.fixture
def shm_root() -> Iterator[Path]:
  d = Path(tempfile.mkdtemp(prefix='proj-db-test-', dir='/dev/shm'))
  try:
    yield d
  finally:
    shutil.rmtree(d, ignore_errors=True)


def test_text_and_name_validation() -> None:
  assert is_substantive('  x  ') is True
  assert is_substantive(' \t\n ') is False
  assert require_substantive(' ok ', 'f') == ' ok '
  with pytest.raises(ProjectError):
    require_substantive('   ', 'field')

  assert parse_project_name('alpha-1') == 'alpha-1'
  assert parse_project_name('my project') == 'my project'
  assert parse_project_name('x' * 200) == 'x' * 200

  bad = [
    '',
    'x' * 201,
    'bad\nname',
    'a/b',
    'a\\b',
    'a\x00b',
    '.',
    '..',
    'archive',
    'demo.sqlite3',
  ]
  for name in bad:
    with pytest.raises(ProjectError):
      parse_project_name(name)


def test_memory_db_schema_and_init() -> None:
  conn = connect_memory()
  try:
    assert (
      conn.execute('PRAGMA user_version').fetchone()[0] == SCHEMA_VERSION
    )
    assert conn.execute('PRAGMA foreign_keys').fetchone()[0] == 1
    init_project(conn, name='demo', objective='Build core', now=100)
    row = conn.execute('SELECT * FROM project WHERE id = 1').fetchone()
    assert dict(row) == {
      'id': 1,
      'name': 'demo',
      'objective': 'Build core',
      'scope': '',
      'non_goals': '',
      'constraints_text': '',
      'acceptance': '',
      'summary': '',
      'next_action': '',
      'created_at': 100,
      'updated_at': 100,
    }
    with pytest.raises(ProjectError):
      init_project(conn, name='bad', objective='   ', now=100)

    kinds = [
      (r['name'], r['summary'], r['requires_strategy'])
      for r in conn.execute(
        'SELECT name, summary, requires_strategy FROM task_kind '
        'ORDER BY name ASC'
      )
    ]
    assert kinds == sorted(DEFAULT_TASK_KINDS, key=lambda item: item[0])

    conn.execute(
      'INSERT INTO task (kind, title, status, created_at, updated_at) '
      "VALUES ('build', 'T1', 'pending', 100, 100)"
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute("DELETE FROM task_kind WHERE name = 'build'")
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        "UPDATE task_kind SET name = 'build2' WHERE name = 'build'"
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO task_dependency (task_id, dependency_id) '
        'VALUES (1, 1)'
      )
    tables = {
      r[0]
      for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
      )
    }
    assert len(tables) == 14
    assert 'ref' in tables and 'reading' not in tables
    conn.execute(
      'INSERT INTO stage '
      '(name, outcome, position, created_at, updated_at) '
      "VALUES ('s1', 'Done', 1, 100, 100)"
    )
    conn.execute(
      'INSERT INTO ref '
      '(path, scope, description, required_reading, position) '
      "VALUES ('sys.md', '', 'Core guide', 1, 1)"
    )
    conn.execute(
      'INSERT INTO ref (path, scope, position) '
      "VALUES ('sys.md', 'L1-5', 2)"
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO ref (path, scope, position) '
        "VALUES ('sys.md', 'L1-5', 3)"
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO ref (path, scope, required_reading, position) '
        "VALUES ('bad.md', '', 2, 3)"
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO ref (stage_id, task_id, path, scope, position) '
        "VALUES (1, 1, 'a.md', '', 1)"
      )
  finally:
    conn.close()


def test_filesystem_lifecycle_and_guards(shm_root: Path) -> None:
  db_path = create_project_db(
    shm_root, name='alpha', objective='Ship alpha', scope='Core', now=100
  )
  proj_dir = shm_root / '.tmp' / 'alpha'
  assert db_path == shm_root / '.tmp' / 'alpha.sqlite3'
  assert db_path.is_file()
  assert proj_dir.is_dir() and not proj_dir.is_symlink()

  shutil.rmtree(proj_dir)
  with open_project(shm_root, 'alpha', readonly=True) as conn:
    row = conn.execute('SELECT name, objective FROM project').fetchone()
    assert (row['name'], row['objective']) == ('alpha', 'Ship alpha')
    assert not proj_dir.exists()
    with pytest.raises(sqlite3.OperationalError):
      conn.execute("UPDATE project SET summary = 'x'")

  with open_project(shm_root, 'alpha') as conn:
    assert proj_dir.is_dir()
    with conn:
      conn.execute(
        'INSERT INTO stage '
        '(name, outcome, position, created_at, updated_at) '
        "VALUES ('s1', 'Done', 1, 100, 100)"
      )
  stage_dir = proj_dir / 'stage-1'
  assert stage_dir.is_dir() and not stage_dir.is_symlink()
  (stage_dir / 'notes.md').write_text('keep\n', encoding='utf-8')

  with pytest.raises(RuntimeError, match='boom'):
    with open_project(shm_root, 'alpha') as conn:
      with conn:
        conn.execute(
          'INSERT INTO stage '
          '(name, outcome, position, created_at, updated_at) '
          "VALUES ('s2', 'Done', 2, 100, 100)"
        )
      raise RuntimeError('boom')
  assert not (proj_dir / 'stage-2').exists()

  db_path2 = create_project_db(
    shm_root, name='alpha', objective='Ship alpha v2', now=200
  )
  assert db_path2 == db_path
  arch = shm_root / '.tmp' / 'archive'
  assert (arch / 'alpha-200.sqlite3').is_file()
  assert (arch / 'alpha-200' / 'stage-1' / 'notes.md').read_text(
    encoding='utf-8'
  ) == 'keep\n'
  assert proj_dir.is_dir() and not (proj_dir / 'stage-1').exists()

  with open_project(shm_root, 'alpha') as conn:
    assert (
      conn.execute('SELECT objective FROM project').fetchone()[0]
      == 'Ship alpha v2'
    )

  # Archive collision checks both .sqlite3 and directory stems.
  (arch / 'alpha-300').mkdir()
  dest_col = archive_project_db(shm_root, 'alpha', now=300)
  assert dest_col == arch / 'alpha-300-1.sqlite3'
  assert (arch / 'alpha-300-1').is_dir()
  assert not db_path.exists() and not proj_dir.exists()

  create_project_db(
    shm_root, name='alpha', objective='Ship alpha v3', now=200
  )
  dest1 = archive_project_db(shm_root, 'alpha', now=200)
  assert dest1 == arch / 'alpha-200-1.sqlite3'
  assert (arch / 'alpha-200-1').is_dir()
  with pytest.raises(ProjectError):
    open_project(shm_root, 'alpha').__enter__()
  with pytest.raises(ProjectError):
    archive_project_db(shm_root, 'alpha', now=200)


def test_project_dir_guards_and_memory_dirs(shm_root: Path) -> None:
  tmp = shm_root / '.tmp'
  tmp.mkdir(parents=True)
  outside = shm_root / 'outside'
  outside.mkdir()

  # Non-directory file or symlink blocks create_project_db before writing.
  (tmp / 'fileproj').write_text('not a dir', encoding='utf-8')
  with pytest.raises(ProjectError, match='not a regular directory'):
    create_project_db(shm_root, name='fileproj', objective='Fail', now=10)
  assert not (tmp / 'fileproj.sqlite3').exists()

  (tmp / 'symproj').symlink_to(outside)
  with pytest.raises(ProjectError, match='not a regular directory'):
    create_project_db(shm_root, name='symproj', objective='Fail', now=10)
  assert not (tmp / 'symproj.sqlite3').exists()

  # Invalid project dir on existing DB fails closed on open and archive.
  create_project_db(shm_root, name='guard', objective='Obj', now=10)
  guard_dir = tmp / 'guard'
  shutil.rmtree(guard_dir)
  guard_dir.symlink_to(tmp / 'missing-target')
  with pytest.raises(ProjectError, match='not a regular directory'):
    open_project(shm_root, 'guard').__enter__()
  with pytest.raises(ProjectError, match='not a regular directory'):
    archive_project_db(shm_root, 'guard', now=20)
  assert (tmp / 'guard.sqlite3').is_file()

  # Stage dir symlink or file fails closed in open_project.
  guard_dir.unlink()
  with open_project(shm_root, 'guard') as conn:
    with conn:
      conn.execute(
        'INSERT INTO stage '
        '(name, outcome, position, created_at, updated_at) '
        "VALUES ('s1', 'Done', 1, 10, 10)"
      )
  shutil.rmtree(guard_dir / 'stage-1')
  (guard_dir / 'stage-1').write_text('file', encoding='utf-8')
  with pytest.raises(ProjectError, match='not a regular directory'):
    open_project(shm_root, 'guard').__enter__()

  # Non-directory .tmp/archive fails closed in archive_project_db.
  create_project_db(shm_root, name='archguard', objective='Obj', now=10)
  (tmp / 'archive').write_text('not a dir', encoding='utf-8')
  with pytest.raises(ProjectError, match='not a regular directory'):
    archive_project_db(shm_root, 'archguard', now=20)
  assert (tmp / 'archguard.sqlite3').is_file()

  # :memory: connection works with ensure_project_dirs.
  mem = connect_memory()
  try:
    init_project(mem, name='memproj', objective='Mem', now=10)
    mem.execute(
      'INSERT INTO stage '
      '(name, outcome, position, created_at, updated_at) '
      "VALUES ('s1', 'Done', 1, 10, 10)"
    )
    ensure_project_dirs(shm_root, 'memproj', mem)
    assert (tmp / 'memproj' / 'stage-1').is_dir()
  finally:
    mem.close()


def test_non_project_and_corrupt_dbs(shm_root: Path) -> None:
  assert iter_project_dbs(shm_root) == []
  tmp = shm_root / '.tmp'
  tmp.mkdir(parents=True)

  scratch = tmp / 'scratch.sqlite3'
  sconn = sqlite3.connect(scratch)
  sconn.execute('CREATE TABLE kv (k TEXT, v TEXT)')
  sconn.commit()
  sconn.close()

  create_project_db(shm_root, name='beta', objective='Beta obj', now=10)
  assert iter_project_dbs(shm_root) == [
    ('beta', tmp / 'beta.sqlite3'),
  ]

  with pytest.raises(ProjectError):
    create_project_db(
      shm_root, name='scratch', objective='Overwrite', now=20
    )
  with pytest.raises(ProjectError):
    archive_project_db(shm_root, 'scratch', now=20)
  with pytest.raises(ProjectError):
    open_project(shm_root, 'scratch').__enter__()

  bad_ver = tmp / 'old.sqlite3'
  vconn = sqlite3.connect(bad_ver)
  vconn.execute('CREATE TABLE project (id INTEGER PRIMARY KEY, name TEXT)')
  vconn.execute("INSERT INTO project VALUES (1, 'old')")
  vconn.execute('PRAGMA user_version = 99')
  vconn.commit()
  vconn.close()
  with pytest.raises(ProjectError):
    open_project(shm_root, 'old').__enter__()

  bad_col = tmp / 'badcol.sqlite3'
  bconn = sqlite3.connect(bad_col)
  bconn.execute('CREATE TABLE project (id INTEGER PRIMARY KEY)')
  bconn.execute('PRAGMA user_version = 1')
  bconn.commit()
  bconn.close()
  with pytest.raises(ProjectError):
    open_project(shm_root, 'badcol').__enter__()

  corrupt = tmp / 'corrupt.sqlite3'
  corrupt.write_bytes(b'not sqlite')
  with pytest.raises(ProjectError, match=r'corrupt\.sqlite3'):
    iter_project_dbs(shm_root)
  with pytest.raises(ProjectError):
    create_project_db(shm_root, name='corrupt', objective='Fail', now=30)
