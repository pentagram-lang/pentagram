from __future__ import annotations

import sqlite3
from collections.abc import Mapping

KIND_MAX_LEN = 64
TAG_MAX_LEN = 64
NAME_MAX_LEN = 128
PATH_MAX_LEN = 256
REASON_MAX_LEN = 256
LEDGER_MAX_LEN = 1024
DETAILS_MAX_LEN = 2048
GOAL_TEXT_MAX_LEN = 2048

TAGS_MAX_ITEMS = 8
DEPS_MAX_ITEMS = 16
READING_MAX_ITEMS = 8
REF_MAX_ITEMS = 16

DEFAULT_PAGE_LIMIT = 16

CORE_TABLES: tuple[str, ...] = (
  'charter',
  'stage',
  'task',
  'goal',
  'log',
  'decision',
  'evidence',
)

AUDIT_COLUMN_TYPES: Mapping[str, Mapping[str, str]] = {
  'charter': {
    'details': 'TEXT',
    'reading': 'TEXT',
    'ref': 'TEXT',
  },
  'stage': {
    'name': 'TEXT',
    'details': 'TEXT',
    'status': 'TEXT',
    'depends_on': 'TEXT',
    'reading': 'TEXT',
    'ref': 'TEXT',
  },
  'task': {
    'stage_id': 'INTEGER',
    'kind': 'TEXT',
    'name': 'TEXT',
    'details': 'TEXT',
    'status': 'TEXT',
    'block_reason': 'TEXT',
    'depends_on': 'TEXT',
    'tags': 'TEXT',
    'reading': 'TEXT',
    'ref': 'TEXT',
  },
  'goal': {
    'text': 'TEXT',
    'status': 'TEXT',
    'block_reason': 'TEXT',
  },
  'log': {
    'task_id': 'INTEGER',
    'details': 'TEXT',
    'status': 'TEXT',
  },
  'decision': {
    'result': 'TEXT',
    'rationale': 'TEXT',
    'status': 'TEXT',
  },
  'evidence': {
    'process': 'TEXT',
    'result': 'TEXT',
    'status': 'TEXT',
  },
}


def _single_line_check(col: str, limit: int) -> str:
  return (
    f'length({col}) > 0 AND length({col}) <= {limit} '
    f'AND instr({col}, char(0)) = 0 '
    f'AND instr({col}, char(10)) = 0 '
    f'AND instr({col}, char(13)) = 0'
  )


def _multiline_required_check(col: str, limit: int) -> str:
  return (
    f'length({col}) > 0 AND length({col}) <= {limit} '
    f'AND instr({col}, char(0)) = 0'
  )


def _multiline_optional_check(col: str, limit: int) -> str:
  return (
    f'{col} IS NULL OR ('
    f'length({col}) > 0 AND length({col}) <= {limit} '
    f'AND instr({col}, char(0)) = 0)'
  )


def _json_array_check(col: str, max_items: int) -> str:
  return (
    f"json_valid({col}) AND json_type({col}) = 'array' "
    f'AND json_array_length({col}) <= {max_items}'
  )


def _build_audit_ddl(table: str, col_types: Mapping[str, str]) -> str:
  cols = tuple(col_types)
  audit_cols = [
    'audit_id INTEGER PRIMARY KEY',
    f'record_id INTEGER NOT NULL REFERENCES {table}(id)',
    'updated_at INTEGER NOT NULL',
  ]
  for col, typ in col_types.items():
    audit_cols.append(
      f'{col}_changed INTEGER NOT NULL CHECK ({col}_changed IN (0, 1))'
    )
    audit_cols.append(f'{col} {typ}')

  when_expr = ' OR '.join(f'OLD.{col} IS NOT NEW.{col}' for col in cols)
  insert_cols = ['record_id', 'updated_at']
  insert_vals = ['OLD.id', 'OLD.updated_at']
  for col in cols:
    insert_cols.extend((f'{col}_changed', col))
    insert_vals.extend(
      (
        f'OLD.{col} IS NOT NEW.{col}',
        f'CASE WHEN OLD.{col} IS NOT NEW.{col} THEN OLD.{col} END',
      )
    )

  return (
    f'CREATE TABLE {table}_audit (\n'
    f'  {", ".join(audit_cols)}\n'
    ') STRICT;\n'
    f'CREATE INDEX idx_{table}_audit_record\n'
    f'  ON {table}_audit(record_id, audit_id DESC);\n'
    f'CREATE TRIGGER trg_{table}_audit\n'
    f'AFTER UPDATE ON {table}\n'
    f'WHEN {when_expr}\n'
    'BEGIN\n'
    f'  INSERT INTO {table}_audit ({", ".join(insert_cols)})\n'
    f'  VALUES ({", ".join(insert_vals)});\n'
    'END;\n'
  )


def _col_ddl(name: str, body: str) -> str:
  return f'  {name} {body}'


def _table_ddl(table: str, lines: tuple[str, ...]) -> str:
  return f'CREATE TABLE {table} (\n' + ',\n'.join(lines) + '\n) STRICT;'


def build_schema_sql() -> str:
  stage_statuses = "('queued', 'active', 'completed', 'cancelled')"
  work_statuses = (
    "('queued', 'active', 'blocked', 'completed', 'cancelled')"
  )
  ledger_statuses = "('active', 'cancelled')"
  c_details = _multiline_optional_check('details', DETAILS_MAX_LEN)
  c_reading = _json_array_check('reading', READING_MAX_ITEMS)
  c_ref = _json_array_check('ref', REF_MAX_ITEMS)
  c_deps = _json_array_check('depends_on', DEPS_MAX_ITEMS)
  c_tags = _json_array_check('tags', TAGS_MAX_ITEMS)
  c_name = _single_line_check('name', NAME_MAX_LEN)
  c_kind = _single_line_check('kind', KIND_MAX_LEN)
  c_block = _multiline_optional_check('block_reason', LEDGER_MAX_LEN)
  c_goal = _multiline_required_check('text', GOAL_TEXT_MAX_LEN)
  c_log = _multiline_required_check('details', LEDGER_MAX_LEN)
  c_res = _multiline_required_check('result', LEDGER_MAX_LEN)
  c_rat = _multiline_required_check('rationale', LEDGER_MAX_LEN)
  c_proc = _multiline_required_check('process', LEDGER_MAX_LEN)

  parts = [
    'PRAGMA foreign_keys = ON;',
    _table_ddl(
      'charter',
      (
        _col_ddl('id', 'INTEGER PRIMARY KEY CHECK (id = 1)'),
        _col_ddl('details', f'TEXT CHECK ({c_details})'),
        _col_ddl(
          'reading', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_reading})"
        ),
        _col_ddl('ref', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_ref})"),
        _col_ddl('created_at', 'INTEGER NOT NULL'),
        _col_ddl('updated_at', 'INTEGER NOT NULL'),
      ),
    ),
    _table_ddl(
      'stage',
      (
        _col_ddl('id', 'INTEGER PRIMARY KEY'),
        _col_ddl('name', f'TEXT NOT NULL CHECK ({c_name})'),
        _col_ddl('details', f'TEXT CHECK ({c_details})'),
        _col_ddl(
          'status', f'TEXT NOT NULL CHECK (status IN {stage_statuses})'
        ),
        _col_ddl(
          'depends_on', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_deps})"
        ),
        _col_ddl(
          'reading', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_reading})"
        ),
        _col_ddl('ref', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_ref})"),
        _col_ddl('created_at', 'INTEGER NOT NULL'),
        _col_ddl('updated_at', 'INTEGER NOT NULL'),
      ),
    )
    + '\nCREATE UNIQUE INDEX idx_stage_active\n'
    + "  ON stage(status) WHERE status = 'active';",
    _table_ddl(
      'task',
      (
        _col_ddl('id', 'INTEGER PRIMARY KEY'),
        _col_ddl('stage_id', 'INTEGER NOT NULL REFERENCES stage(id)'),
        _col_ddl('kind', f'TEXT NOT NULL CHECK ({c_kind})'),
        _col_ddl('name', f'TEXT NOT NULL CHECK ({c_name})'),
        _col_ddl('details', f'TEXT CHECK ({c_details})'),
        _col_ddl(
          'status', f'TEXT NOT NULL CHECK (status IN {work_statuses})'
        ),
        _col_ddl('block_reason', f'TEXT CHECK ({c_block})'),
        _col_ddl(
          'depends_on', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_deps})"
        ),
        _col_ddl('tags', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_tags})"),
        _col_ddl(
          'reading', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_reading})"
        ),
        _col_ddl('ref', f"TEXT NOT NULL DEFAULT '[]' CHECK ({c_ref})"),
        _col_ddl('created_at', 'INTEGER NOT NULL'),
        _col_ddl('updated_at', 'INTEGER NOT NULL'),
        "  CHECK ((status = 'blocked') = (block_reason IS NOT NULL))",
      ),
    )
    + '\nCREATE UNIQUE INDEX idx_task_active\n'
    + "  ON task(status) WHERE status = 'active';",
    _table_ddl(
      'goal',
      (
        _col_ddl('id', 'INTEGER PRIMARY KEY'),
        _col_ddl('text', f'TEXT NOT NULL CHECK ({c_goal})'),
        _col_ddl(
          'status', f'TEXT NOT NULL CHECK (status IN {work_statuses})'
        ),
        _col_ddl('block_reason', f'TEXT CHECK ({c_block})'),
        _col_ddl('created_at', 'INTEGER NOT NULL'),
        _col_ddl('updated_at', 'INTEGER NOT NULL'),
        "  CHECK ((status = 'blocked') = (block_reason IS NOT NULL))",
      ),
    )
    + '\nCREATE UNIQUE INDEX idx_goal_active\n'
    + "  ON goal(status) WHERE status = 'active';",
    _table_ddl(
      'log',
      (
        _col_ddl('id', 'INTEGER PRIMARY KEY'),
        _col_ddl('task_id', 'INTEGER NOT NULL REFERENCES task(id)'),
        _col_ddl('details', f'TEXT NOT NULL CHECK ({c_log})'),
        _col_ddl(
          'status', f'TEXT NOT NULL CHECK (status IN {ledger_statuses})'
        ),
        _col_ddl('created_at', 'INTEGER NOT NULL'),
        _col_ddl('updated_at', 'INTEGER NOT NULL'),
      ),
    )
    + '\nCREATE INDEX idx_log_task ON log(task_id, id DESC);',
    _table_ddl(
      'decision',
      (
        _col_ddl('id', 'INTEGER PRIMARY KEY'),
        _col_ddl('result', f'TEXT NOT NULL CHECK ({c_res})'),
        _col_ddl('rationale', f'TEXT NOT NULL CHECK ({c_rat})'),
        _col_ddl(
          'status', f'TEXT NOT NULL CHECK (status IN {ledger_statuses})'
        ),
        _col_ddl('created_at', 'INTEGER NOT NULL'),
        _col_ddl('updated_at', 'INTEGER NOT NULL'),
      ),
    ),
    _table_ddl(
      'evidence',
      (
        _col_ddl('id', 'INTEGER PRIMARY KEY'),
        _col_ddl('process', f'TEXT NOT NULL CHECK ({c_proc})'),
        _col_ddl('result', f'TEXT NOT NULL CHECK ({c_res})'),
        _col_ddl(
          'status', f'TEXT NOT NULL CHECK (status IN {ledger_statuses})'
        ),
        _col_ddl('created_at', 'INTEGER NOT NULL'),
        _col_ddl('updated_at', 'INTEGER NOT NULL'),
      ),
    ),
  ]
  for table in CORE_TABLES:
    parts.append(_build_audit_ddl(table, AUDIT_COLUMN_TYPES[table]))
  return '\n\n'.join(parts) + '\n'


SCHEMA_SQL = build_schema_sql()


def configure_connection(conn: sqlite3.Connection) -> sqlite3.Connection:
  conn.row_factory = sqlite3.Row
  conn.execute('PRAGMA foreign_keys = ON')
  return conn


def init_schema(conn: sqlite3.Connection) -> None:
  conn.executescript(SCHEMA_SQL)


def connect_memory() -> sqlite3.Connection:
  conn = configure_connection(sqlite3.connect(':memory:'))
  init_schema(conn)
  return conn
