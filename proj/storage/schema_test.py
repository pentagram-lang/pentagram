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


def test_audit_trigger_records_backward_deltas_and_skips_noops() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, details='initial charter', now=100)
    # Updating only updated_at without changing data columns emits 0 rows.
    with conn:
      conn.execute('UPDATE charter SET updated_at = 105 WHERE id = 1')
    assert (
      conn.execute('SELECT COUNT(*) FROM charter_audit').fetchone()[0] == 0
    )

    # Updating details records only details_changed = 1 and OLD.updated_at.
    with conn:
      conn.execute(
        'UPDATE charter SET details = ?, updated_at = 110 WHERE id = 1',
        ('revised charter',),
      )
    rows = conn.execute(
      'SELECT * FROM charter_audit ORDER BY audit_id ASC'
    ).fetchall()
    assert len(rows) == 1
    row = rows[0]
    assert row['record_id'] == 1
    assert row['updated_at'] == 105
    assert row['details_changed'] == 1
    assert row['details'] == 'initial charter'
    assert row['reading_changed'] == 0
    assert row['reading'] is None
    assert row['ref_changed'] == 0
    assert row['ref'] is None

    # Clearing details to NULL captures previous non-NULL value.
    with conn:
      conn.execute(
        'UPDATE charter SET details = NULL, updated_at = 120 WHERE id = 1'
      )
    # Setting details back from NULL captures previous NULL with changed=1.
    with conn:
      conn.execute(
        'UPDATE charter SET details = ?, updated_at = 130 WHERE id = 1',
        ('restored',),
      )
    rows = conn.execute(
      'SELECT * FROM charter_audit ORDER BY audit_id ASC'
    ).fetchall()
    assert len(rows) == 3
    assert rows[1]['details_changed'] == 1
    assert rows[1]['details'] == 'revised charter'
    assert rows[1]['updated_at'] == 110
    assert rows[2]['details_changed'] == 1
    assert rows[2]['details'] is None
    assert rows[2]['updated_at'] == 120
  finally:
    conn.close()


def test_schema_enforces_text_json_and_status_checks() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, now=100)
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
      too_many_readings = json.dumps(
        [['a.md', 'r']] * (READING_MAX_ITEMS + 1)
      )
      conn.execute(
        'UPDATE charter SET reading = ? WHERE id = 1', (too_many_readings,)
      )
    with pytest.raises(sqlite3.IntegrityError):
      too_many_refs = json.dumps([['a.md', 'r']] * (REF_MAX_ITEMS + 1))
      conn.execute(
        'UPDATE charter SET ref = ? WHERE id = 1', (too_many_refs,)
      )

    # Single-line check rejects newline and overlong stage name.
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO stage (name, status, created_at, updated_at) '
        "VALUES ('line1\nline2', 'queued', 1, 1)"
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO stage (name, status, created_at, updated_at) '
        "VALUES (?, 'queued', 1, 1)",
        ('s' * (NAME_MAX_LEN + 1),),
      )

    # Valid stage, then check task constraints.
    conn.execute(
      'INSERT INTO stage (id, name, status, created_at, updated_at) '
      "VALUES (1, 'Stage 1', 'queued', 1, 1)"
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
    # Blocked requires block_reason and non-blocked forbids block_reason.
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
    # Goal text and ledger bounds.
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO goal (text, status, created_at, updated_at) '
        "VALUES (?, 'queued', 1, 1)",
        ('g' * (GOAL_TEXT_MAX_LEN + 1),),
      )
    with pytest.raises(sqlite3.IntegrityError):
      conn.execute(
        'INSERT INTO decision '
        '(result, rationale, status, created_at, updated_at) '
        "VALUES (?, 'why', 'active', 1, 1)",
        ('d' * (LEDGER_MAX_LEN + 1),),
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
