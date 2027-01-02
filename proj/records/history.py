from __future__ import annotations

import sqlite3

from proj.records.types import (
  AuditEntry,
  AuditValue,
  HistoryPage,
  RecordName,
)
from proj.records.validate import (
  decode_int_list,
  decode_path_entries,
  decode_str_list,
  validate_page_limit,
  validate_positive_id,
)
from proj.storage import (
  AUDIT_COLUMN_TYPES,
  DEFAULT_PAGE_LIMIT,
  ProjectError,
)

_INT_LIST_COLS = frozenset({'depends_on'})
_STR_LIST_COLS = frozenset({'tags'})
_PATH_LIST_COLS = frozenset({'reading', 'ref'})


def _decode_audit_value(col: str, raw: object) -> AuditValue:
  if raw is None:
    return None
  if col in _INT_LIST_COLS and isinstance(raw, str):
    return decode_int_list(raw)
  if col in _STR_LIST_COLS and isinstance(raw, str):
    return decode_str_list(raw)
  if col in _PATH_LIST_COLS and isinstance(raw, str):
    return decode_path_entries(raw)
  if isinstance(raw, (str, int)):
    return raw
  raise ProjectError(f'Unexpected audit value type for {col}: {raw!r}')


def read_history(
  conn: sqlite3.Connection,
  table: RecordName,
  record_id: int,
  *,
  limit: int = DEFAULT_PAGE_LIMIT,
) -> HistoryPage:
  rec_id = validate_positive_id(record_id, f'{table} id')
  page_limit = validate_page_limit(limit)
  exists = conn.execute(
    f'SELECT 1 FROM {table} WHERE id = ?', (rec_id,)
  ).fetchone()
  if exists is None:
    label = table.capitalize()
    raise ProjectError(f'{label} {rec_id} does not exist')
  rows = conn.execute(
    f'SELECT * FROM {table}_audit '
    'WHERE record_id = ? '
    'ORDER BY audit_id DESC '
    'LIMIT ?',
    (rec_id, page_limit + 1),
  ).fetchall()
  has_more = len(rows) > page_limit
  cols = tuple(AUDIT_COLUMN_TYPES[table])
  items: list[AuditEntry] = []
  for row in rows[:page_limit]:
    previous: dict[str, AuditValue] = {}
    for col in cols:
      if row[f'{col}_changed'] == 1:
        previous[col] = _decode_audit_value(col, row[col])
    items.append(
      AuditEntry(
        audit_id=int(row['audit_id']),
        updated_at=int(row['updated_at']),
        previous=previous,
      )
    )
  return HistoryPage(items=tuple(items), has_more=has_more)
