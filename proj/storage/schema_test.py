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


def test_schema_creates_seven_core_and_audit_tables_and_triggers() -> None:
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
    for table in CORE_TABLES:
      assert table in tables
      assert f'{table}_audit' in tables
      assert f'trg_{table}_audit' in triggers
    assert conn.execute('PRAGMA user_version').fetchone()[0] == 0
  finally:
    conn.close()


def test_audit_triggers_across_all_seven_tables_and_noop_guard() -> None:
  conn = connect_memory()
  try:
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

    # Timestamp-only updates must emit 0 audit rows across all 7 tables.
    with conn:
      for table in CORE_TABLES:
        conn.execute(f'UPDATE {table} SET updated_at = 105 WHERE id = 1')
    for table in CORE_TABLES:
      cnt = conn.execute(f'SELECT COUNT(*) FROM {table}_audit').fetchone()[
        0
      ]
      assert cnt == 0

    # Real data updates emit exactly 1 backward-delta row per table.
    updates = (
      ('charter', "details = 'c2'", 'details', 'initial charter'),
      ('stage', "name = 'S2'", 'name', 'S1'),
      ('task', "name = 'T2'", 'name', 'T1'),
      ('goal', "text = 'G2'", 'text', 'G1'),
      ('log', "details = 'L2'", 'details', 'L1'),
      ('decision', "result = 'D2'", 'result', 'D1'),
      ('evidence', "process = 'P2'", 'process', 'P1'),
    )
    with conn:
      for table, set_sql, _, _ in updates:
        conn.execute(
          f'UPDATE {table} SET {set_sql}, updated_at = 110 WHERE id = 1'
        )
    for table, _, col, old_val in updates:
      rows = conn.execute(
        f'SELECT * FROM {table}_audit ORDER BY audit_id ASC'
      ).fetchall()
      assert len(rows) == 1
      assert rows[0]['record_id'] == 1
      assert rows[0]['updated_at'] == 105
      assert rows[0][f'{col}_changed'] == 1
      assert rows[0][col] == old_val

    # NULL -> non-NULL and non-NULL -> NULL transitions preserve NULLs.
    with conn:
      conn.execute(
        'UPDATE charter SET details = NULL, updated_at = 120 WHERE id = 1'
      )
      conn.execute(
        'UPDATE charter SET details = ?, updated_at = 130 WHERE id = 1',
        ('restored',),
      )
    rows = conn.execute(
      'SELECT * FROM charter_audit ORDER BY audit_id ASC'
    ).fetchall()
    assert len(rows) == 3
    assert rows[1]['details_changed'] == 1
    assert rows[1]['details'] == 'c2'
    assert rows[2]['details_changed'] == 1
    assert rows[2]['details'] is None
  finally:
    conn.close()


def test_schema_enforces_exact_power_of_two_bounds_and_checks() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, now=100)
    # Exact boundary passes; +1 fails across all core text/list bounds.
    conn.execute(
      'UPDATE charter SET details = ?, reading = ?, ref = ? WHERE id = 1',
      (
        'x' * DETAILS_MAX_LEN,
        json.dumps([['a.md', 'r']] * READING_MAX_ITEMS),
        json.dumps([['b.md', 'r']] * REF_MAX_ITEMS),
      ),
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'UPDATE charter SET details = ? WHERE id = 1',
        ('x' * (DETAILS_MAX_LEN + 1),),
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'UPDATE charter SET details = ? WHERE id = 1', ('bad\x00nul',)
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute('UPDATE charter SET details = ? WHERE id = 1', ('',))
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'UPDATE charter SET reading = ? WHERE id = 1',
        (json.dumps([['a.md', 'r']] * (READING_MAX_ITEMS + 1)),),
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'UPDATE charter SET ref = ? WHERE id = 1',
        (json.dumps([['a.md', 'r']] * (REF_MAX_ITEMS + 1)),),
      )

    # Stage exact name/details/deps pass; CR/LF and +1 fail.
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
    for bad_name in (
      'line1\nline2',
      'line1\rline2',
      's' * (NAME_MAX_LEN + 1),
    ):
      with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
          'INSERT INTO stage (name, status, created_at, updated_at) '
          "VALUES (?, 'queued', 1, 1)",
          (bad_name,),
        )

    # Task exact kind/name/details/block_reason/tags/deps pass; +1 fails.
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
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO task '
        '(stage_id, kind, name, status, created_at, updated_at) '
        "VALUES (1, ?, 't', 'queued', 1, 1)",
        ('k' * (KIND_MAX_LEN + 1),),
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO task '
        '(stage_id, kind, name, status, tags, created_at, updated_at) '
        "VALUES (1, 'build', 't', 'queued', ?, 1, 1)",
        (json.dumps(['a'] * (TAGS_MAX_ITEMS + 1)),),
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO task (stage_id, kind, name, status, depends_on, '
        'created_at, updated_at) '
        "VALUES (1, 'build', 't', 'queued', ?, 1, 1)",
        (json.dumps(list(range(1, DEPS_MAX_ITEMS + 2))),),
      )
    # Blocked <-> block_reason IS NOT NULL coupling.
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO task (stage_id, kind, name, status, block_reason, '
        'created_at, updated_at) '
        "VALUES (1, 'build', 't', 'blocked', NULL, 1, 1)"
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO task (stage_id, kind, name, status, block_reason, '
        'created_at, updated_at) '
        "VALUES (1, 'build', 't', 'queued', 'still set', 1, 1)"
      )

    # Goal and ledger exact bounds pass; +1 fails.
    conn.execute(
      'INSERT INTO goal (text, status, block_reason, '
      'created_at, updated_at) '
      "VALUES (?, 'blocked', ?, 1, 1)",
      ('g' * GOAL_TEXT_MAX_LEN, 'b' * LEDGER_MAX_LEN),
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO goal (text, status, created_at, updated_at) '
        "VALUES (?, 'queued', 1, 1)",
        ('g' * (GOAL_TEXT_MAX_LEN + 1),),
      )
    conn.execute(
      'INSERT INTO log (task_id, details, status, created_at, updated_at) '
      "VALUES (1, ?, 'active', 1, 1)",
      ('l' * LEDGER_MAX_LEN,),
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO log (task_id, details, status, '
        'created_at, updated_at) '
        "VALUES (1, ?, 'active', 1, 1)",
        ('l' * (LEDGER_MAX_LEN + 1),),
      )
    conn.execute(
      'INSERT INTO decision '
      '(result, rationale, status, created_at, updated_at) '
      "VALUES (?, ?, 'active', 1, 1)",
      ('r' * LEDGER_MAX_LEN, 'w' * LEDGER_MAX_LEN),
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO decision '
        '(result, rationale, status, created_at, updated_at) '
        "VALUES (?, 'why', 'active', 1, 1)",
        ('d' * (LEDGER_MAX_LEN + 1),),
      )
    conn.execute(
      'INSERT INTO evidence '
      '(process, result, status, created_at, updated_at) '
      "VALUES (?, ?, 'active', 1, 1)",
      ('p' * LEDGER_MAX_LEN, 'r' * LEDGER_MAX_LEN),
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO evidence '
        '(process, result, status, created_at, updated_at) '
        "VALUES (?, 'ok', 'active', 1, 1)",
        ('p' * (LEDGER_MAX_LEN + 1),),
      )
  finally:
    conn.close()


def test_partial_unique_indexes_allow_at_most_one_active() -> None:
  conn = connect_memory()
  try:
    conn.execute(
      'INSERT INTO stage (id, name, status, created_at, updated_at) '
      "VALUES (1, 'S1', 'active', 1, 1)"
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO stage (id, name, status, created_at, updated_at) '
        "VALUES (2, 'S2', 'active', 1, 1)"
      )
    conn.execute(
      'INSERT INTO task '
      '(id, stage_id, kind, name, status, created_at, updated_at) '
      "VALUES (1, 1, 'build', 'T1', 'active', 1, 1)"
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO task '
        '(id, stage_id, kind, name, status, created_at, updated_at) '
        "VALUES (2, 1, 'build', 'T2', 'active', 1, 1)"
      )
    conn.execute(
      'INSERT INTO goal (id, text, status, created_at, updated_at) '
      "VALUES (1, 'G1', 'active', 1, 1)"
    )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO goal (id, text, status, created_at, updated_at) '
        "VALUES (2, 'G2', 'active', 1, 1)"
      )
  finally:
    conn.close()
