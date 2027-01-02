from __future__ import annotations

import sqlite3
from pathlib import Path

from proj.storage import (
  DEFAULT_KIND_NAMES,
  KINDS_DB_FILENAME,
  kinds_db_path,
  load_task_kinds,
  read_task_kinds_readonly,
)


def test_read_task_kinds_readonly_returns_defaults_without_writing(
  tmp_path: Path,
) -> None:
  kinds = read_task_kinds_readonly(tmp_path)
  assert kinds == tuple(sorted(DEFAULT_KIND_NAMES))
  assert not (tmp_path / '.tmp').exists()


def test_load_task_kinds_seeds_and_respects_direct_sql_edits(
  tmp_path: Path,
) -> None:
  path = kinds_db_path(tmp_path)
  assert path == tmp_path / '.tmp' / KINDS_DB_FILENAME
  kinds = load_task_kinds(tmp_path)
  assert kinds == tuple(sorted(DEFAULT_KIND_NAMES))
  assert path.is_file()

  conn = sqlite3.connect(path)
  try:
    with conn:
      conn.execute(
        'INSERT INTO task_kind (name, summary) '
        "VALUES ('spike', 'Fast check')"
      )
      conn.execute("DELETE FROM task_kind WHERE name = 'move'")
  finally:
    conn.close()

  expected = tuple(
    sorted((set(DEFAULT_KIND_NAMES) - {'move'}) | {'spike'})
  )
  assert load_task_kinds(tmp_path) == expected
  assert read_task_kinds_readonly(tmp_path) == expected


def test_read_task_kinds_readonly_falls_back_on_corrupt_or_symlink(
  tmp_path: Path,
) -> None:
  path = kinds_db_path(tmp_path)
  path.parent.mkdir(parents=True)
  path.write_text('not a sqlite db', encoding='utf-8')
  assert read_task_kinds_readonly(tmp_path) == tuple(
    sorted(DEFAULT_KIND_NAMES)
  )

  path.unlink()
  target = tmp_path / 'outside.sqlite3'
  target.write_text('', encoding='utf-8')
  path.symlink_to(target)
  assert read_task_kinds_readonly(tmp_path) == tuple(
    sorted(DEFAULT_KIND_NAMES)
  )
