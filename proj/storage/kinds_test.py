from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from proj.storage import (
  DEFAULT_KIND_NAMES,
  KINDS_DB_FILENAME,
  kinds_db_path,
  load_task_kinds,
  read_task_kinds_readonly,
)
from proj.storage.tst import ram_tempdir

EXPECTED_DEFAULTS = tuple(sorted(DEFAULT_KIND_NAMES))


@pytest.fixture
def shm_root() -> Iterator[Path]:
  with ram_tempdir(prefix='proj-kinds-test-') as root:
    yield root


def test_read_task_kinds_readonly_returns_defaults_without_writing(
  shm_root: Path,
) -> None:
  assert read_task_kinds_readonly(shm_root) == EXPECTED_DEFAULTS
  assert not (shm_root / '.tmp').exists()


def test_load_task_kinds_seeds_and_respects_direct_sql_edits(
  shm_root: Path,
) -> None:
  path = kinds_db_path(shm_root)
  assert path == shm_root / '.tmp' / KINDS_DB_FILENAME
  assert load_task_kinds(shm_root) == EXPECTED_DEFAULTS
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
  assert load_task_kinds(shm_root) == expected
  assert read_task_kinds_readonly(shm_root) == expected


def test_read_task_kinds_readonly_falls_back_on_corrupt_file(
  shm_root: Path,
) -> None:
  path = kinds_db_path(shm_root)
  path.parent.mkdir(parents=True)
  path.write_text('not a sqlite db', encoding='utf-8')
  assert read_task_kinds_readonly(shm_root) == EXPECTED_DEFAULTS


def test_read_task_kinds_readonly_falls_back_on_symlink(
  shm_root: Path,
) -> None:
  repo = shm_root / 'repo'
  outside = shm_root / 'outside.sqlite3'
  outside.write_text('', encoding='utf-8')
  path = kinds_db_path(repo)
  path.parent.mkdir(parents=True)
  path.symlink_to(outside)
  assert read_task_kinds_readonly(repo) == EXPECTED_DEFAULTS
