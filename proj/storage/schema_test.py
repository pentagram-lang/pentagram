from __future__ import annotations

import json
import sqlite3

import pytest

from proj.storage import (
  CORE_TABLES,
  DEPS_MAX_ITEMS,
  DETAILS_MAX_LEN,
  GOAL_TEXT_MAX_LEN,
  KIND_MAX_LEN,
  LEDGER_MAX_LEN,
  NAME_MAX_LEN,
  READING_MAX_ITEMS,
  REF_MAX_ITEMS,
  TAGS_MAX_ITEMS,
  connect_memory,
  init_charter,
)


def _seeded_conn() -> sqlite3.Connection:
  conn = connect_memory()
  init_charter(conn, details='initial charter', now=100)
  with conn:
    conn.execute(
      'INSERT INTO stage (id, name, status, created_at, updated_at) '
      "VALUES (1, 'S1', 'queued', 100, 100)"
    )
    conn.execute(
      'INSERT INTO task '
      '(id, stage_id, kind, name, status, created_at, updated_at) '
      "VALUES (1, 1, 'build', 'T1', 'queued', 100, 100)"
    )
    conn.execute(
      'INSERT INTO goal (id, text, status, created_at, updated_at) '
      "VALUES (1, 'G1', 'queued', 100, 100)"
    )
    conn.execute(
      'INSERT INTO log (id, task_id, details, status, '
      'created_at, updated_at) '
      "VALUES (1, 1, 'L1', 'active', 100, 100)"
    )
    conn.execute(
      'INSERT INTO decision (id, result, rationale, status, '
      'created_at, updated_at) '
      "VALUES (1, 'D1', 'R1', 'active', 100, 100)"
    )
    conn.execute(
      'INSERT INTO evidence (id, process, result, status, '
      'created_at, updated_at) '
      "VALUES (1, 'P1', 'E1', 'active', 100, 100)"
    )
  return conn


def test_schema_tables_triggers_and_user_version() -> None:
  conn = connect_memory()
  try:
    tables = {
      str(row[0])
      for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
      ).fetchall()
    }
    triggers = {
      str(row[0])
      for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'trigger'"
      ).fetchall()
    }
    expected_tables = set(CORE_TABLES) | {
      f'{table}_audit' for table in CORE_TABLES
    }
    expected_triggers = {f'trg_{table}_audit' for table in CORE_TABLES}
    assert tables == expected_tables
    assert triggers == expected_triggers
    assert conn.execute('PRAGMA user_version').fetchone()[0] == 0
  finally:
    conn.close()


@pytest.mark.parametrize(
  ('table', 'set_sql', 'col', 'old_val'),
  [
    ('charter', "details = 'c2'", 'details', 'initial charter'),
    ('stage', "name = 'S2'", 'name', 'S1'),
    ('task', "name = 'T2'", 'name', 'T1'),
    ('goal', "text = 'G2'", 'text', 'G1'),
    ('log', "details = 'L2'", 'details', 'L1'),
    ('decision', "result = 'D2'", 'result', 'D1'),
    ('evidence', "process = 'P2'", 'process', 'P1'),
  ],
)
def test_audit_trigger_noop_and_backward_delta(
  table: str, set_sql: str, col: str, old_val: str
) -> None:
  conn = _seeded_conn()
  try:
    with conn:
      conn.execute(f'UPDATE {table} SET updated_at = 105 WHERE id = 1')
    assert (
      conn.execute(f'SELECT COUNT(*) FROM {table}_audit').fetchone()[0]
      == 0
    )

    with conn:
      conn.execute(
        f'UPDATE {table} SET {set_sql}, updated_at = 110 WHERE id = 1'
      )
    rows = [
      dict(row)
      for row in conn.execute(
        f'SELECT audit_id, record_id, updated_at, {col}_changed, {col} '
        f'FROM {table}_audit ORDER BY audit_id ASC'
      ).fetchall()
    ]
    assert rows == [
      {
        'audit_id': 1,
        'record_id': 1,
        'updated_at': 105,
        f'{col}_changed': 1,
        col: old_val,
      }
    ]
  finally:
    conn.close()


def test_audit_trigger_preserves_null_transitions() -> None:
  conn = _seeded_conn()
  try:
    with conn:
      conn.execute(
        'UPDATE charter SET details = NULL, updated_at = 120 WHERE id = 1'
      )
      conn.execute(
        'UPDATE charter SET details = ?, updated_at = 130 WHERE id = 1',
        ('restored',),
      )
    rows = [
      dict(row)
      for row in conn.execute(
        'SELECT audit_id, record_id, updated_at, details_changed, '
        'details, reading_changed, ref_changed '
        'FROM charter_audit ORDER BY audit_id ASC'
      ).fetchall()
    ]
    assert rows == [
      {
        'audit_id': 1,
        'record_id': 1,
        'updated_at': 100,
        'details_changed': 1,
        'details': 'initial charter',
        'reading_changed': 0,
        'ref_changed': 0,
      },
      {
        'audit_id': 2,
        'record_id': 1,
        'updated_at': 120,
        'details_changed': 1,
        'details': None,
        'reading_changed': 0,
        'ref_changed': 0,
      },
    ]
  finally:
    conn.close()


def test_schema_accepts_exact_power_of_two_bounds() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, now=100)
    conn.execute(
      'UPDATE charter SET details = ?, reading = ?, ref = ? WHERE id = 1',
      (
        'x' * DETAILS_MAX_LEN,
        json.dumps([['a.md', 'r']] * READING_MAX_ITEMS),
        json.dumps([['b.md', 'r']] * REF_MAX_ITEMS),
      ),
    )
    conn.execute(
      'INSERT INTO stage '
      '(id, name, details, status, depends_on, created_at, updated_at) '
      "VALUES (1, ?, ?, 'queued', ?, 1, 1)",
      (
        's' * NAME_MAX_LEN,
        'd' * DETAILS_MAX_LEN,
        json.dumps(list(range(1, DEPS_MAX_ITEMS + 1))),
      ),
    )
    conn.execute(
      'INSERT INTO task '
      '(id, stage_id, kind, name, details, status, block_reason, '
      'depends_on, tags, created_at, updated_at) '
      "VALUES (1, 1, ?, ?, ?, 'blocked', ?, ?, ?, 1, 1)",
      (
        'k' * KIND_MAX_LEN,
        'n' * NAME_MAX_LEN,
        'd' * DETAILS_MAX_LEN,
        'b' * LEDGER_MAX_LEN,
        json.dumps(list(range(1, DEPS_MAX_ITEMS + 1))),
        json.dumps(['t'] * TAGS_MAX_ITEMS),
      ),
    )
    conn.execute(
      'INSERT INTO goal '
      '(text, status, block_reason, created_at, updated_at) '
      "VALUES (?, 'blocked', ?, 1, 1)",
      ('g' * GOAL_TEXT_MAX_LEN, 'b' * LEDGER_MAX_LEN),
    )
    conn.execute(
      'INSERT INTO log (task_id, details, status, created_at, updated_at) '
      "VALUES (1, ?, 'active', 1, 1)",
      ('l' * LEDGER_MAX_LEN,),
    )
    conn.execute(
      'INSERT INTO decision '
      '(result, rationale, status, created_at, updated_at) '
      "VALUES (?, ?, 'active', 1, 1)",
      ('r' * LEDGER_MAX_LEN, 'w' * LEDGER_MAX_LEN),
    )
    conn.execute(
      'INSERT INTO evidence '
      '(process, result, status, created_at, updated_at) '
      "VALUES (?, ?, 'active', 1, 1)",
      ('p' * LEDGER_MAX_LEN, 'r' * LEDGER_MAX_LEN),
    )
    counts = {
      table: conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
      for table in CORE_TABLES
    }
    assert counts == {table: 1 for table in CORE_TABLES}
  finally:
    conn.close()


@pytest.mark.parametrize(
  ('sql', 'params'),
  [
    (
      'UPDATE charter SET details = ? WHERE id = 1',
      ('x' * (DETAILS_MAX_LEN + 1),),
    ),
    ('UPDATE charter SET details = ? WHERE id = 1', ('bad\x00nul',)),
    ('UPDATE charter SET details = ? WHERE id = 1', ('',)),
    (
      'UPDATE charter SET reading = ? WHERE id = 1',
      (json.dumps([['a.md', 'r']] * (READING_MAX_ITEMS + 1)),),
    ),
    (
      'UPDATE charter SET ref = ? WHERE id = 1',
      (json.dumps([['a.md', 'r']] * (REF_MAX_ITEMS + 1)),),
    ),
    (
      'INSERT INTO stage (name, status, created_at, updated_at) '
      "VALUES (?, 'queued', 1, 1)",
      ('line1\nline2',),
    ),
    (
      'INSERT INTO stage (name, status, created_at, updated_at) '
      "VALUES (?, 'queued', 1, 1)",
      ('line1\rline2',),
    ),
    (
      'INSERT INTO stage (name, status, created_at, updated_at) '
      "VALUES (?, 'queued', 1, 1)",
      ('s' * (NAME_MAX_LEN + 1),),
    ),
    (
      'INSERT INTO task '
      '(stage_id, kind, name, status, created_at, updated_at) '
      "VALUES (1, ?, 't', 'queued', 1, 1)",
      ('k' * (KIND_MAX_LEN + 1),),
    ),
    (
      'INSERT INTO task '
      '(stage_id, kind, name, status, tags, created_at, updated_at) '
      "VALUES (1, 'build', 't', 'queued', ?, 1, 1)",
      (json.dumps(['a'] * (TAGS_MAX_ITEMS + 1)),),
    ),
    (
      'INSERT INTO task '
      '(stage_id, kind, name, status, depends_on, created_at, updated_at) '
      "VALUES (1, 'build', 't', 'queued', ?, 1, 1)",
      (json.dumps(list(range(1, DEPS_MAX_ITEMS + 2))),),
    ),
    (
      'INSERT INTO task (stage_id, kind, name, status, block_reason, '
      'created_at, updated_at) '
      "VALUES (1, 'build', 't', 'blocked', NULL, 1, 1)",
      (),
    ),
    (
      'INSERT INTO task (stage_id, kind, name, status, block_reason, '
      'created_at, updated_at) '
      "VALUES (1, 'build', 't', 'queued', 'still set', 1, 1)",
      (),
    ),
    (
      'INSERT INTO goal (text, status, created_at, updated_at) '
      "VALUES (?, 'queued', 1, 1)",
      ('g' * (GOAL_TEXT_MAX_LEN + 1),),
    ),
    (
      'INSERT INTO log (task_id, details, status, created_at, updated_at) '
      "VALUES (1, ?, 'active', 1, 1)",
      ('l' * (LEDGER_MAX_LEN + 1),),
    ),
    (
      'INSERT INTO decision '
      '(result, rationale, status, created_at, updated_at) '
      "VALUES (?, 'why', 'active', 1, 1)",
      ('d' * (LEDGER_MAX_LEN + 1),),
    ),
    (
      'INSERT INTO evidence '
      '(process, result, status, created_at, updated_at) '
      "VALUES (?, 'ok', 'active', 1, 1)",
      ('p' * (LEDGER_MAX_LEN + 1),),
    ),
  ],
)
def test_schema_rejects_invalid_bounds_and_constraints(
  sql: str, params: tuple[object, ...]
) -> None:
  conn = _seeded_conn()
  try:
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(sql, params)
  finally:
    conn.close()


@pytest.mark.parametrize(
  ('first_sql', 'second_sql'),
  [
    (
      'INSERT INTO stage (id, name, status, created_at, updated_at) '
      "VALUES (1, 'S1', 'active', 1, 1)",
      'INSERT INTO stage (id, name, status, created_at, updated_at) '
      "VALUES (2, 'S2', 'active', 1, 1)",
    ),
    (
      'INSERT INTO task '
      '(id, stage_id, kind, name, status, created_at, updated_at) '
      "VALUES (1, 1, 'build', 'T1', 'active', 1, 1)",
      'INSERT INTO task '
      '(id, stage_id, kind, name, status, created_at, updated_at) '
      "VALUES (2, 1, 'build', 'T2', 'active', 1, 1)",
    ),
    (
      'INSERT INTO goal (id, text, status, created_at, updated_at) '
      "VALUES (1, 'G1', 'active', 1, 1)",
      'INSERT INTO goal (id, text, status, created_at, updated_at) '
      "VALUES (2, 'G2', 'active', 1, 1)",
    ),
  ],
)
def test_partial_unique_indexes_allow_at_most_one_active(
  first_sql: str, second_sql: str
) -> None:
  conn = connect_memory()
  try:
    if 'INTO task' in first_sql:
      conn.execute(
        'INSERT INTO stage (id, name, status, created_at, updated_at) '
        "VALUES (1, 'S1', 'active', 1, 1)"
      )
    conn.execute(first_sql)
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(second_sql)
  finally:
    conn.close()
