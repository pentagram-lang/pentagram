from __future__ import annotations

import sqlite3
from pathlib import Path
from urllib.parse import quote

DEFAULT_TASK_KINDS: tuple[tuple[str, str], ...] = (
  (
    'explore',
    'Inspect existing state, constraints, or options to establish facts, '
    'decisions, and stage strategy without speculative implementation.',
  ),
  (
    'prototype',
    'Run a bounded experiment or throwaway spike in provisional storage '
    'to test feasibility or design trade-offs before committing '
    'interfaces.',
  ),
  (
    'remove',
    'Delete unused, superseded, or out-of-scope code, tests, '
    'configuration, or documentation and clean up references before '
    'further work.',
  ),
  (
    'move',
    'Relocate or rename files, directories, modules, or documents and '
    'update paths and imports while preserving behaviour and meaning.',
  ),
  (
    'refactor',
    'Reshape internal partitions, data structures, or functions for '
    'clarity or seams while preserving external behaviour.',
  ),
  (
    'build',
    'Implement or author a bounded capability, module, or documentation '
    'surface together with its local tests on prepared boundaries.',
  ),
  (
    'reconcile',
    'Align existing surfaces, configurations, or documentation so '
    'separate parts agree with implemented behaviour and contracts.',
  ),
  (
    'verify',
    'Establish cross-cutting assurance such as independent reviews, live '
    'or CI verification, benchmarks, or stage-exit evidence.',
  ),
)

DEFAULT_KIND_NAMES: tuple[str, ...] = tuple(
  name for name, _ in DEFAULT_TASK_KINDS
)

KINDS_DB_FILENAME = '.proj.sqlite3'

_KINDS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS task_kind (
  name TEXT PRIMARY KEY,
  summary TEXT NOT NULL DEFAULT ''
) STRICT;
"""


def kinds_db_path(root: Path) -> Path:
  return root / '.tmp' / KINDS_DB_FILENAME


def _seed_defaults(conn: sqlite3.Connection) -> None:
  conn.executescript(_KINDS_SCHEMA_SQL)
  count = int(conn.execute('SELECT COUNT(*) FROM task_kind').fetchone()[0])
  if count == 0:
    with conn:
      conn.executemany(
        'INSERT INTO task_kind (name, summary) VALUES (?, ?)',
        DEFAULT_TASK_KINDS,
      )


def load_task_kinds(root: Path) -> tuple[str, ...]:
  """Load task kinds from .tmp/.proj.sqlite3, seeding if absent."""
  path = kinds_db_path(root)
  path.parent.mkdir(parents=True, exist_ok=True)
  conn = sqlite3.connect(path)
  try:
    _seed_defaults(conn)
    rows = conn.execute(
      'SELECT name FROM task_kind ORDER BY name ASC'
    ).fetchall()
    return tuple(str(row[0]) for row in rows)
  finally:
    conn.close()


def read_task_kinds_readonly(root: Path) -> tuple[str, ...]:
  """Read task kinds without creating or mutating .tmp/.proj.sqlite3."""
  path = kinds_db_path(root)
  if path.is_symlink() or not path.is_file():
    return tuple(sorted(DEFAULT_KIND_NAMES))
  try:
    conn = sqlite3.connect(f'file:{quote(str(path))}?mode=ro', uri=True)
  except sqlite3.Error:
    return tuple(sorted(DEFAULT_KIND_NAMES))
  try:
    rows = conn.execute(
      'SELECT name FROM task_kind ORDER BY name ASC'
    ).fetchall()
    names = tuple(str(row[0]) for row in rows)
    return names if names else tuple(sorted(DEFAULT_KIND_NAMES))
  except sqlite3.Error:
    return tuple(sorted(DEFAULT_KIND_NAMES))
  finally:
    conn.close()
