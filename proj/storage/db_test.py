from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from proj.storage import (
  ProjectError,
  archive_project_db,
  create_project_db,
  load_task_kinds,
  open_project,
  open_project_dbs,
  parse_project_name,
  write_tx,
)


@pytest.mark.parametrize(
  'bad',
  [
    '',
    'x' * 201,
    'bad\nname',
    'a/b',
    'a\\b',
    '.',
    '..',
    '.hidden',
    '.proj',
    'archive',
    'demo.sqlite3',
  ],
)
def test_parse_project_name_rejects_invalid(bad: str) -> None:
  with pytest.raises(ProjectError):
    parse_project_name(bad)


def test_create_open_tx_and_discovery(tmp_path: Path) -> None:
  res = create_project_db(
    tmp_path, name='alpha', details='Alpha charter', now=100
  )
  assert res.path == tmp_path / '.tmp' / 'alpha.sqlite3'
  assert res.archive_path is None
  assert res.archive_dir is None
  assert (tmp_path / '.tmp' / 'alpha').is_dir()

  # Seed .tmp/.proj.sqlite3 and an unrelated sqlite file plus symlink:
  # discovery must skip all three and return only valid project DBs.
  load_task_kinds(tmp_path)
  other = tmp_path / '.tmp' / 'other.sqlite3'
  other_conn = sqlite3.connect(other)
  try:
    other_conn.execute('CREATE TABLE notes (id INTEGER PRIMARY KEY)')
    other_conn.commit()
  finally:
    other_conn.close()
  (tmp_path / '.tmp' / 'link.sqlite3').symlink_to(res.path)

  create_project_db(tmp_path, name='beta', now=200)
  discovered: list[tuple[str, str | None]] = []
  for name, conn in open_project_dbs(tmp_path):
    row = conn.execute(
      'SELECT details FROM charter WHERE id = 1'
    ).fetchone()
    discovered.append((name, row['details']))
  assert discovered == [('alpha', 'Alpha charter'), ('beta', None)]

  # write_tx commits on success and rolls back on exception.
  with open_project(tmp_path, 'alpha') as conn:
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

  with open_project(tmp_path, 'alpha', readonly=True) as conn:
    row = conn.execute(
      'SELECT details FROM charter WHERE id = 1'
    ).fetchone()
    assert row['details'] == 'Updated'


def test_create_replace_and_archive_collisions(tmp_path: Path) -> None:
  create_project_db(tmp_path, name='demo', details='v1', now=100)
  note = tmp_path / '.tmp' / 'demo' / 'note.txt'
  note.write_text('keep me', encoding='utf-8')

  with pytest.raises(ProjectError, match='already exists'):
    create_project_db(tmp_path, name='demo', details='v2', now=100)

  replaced = create_project_db(
    tmp_path, name='demo', details='v2', replace=True, now=100
  )
  assert replaced.archive_path == (
    tmp_path / '.tmp' / 'archive' / 'demo-100.sqlite3'
  )
  assert replaced.archive_dir == tmp_path / '.tmp' / 'archive' / 'demo-100'
  assert (replaced.archive_dir / 'note.txt').read_text(
    encoding='utf-8'
  ) == 'keep me'
  assert not note.exists()

  # Second archive at same timestamp gets -1 collision suffix.
  arch2 = archive_project_db(tmp_path, 'demo', now=100)
  assert arch2.archive_path == (
    tmp_path / '.tmp' / 'archive' / 'demo-100-1.sqlite3'
  )
  assert arch2.archive_dir == tmp_path / '.tmp' / 'archive' / 'demo-100-1'
  assert not (tmp_path / '.tmp' / 'demo.sqlite3').exists()


def test_refuses_non_project_sqlite_on_open_archive_replace(
  tmp_path: Path,
) -> None:
  tmp_dir = tmp_path / '.tmp'
  tmp_dir.mkdir()
  foreign = tmp_dir / 'foreign.sqlite3'
  conn = sqlite3.connect(foreign)
  try:
    conn.execute('CREATE TABLE plain (id INTEGER PRIMARY KEY)')
    conn.commit()
  finally:
    conn.close()

  with pytest.raises(ProjectError, match='Not a project database'):
    with open_project(tmp_path, 'foreign'):
      pass
  with pytest.raises(ProjectError, match='non-project'):
    archive_project_db(tmp_path, 'foreign')
  with pytest.raises(ProjectError, match='non-project'):
    create_project_db(tmp_path, name='foreign', replace=True)
