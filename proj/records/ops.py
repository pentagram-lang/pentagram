from __future__ import annotations

import sqlite3
import time
from collections.abc import Mapping, Sequence
from typing import Literal, cast

from proj.records.types import (
  UNSET,
  Charter,
  Decision,
  Effect,
  Evidence,
  Goal,
  LedgerStatus,
  Log,
  MutationResult,
  PathEntry,
  Stage,
  StageStatus,
  Task,
  WorkStatus,
  _UnsetType,
)
from proj.records.validate import (
  decode_int_list,
  decode_path_entries,
  decode_str_list,
  encode_int_list,
  encode_path_entries,
  encode_str_list,
  normalize_dep_ids,
  normalize_optional_text,
  normalize_path_entries,
  normalize_required_text,
  normalize_tags,
  validate_positive_id,
  validate_task_kind,
)
from proj.storage import (
  DETAILS_MAX_LEN,
  GOAL_TEXT_MAX_LEN,
  LEDGER_MAX_LEN,
  NAME_MAX_LEN,
  READING_MAX_ITEMS,
  REF_MAX_ITEMS,
  ProjectError,
  write_tx,
)

_DepTable = Literal['stage', 'task']
_LedgerTable = Literal['log', 'decision', 'evidence']


def _ts(now: int | None) -> int:
  return int(time.time()) if now is None else now


def row_to_charter(row: sqlite3.Row) -> Charter:
  return Charter(
    id=int(row['id']),
    details=row['details'],
    reading=decode_path_entries(row['reading']),
    ref=decode_path_entries(row['ref']),
    created_at=int(row['created_at']),
    updated_at=int(row['updated_at']),
  )


def row_to_stage(row: sqlite3.Row) -> Stage:
  return Stage(
    id=int(row['id']),
    name=str(row['name']),
    details=row['details'],
    status=cast(StageStatus, row['status']),
    depends_on=decode_int_list(row['depends_on']),
    reading=decode_path_entries(row['reading']),
    ref=decode_path_entries(row['ref']),
    created_at=int(row['created_at']),
    updated_at=int(row['updated_at']),
  )


def row_to_task(row: sqlite3.Row) -> Task:
  return Task(
    id=int(row['id']),
    stage_id=int(row['stage_id']),
    kind=str(row['kind']),
    name=str(row['name']),
    details=row['details'],
    status=cast(WorkStatus, row['status']),
    block_reason=row['block_reason'],
    depends_on=decode_int_list(row['depends_on']),
    tags=decode_str_list(row['tags']),
    reading=decode_path_entries(row['reading']),
    ref=decode_path_entries(row['ref']),
    created_at=int(row['created_at']),
    updated_at=int(row['updated_at']),
  )


def row_to_goal(row: sqlite3.Row) -> Goal:
  return Goal(
    id=int(row['id']),
    text=str(row['text']),
    status=cast(WorkStatus, row['status']),
    block_reason=row['block_reason'],
    created_at=int(row['created_at']),
    updated_at=int(row['updated_at']),
  )


def row_to_log(row: sqlite3.Row) -> Log:
  return Log(
    id=int(row['id']),
    task_id=int(row['task_id']),
    details=str(row['details']),
    status=cast(LedgerStatus, row['status']),
    created_at=int(row['created_at']),
    updated_at=int(row['updated_at']),
  )


def row_to_decision(row: sqlite3.Row) -> Decision:
  return Decision(
    id=int(row['id']),
    result=str(row['result']),
    rationale=str(row['rationale']),
    status=cast(LedgerStatus, row['status']),
    created_at=int(row['created_at']),
    updated_at=int(row['updated_at']),
  )


def row_to_evidence(row: sqlite3.Row) -> Evidence:
  return Evidence(
    id=int(row['id']),
    process=str(row['process']),
    result=str(row['result']),
    status=cast(LedgerStatus, row['status']),
    created_at=int(row['created_at']),
    updated_at=int(row['updated_at']),
  )


def get_charter(conn: sqlite3.Connection) -> Charter:
  row = conn.execute('SELECT * FROM charter WHERE id = 1').fetchone()
  if row is None:
    raise ProjectError('Charter row does not exist')
  return row_to_charter(row)


def get_stage(conn: sqlite3.Connection, stage_id: int) -> Stage:
  sid = validate_positive_id(stage_id, 'stage id')
  row = conn.execute('SELECT * FROM stage WHERE id = ?', (sid,)).fetchone()
  if row is None:
    raise ProjectError(f'Stage {sid} does not exist')
  return row_to_stage(row)


def get_task(conn: sqlite3.Connection, task_id: int) -> Task:
  tid = validate_positive_id(task_id, 'task id')
  row = conn.execute('SELECT * FROM task WHERE id = ?', (tid,)).fetchone()
  if row is None:
    raise ProjectError(f'Task {tid} does not exist')
  return row_to_task(row)


def get_goal(conn: sqlite3.Connection, goal_id: int) -> Goal:
  gid = validate_positive_id(goal_id, 'goal id')
  row = conn.execute('SELECT * FROM goal WHERE id = ?', (gid,)).fetchone()
  if row is None:
    raise ProjectError(f'Goal {gid} does not exist')
  return row_to_goal(row)


def get_log(conn: sqlite3.Connection, log_id: int) -> Log:
  lid = validate_positive_id(log_id, 'log id')
  row = conn.execute('SELECT * FROM log WHERE id = ?', (lid,)).fetchone()
  if row is None:
    raise ProjectError(f'Log {lid} does not exist')
  return row_to_log(row)


def get_decision(conn: sqlite3.Connection, decision_id: int) -> Decision:
  did = validate_positive_id(decision_id, 'decision id')
  row = conn.execute(
    'SELECT * FROM decision WHERE id = ?', (did,)
  ).fetchone()
  if row is None:
    raise ProjectError(f'Decision {did} does not exist')
  return row_to_decision(row)


def get_evidence(conn: sqlite3.Connection, evidence_id: int) -> Evidence:
  eid = validate_positive_id(evidence_id, 'evidence id')
  row = conn.execute(
    'SELECT * FROM evidence WHERE id = ?', (eid,)
  ).fetchone()
  if row is None:
    raise ProjectError(f'Evidence {eid} does not exist')
  return row_to_evidence(row)


def _load_dep_graph(
  conn: sqlite3.Connection, table: _DepTable
) -> dict[int, tuple[str, tuple[int, ...]]]:
  rows = conn.execute(f'SELECT id, status, depends_on FROM {table}')
  return {
    int(row['id']): (
      str(row['status']),
      decode_int_list(row['depends_on']),
    )
    for row in rows
  }


def _check_deps_exist_and_acyclic(
  graph: Mapping[int, tuple[str, tuple[int, ...]]],
  table: _DepTable,
  self_id: int | None,
  dep_ids: tuple[int, ...],
) -> None:
  label = table.capitalize()
  if self_id is not None and self_id in dep_ids:
    raise ProjectError(f'{label} {self_id} cannot depend on itself')
  missing = [dep_id for dep_id in dep_ids if dep_id not in graph]
  if missing:
    joined = ', '.join(str(i) for i in missing)
    raise ProjectError(f'Missing {table} dependency IDs: {joined}')
  if self_id is None:
    return
  visited: set[int] = set()
  stack = list(dep_ids)
  while stack:
    node = stack.pop()
    if node == self_id:
      raise ProjectError(
        f'{label} {self_id} dependency update would introduce a cycle'
      )
    if node in visited:
      continue
    visited.add(node)
    if node in graph:
      stack.extend(graph[node][1])


def _unmet_transitive_deps(
  graph: Mapping[int, tuple[str, tuple[int, ...]]],
  root_deps: tuple[int, ...],
) -> tuple[tuple[int, str], ...]:
  visited: set[int] = set()
  stack = list(root_deps)
  unmet: list[tuple[int, str]] = []
  while stack:
    node = stack.pop()
    if node in visited:
      continue
    visited.add(node)
    status, next_deps = graph[node]
    if status != 'completed':
      unmet.append((node, status))
    stack.extend(next_deps)
  unmet.sort(key=lambda pair: pair[0])
  return tuple(unmet)


def _active_or_completed_dependents(
  graph: Mapping[int, tuple[str, tuple[int, ...]]],
  source_id: int,
) -> tuple[tuple[int, str], ...]:
  reverse: dict[int, list[int]] = {}
  for node_id, (_, deps) in graph.items():
    for dep_id in deps:
      reverse.setdefault(dep_id, []).append(node_id)
  visited: set[int] = set()
  stack = list(reverse.get(source_id, ()))
  blocked: list[tuple[int, str]] = []
  while stack:
    node = stack.pop()
    if node in visited:
      continue
    visited.add(node)
    status = graph[node][0]
    if status in ('active', 'completed'):
      blocked.append((node, status))
    stack.extend(reverse.get(node, ()))
  blocked.sort(key=lambda pair: pair[0])
  return tuple(blocked)


def _require_deps_completed(
  graph: Mapping[int, tuple[str, tuple[int, ...]]],
  table: _DepTable,
  target_id: int,
  root_deps: tuple[int, ...],
  action: str,
) -> None:
  unmet = _unmet_transitive_deps(graph, root_deps)
  if unmet:
    details = ', '.join(f'{i} ({st})' for i, st in unmet)
    label = table.capitalize()
    raise ProjectError(
      f'Cannot {action} {table} {target_id}: unmet {label.lower()} '
      f'dependencies: {details}'
    )


def _require_no_active_or_completed_dependents(
  graph: Mapping[int, tuple[str, tuple[int, ...]]],
  table: _DepTable,
  source_id: int,
  action: str,
) -> None:
  dependents = _active_or_completed_dependents(graph, source_id)
  if dependents:
    details = ', '.join(f'{i} ({st})' for i, st in dependents)
    raise ProjectError(
      f'Cannot {action} {table} {source_id}: active or completed '
      f'dependent {table}s require it completed: {details}'
    )


def _open_tasks_in_stage(
  conn: sqlite3.Connection, stage_id: int
) -> tuple[tuple[int, str], ...]:
  rows = conn.execute(
    'SELECT id, status FROM task '
    "WHERE stage_id = ? AND status IN ('queued', 'active', 'blocked') "
    'ORDER BY id ASC',
    (stage_id,),
  ).fetchall()
  return tuple((int(r['id']), str(r['status'])) for r in rows)


def _displace_active_task(
  conn: sqlite3.Connection,
  ts: int,
  *,
  exclude_id: int | None = None,
  only_stage_id: int | None = None,
) -> Effect | None:
  row = conn.execute(
    "SELECT id, stage_id FROM task WHERE status = 'active'"
  ).fetchone()
  if row is None:
    return None
  tid = int(row['id'])
  sid = int(row['stage_id'])
  if exclude_id is not None and tid == exclude_id:
    return None
  if only_stage_id is not None and sid != only_stage_id:
    return None
  conn.execute(
    "UPDATE task SET status = 'queued', block_reason = NULL, "
    'updated_at = ? WHERE id = ?',
    (ts, tid),
  )
  return Effect(
    record='task', id=tid, from_status='active', to_status='queued'
  )


def _displace_active_stage(
  conn: sqlite3.Connection, ts: int, *, exclude_id: int | None = None
) -> Effect | None:
  row = conn.execute(
    "SELECT id FROM stage WHERE status = 'active'"
  ).fetchone()
  if row is None:
    return None
  sid = int(row['id'])
  if exclude_id is not None and sid == exclude_id:
    return None
  conn.execute(
    "UPDATE stage SET status = 'queued', updated_at = ? WHERE id = ?",
    (ts, sid),
  )
  return Effect(
    record='stage', id=sid, from_status='active', to_status='queued'
  )


def _maybe_revert_stage_for_open_task(
  conn: sqlite3.Connection,
  stage: Stage,
  ts: int,
  action: str,
) -> Effect | None:
  if stage.status not in ('completed', 'cancelled'):
    return None
  if stage.status == 'completed':
    stage_graph = _load_dep_graph(conn, 'stage')
    _require_no_active_or_completed_dependents(
      stage_graph, 'stage', stage.id, action
    )
  conn.execute(
    "UPDATE stage SET status = 'queued', updated_at = ? WHERE id = ?",
    (ts, stage.id),
  )
  return Effect(
    record='stage',
    id=stage.id,
    from_status=stage.status,
    to_status='queued',
  )


# --- Charter ---


def update_charter(
  conn: sqlite3.Connection,
  *,
  details: str | _UnsetType | None = UNSET,
  reading: Sequence[tuple[str, str]] | _UnsetType = UNSET,
  ref: Sequence[tuple[str, str]] | _UnsetType = UNSET,
  now: int | None = None,
) -> MutationResult[Charter]:
  new_details = (
    UNSET
    if isinstance(details, _UnsetType)
    else normalize_optional_text(
      details, field='details', limit=DETAILS_MAX_LEN, multiline=True
    )
  )
  new_reading: tuple[PathEntry, ...] | _UnsetType = (
    UNSET
    if isinstance(reading, _UnsetType)
    else normalize_path_entries(
      reading, field='reading', max_items=READING_MAX_ITEMS
    )
  )
  new_ref: tuple[PathEntry, ...] | _UnsetType = (
    UNSET
    if isinstance(ref, _UnsetType)
    else normalize_path_entries(ref, field='ref', max_items=REF_MAX_ITEMS)
  )
  with write_tx(conn):
    current = get_charter(conn)
    final_details = (
      current.details
      if isinstance(new_details, _UnsetType)
      else new_details
    )
    final_reading = (
      current.reading
      if isinstance(new_reading, _UnsetType)
      else new_reading
    )
    final_ref = current.ref if isinstance(new_ref, _UnsetType) else new_ref
    if (
      final_details == current.details
      and final_reading == current.reading
      and final_ref == current.ref
    ):
      return MutationResult(record=current, changed=False)
    ts = _ts(now)
    conn.execute(
      'UPDATE charter SET details = ?, reading = ?, ref = ?, '
      'updated_at = ? WHERE id = 1',
      (
        final_details,
        encode_path_entries(final_reading),
        encode_path_entries(final_ref),
        ts,
      ),
    )
    return MutationResult(record=get_charter(conn), changed=True)


# --- Stages ---


def create_stage(
  conn: sqlite3.Connection,
  *,
  name: str,
  details: str | None = None,
  depends_on: Sequence[int] = (),
  reading: Sequence[tuple[str, str]] = (),
  ref: Sequence[tuple[str, str]] = (),
  now: int | None = None,
) -> MutationResult[Stage]:
  clean_name = normalize_required_text(
    name, field='name', limit=NAME_MAX_LEN, multiline=False
  )
  clean_details = normalize_optional_text(
    details, field='details', limit=DETAILS_MAX_LEN, multiline=True
  )
  clean_deps = normalize_dep_ids(depends_on)
  clean_reading = normalize_path_entries(
    reading, field='reading', max_items=READING_MAX_ITEMS
  )
  clean_ref = normalize_path_entries(
    ref, field='ref', max_items=REF_MAX_ITEMS
  )
  with write_tx(conn):
    graph = _load_dep_graph(conn, 'stage')
    _check_deps_exist_and_acyclic(graph, 'stage', None, clean_deps)
    ts = _ts(now)
    cur = conn.execute(
      'INSERT INTO stage '
      '(name, details, status, depends_on, reading, ref, '
      'created_at, updated_at) '
      "VALUES (?, ?, 'queued', ?, ?, ?, ?, ?)",
      (
        clean_name,
        clean_details,
        encode_int_list(clean_deps),
        encode_path_entries(clean_reading),
        encode_path_entries(clean_ref),
        ts,
        ts,
      ),
    )
    assert cur.lastrowid is not None
    return MutationResult(
      record=get_stage(conn, cur.lastrowid), changed=True
    )


def update_stage(
  conn: sqlite3.Connection,
  stage_id: int,
  *,
  name: str | _UnsetType = UNSET,
  details: str | _UnsetType | None = UNSET,
  depends_on: Sequence[int] | _UnsetType = UNSET,
  reading: Sequence[tuple[str, str]] | _UnsetType = UNSET,
  ref: Sequence[tuple[str, str]] | _UnsetType = UNSET,
  now: int | None = None,
) -> MutationResult[Stage]:
  sid = validate_positive_id(stage_id, 'stage id')
  new_name = (
    UNSET
    if isinstance(name, _UnsetType)
    else normalize_required_text(
      name, field='name', limit=NAME_MAX_LEN, multiline=False
    )
  )
  new_details = (
    UNSET
    if isinstance(details, _UnsetType)
    else normalize_optional_text(
      details, field='details', limit=DETAILS_MAX_LEN, multiline=True
    )
  )
  new_deps = (
    UNSET
    if isinstance(depends_on, _UnsetType)
    else normalize_dep_ids(depends_on)
  )
  new_reading = (
    UNSET
    if isinstance(reading, _UnsetType)
    else normalize_path_entries(
      reading, field='reading', max_items=READING_MAX_ITEMS
    )
  )
  new_ref = (
    UNSET
    if isinstance(ref, _UnsetType)
    else normalize_path_entries(ref, field='ref', max_items=REF_MAX_ITEMS)
  )
  with write_tx(conn):
    current = get_stage(conn, sid)
    final_name = (
      current.name if isinstance(new_name, _UnsetType) else new_name
    )
    final_details = (
      current.details
      if isinstance(new_details, _UnsetType)
      else new_details
    )
    final_deps = (
      current.depends_on if isinstance(new_deps, _UnsetType) else new_deps
    )
    final_reading = (
      current.reading
      if isinstance(new_reading, _UnsetType)
      else new_reading
    )
    final_ref = current.ref if isinstance(new_ref, _UnsetType) else new_ref
    if (
      final_name == current.name
      and final_details == current.details
      and final_deps == current.depends_on
      and final_reading == current.reading
      and final_ref == current.ref
    ):
      return MutationResult(record=current, changed=False)
    if final_deps != current.depends_on:
      graph = _load_dep_graph(conn, 'stage')
      _check_deps_exist_and_acyclic(graph, 'stage', sid, final_deps)
      if current.status in ('active', 'completed'):
        _require_deps_completed(graph, 'stage', sid, final_deps, 'update')
    ts = _ts(now)
    conn.execute(
      'UPDATE stage SET name = ?, details = ?, depends_on = ?, '
      'reading = ?, ref = ?, updated_at = ? WHERE id = ?',
      (
        final_name,
        final_details,
        encode_int_list(final_deps),
        encode_path_entries(final_reading),
        encode_path_entries(final_ref),
        ts,
        sid,
      ),
    )
    return MutationResult(record=get_stage(conn, sid), changed=True)


def set_stage_status(
  conn: sqlite3.Connection,
  stage_id: int,
  target: StageStatus,
  *,
  now: int | None = None,
) -> MutationResult[Stage]:
  sid = validate_positive_id(stage_id, 'stage id')
  with write_tx(conn):
    current = get_stage(conn, sid)
    if current.status == target:
      return MutationResult(record=current, changed=False)
    graph = _load_dep_graph(conn, 'stage')
    effects: list[Effect] = []
    ts = _ts(now)

    if current.status == 'completed':
      _require_no_active_or_completed_dependents(
        graph, 'stage', sid, f'set status {target} on'
      )

    if target in ('completed', 'cancelled'):
      open_tasks = _open_tasks_in_stage(conn, sid)
      if open_tasks:
        details = ', '.join(f'{tid} ({st})' for tid, st in open_tasks)
        verb = 'complete' if target == 'completed' else 'cancel'
        raise ProjectError(
          f'Cannot {verb} stage {sid}: open tasks remain: {details}'
        )

    if target in ('active', 'completed'):
      verb = 'activate' if target == 'active' else 'complete'
      _require_deps_completed(
        graph, 'stage', sid, current.depends_on, verb
      )

    if target == 'active':
      disp_task = _displace_active_task(conn, ts)
      if disp_task is not None:
        effects.append(disp_task)
      disp_stage = _displace_active_stage(conn, ts, exclude_id=sid)
      if disp_stage is not None:
        effects.append(disp_stage)
    elif target == 'queued' and current.status == 'active':
      disp_task = _displace_active_task(conn, ts, only_stage_id=sid)
      if disp_task is not None:
        effects.append(disp_task)

    conn.execute(
      'UPDATE stage SET status = ?, updated_at = ? WHERE id = ?',
      (target, ts, sid),
    )
    return MutationResult(
      record=get_stage(conn, sid), changed=True, effects=tuple(effects)
    )


# --- Tasks ---


def create_task(
  conn: sqlite3.Connection,
  *,
  stage_id: int,
  kind: str,
  name: str,
  allowed_kinds: Sequence[str],
  details: str | None = None,
  depends_on: Sequence[int] = (),
  tags: Sequence[str] = (),
  reading: Sequence[tuple[str, str]] = (),
  ref: Sequence[tuple[str, str]] = (),
  now: int | None = None,
) -> MutationResult[Task]:
  sid = validate_positive_id(stage_id, 'stage id')
  clean_kind = validate_task_kind(kind, allowed_kinds)
  clean_name = normalize_required_text(
    name, field='name', limit=NAME_MAX_LEN, multiline=False
  )
  clean_details = normalize_optional_text(
    details, field='details', limit=DETAILS_MAX_LEN, multiline=True
  )
  clean_deps = normalize_dep_ids(depends_on)
  clean_tags = normalize_tags(tags)
  clean_reading = normalize_path_entries(
    reading, field='reading', max_items=READING_MAX_ITEMS
  )
  clean_ref = normalize_path_entries(
    ref, field='ref', max_items=REF_MAX_ITEMS
  )
  with write_tx(conn):
    stage = get_stage(conn, sid)
    task_graph = _load_dep_graph(conn, 'task')
    _check_deps_exist_and_acyclic(task_graph, 'task', None, clean_deps)
    ts = _ts(now)
    effects: list[Effect] = []
    stage_eff = _maybe_revert_stage_for_open_task(
      conn, stage, ts, 'revert'
    )
    if stage_eff is not None:
      effects.append(stage_eff)
    cur = conn.execute(
      'INSERT INTO task '
      '(stage_id, kind, name, details, status, block_reason, depends_on, '
      'tags, reading, ref, created_at, updated_at) '
      "VALUES (?, ?, ?, ?, 'queued', NULL, ?, ?, ?, ?, ?, ?)",
      (
        sid,
        clean_kind,
        clean_name,
        clean_details,
        encode_int_list(clean_deps),
        encode_str_list(clean_tags),
        encode_path_entries(clean_reading),
        encode_path_entries(clean_ref),
        ts,
        ts,
      ),
    )
    assert cur.lastrowid is not None
    return MutationResult(
      record=get_task(conn, cur.lastrowid),
      changed=True,
      effects=tuple(effects),
    )


def update_task(
  conn: sqlite3.Connection,
  task_id: int,
  *,
  allowed_kinds: Sequence[str],
  stage_id: int | _UnsetType = UNSET,
  kind: str | _UnsetType = UNSET,
  name: str | _UnsetType = UNSET,
  details: str | _UnsetType | None = UNSET,
  depends_on: Sequence[int] | _UnsetType = UNSET,
  tags: Sequence[str] | _UnsetType = UNSET,
  reading: Sequence[tuple[str, str]] | _UnsetType = UNSET,
  ref: Sequence[tuple[str, str]] | _UnsetType = UNSET,
  now: int | None = None,
) -> MutationResult[Task]:
  tid = validate_positive_id(task_id, 'task id')
  new_sid = (
    UNSET
    if isinstance(stage_id, _UnsetType)
    else validate_positive_id(stage_id, 'stage id')
  )
  new_kind = (
    UNSET
    if isinstance(kind, _UnsetType)
    else validate_task_kind(kind, allowed_kinds)
  )
  new_name = (
    UNSET
    if isinstance(name, _UnsetType)
    else normalize_required_text(
      name, field='name', limit=NAME_MAX_LEN, multiline=False
    )
  )
  new_details = (
    UNSET
    if isinstance(details, _UnsetType)
    else normalize_optional_text(
      details, field='details', limit=DETAILS_MAX_LEN, multiline=True
    )
  )
  new_deps = (
    UNSET
    if isinstance(depends_on, _UnsetType)
    else normalize_dep_ids(depends_on)
  )
  new_tags = (
    UNSET if isinstance(tags, _UnsetType) else normalize_tags(tags)
  )
  new_reading = (
    UNSET
    if isinstance(reading, _UnsetType)
    else normalize_path_entries(
      reading, field='reading', max_items=READING_MAX_ITEMS
    )
  )
  new_ref = (
    UNSET
    if isinstance(ref, _UnsetType)
    else normalize_path_entries(ref, field='ref', max_items=REF_MAX_ITEMS)
  )
  with write_tx(conn):
    current = get_task(conn, tid)
    final_sid = (
      current.stage_id if isinstance(new_sid, _UnsetType) else new_sid
    )
    final_kind = (
      current.kind if isinstance(new_kind, _UnsetType) else new_kind
    )
    final_name = (
      current.name if isinstance(new_name, _UnsetType) else new_name
    )
    final_details = (
      current.details
      if isinstance(new_details, _UnsetType)
      else new_details
    )
    final_deps = (
      current.depends_on if isinstance(new_deps, _UnsetType) else new_deps
    )
    final_tags = (
      current.tags if isinstance(new_tags, _UnsetType) else new_tags
    )
    final_reading = (
      current.reading
      if isinstance(new_reading, _UnsetType)
      else new_reading
    )
    final_ref = current.ref if isinstance(new_ref, _UnsetType) else new_ref
    if (
      final_sid == current.stage_id
      and final_kind == current.kind
      and final_name == current.name
      and final_details == current.details
      and final_deps == current.depends_on
      and final_tags == current.tags
      and final_reading == current.reading
      and final_ref == current.ref
    ):
      return MutationResult(record=current, changed=False)

    if final_deps != current.depends_on:
      task_graph = _load_dep_graph(conn, 'task')
      _check_deps_exist_and_acyclic(task_graph, 'task', tid, final_deps)
      if current.status in ('active', 'completed'):
        _require_deps_completed(
          task_graph, 'task', tid, final_deps, 'update'
        )

    ts = _ts(now)
    effects: list[Effect] = []
    if final_sid != current.stage_id:
      target_stage = get_stage(conn, final_sid)
      if current.status == 'active':
        stage_graph = _load_dep_graph(conn, 'stage')
        if target_stage.status == 'completed':
          _require_no_active_or_completed_dependents(
            stage_graph, 'stage', target_stage.id, 'activate'
          )
        _require_deps_completed(
          stage_graph,
          'stage',
          target_stage.id,
          target_stage.depends_on,
          'activate',
        )
        disp_stage = _displace_active_stage(
          conn, ts, exclude_id=target_stage.id
        )
        if disp_stage is not None:
          effects.append(disp_stage)
        if target_stage.status != 'active':
          conn.execute(
            "UPDATE stage SET status = 'active', updated_at = ? "
            'WHERE id = ?',
            (ts, target_stage.id),
          )
          effects.append(
            Effect(
              record='stage',
              id=target_stage.id,
              from_status=target_stage.status,
              to_status='active',
            )
          )
      elif current.status in ('queued', 'blocked'):
        stage_eff = _maybe_revert_stage_for_open_task(
          conn, target_stage, ts, 'revert'
        )
        if stage_eff is not None:
          effects.append(stage_eff)

    conn.execute(
      'UPDATE task SET stage_id = ?, kind = ?, name = ?, details = ?, '
      'depends_on = ?, tags = ?, reading = ?, ref = ?, updated_at = ? '
      'WHERE id = ?',
      (
        final_sid,
        final_kind,
        final_name,
        final_details,
        encode_int_list(final_deps),
        encode_str_list(final_tags),
        encode_path_entries(final_reading),
        encode_path_entries(final_ref),
        ts,
        tid,
      ),
    )
    return MutationResult(
      record=get_task(conn, tid), changed=True, effects=tuple(effects)
    )


def set_task_status(
  conn: sqlite3.Connection,
  task_id: int,
  target: WorkStatus,
  *,
  reason: str | None = None,
  now: int | None = None,
) -> MutationResult[Task]:
  tid = validate_positive_id(task_id, 'task id')
  clean_reason: str | None = None
  if target == 'blocked':
    if reason is None:
      raise ProjectError('block_reason is required when blocking a task')
    clean_reason = normalize_required_text(
      reason, field='reason', limit=LEDGER_MAX_LEN, multiline=True
    )
  with write_tx(conn):
    current = get_task(conn, tid)
    if current.status == target and (
      target != 'blocked' or current.block_reason == clean_reason
    ):
      return MutationResult(record=current, changed=False)

    task_graph = _load_dep_graph(conn, 'task')
    stage = get_stage(conn, current.stage_id)
    effects: list[Effect] = []
    ts = _ts(now)

    if current.status == 'completed':
      _require_no_active_or_completed_dependents(
        task_graph, 'task', tid, f'set status {target} on'
      )

    if target in ('active', 'completed'):
      verb = 'activate' if target == 'active' else 'complete'
      _require_deps_completed(
        task_graph, 'task', tid, current.depends_on, verb
      )

    if target == 'active':
      if stage.status != 'active':
        stage_graph = _load_dep_graph(conn, 'stage')
        if stage.status == 'completed':
          _require_no_active_or_completed_dependents(
            stage_graph, 'stage', stage.id, 'activate'
          )
        _require_deps_completed(
          stage_graph, 'stage', stage.id, stage.depends_on, 'activate'
        )
      disp_task = _displace_active_task(conn, ts, exclude_id=tid)
      if disp_task is not None:
        effects.append(disp_task)
      if stage.status != 'active':
        disp_stage = _displace_active_stage(conn, ts, exclude_id=stage.id)
        if disp_stage is not None:
          effects.append(disp_stage)
        conn.execute(
          "UPDATE stage SET status = 'active', updated_at = ? "
          'WHERE id = ?',
          (ts, stage.id),
        )
        effects.append(
          Effect(
            record='stage',
            id=stage.id,
            from_status=stage.status,
            to_status='active',
          )
        )
    elif target in ('queued', 'blocked'):
      stage_eff = _maybe_revert_stage_for_open_task(
        conn, stage, ts, 'revert'
      )
      if stage_eff is not None:
        effects.append(stage_eff)

    conn.execute(
      'UPDATE task SET status = ?, block_reason = ?, updated_at = ? '
      'WHERE id = ?',
      (target, clean_reason, ts, tid),
    )
    return MutationResult(
      record=get_task(conn, tid), changed=True, effects=tuple(effects)
    )


# --- Goals ---


def create_goal(
  conn: sqlite3.Connection, *, text: str, now: int | None = None
) -> MutationResult[Goal]:
  clean_text = normalize_required_text(
    text, field='text', limit=GOAL_TEXT_MAX_LEN, multiline=True
  )
  with write_tx(conn):
    ts = _ts(now)
    cur = conn.execute(
      'INSERT INTO goal '
      '(text, status, block_reason, created_at, updated_at) '
      "VALUES (?, 'queued', NULL, ?, ?)",
      (clean_text, ts, ts),
    )
    assert cur.lastrowid is not None
    return MutationResult(
      record=get_goal(conn, cur.lastrowid), changed=True
    )


def update_goal(
  conn: sqlite3.Connection,
  goal_id: int,
  *,
  text: str | _UnsetType = UNSET,
  now: int | None = None,
) -> MutationResult[Goal]:
  gid = validate_positive_id(goal_id, 'goal id')
  new_text = (
    UNSET
    if isinstance(text, _UnsetType)
    else normalize_required_text(
      text, field='text', limit=GOAL_TEXT_MAX_LEN, multiline=True
    )
  )
  with write_tx(conn):
    current = get_goal(conn, gid)
    final_text = (
      current.text if isinstance(new_text, _UnsetType) else new_text
    )
    if final_text == current.text:
      return MutationResult(record=current, changed=False)
    ts = _ts(now)
    conn.execute(
      'UPDATE goal SET text = ?, updated_at = ? WHERE id = ?',
      (final_text, ts, gid),
    )
    return MutationResult(record=get_goal(conn, gid), changed=True)


def set_goal_status(
  conn: sqlite3.Connection,
  goal_id: int,
  target: WorkStatus,
  *,
  reason: str | None = None,
  now: int | None = None,
) -> MutationResult[Goal]:
  gid = validate_positive_id(goal_id, 'goal id')
  clean_reason: str | None = None
  if target == 'blocked':
    if reason is None:
      raise ProjectError('block_reason is required when blocking a goal')
    clean_reason = normalize_required_text(
      reason, field='reason', limit=LEDGER_MAX_LEN, multiline=True
    )
  with write_tx(conn):
    current = get_goal(conn, gid)
    if current.status == target and (
      target != 'blocked' or current.block_reason == clean_reason
    ):
      return MutationResult(record=current, changed=False)
    ts = _ts(now)
    effects: list[Effect] = []
    if target == 'active':
      row = conn.execute(
        "SELECT id FROM goal WHERE status = 'active' AND id != ?", (gid,)
      ).fetchone()
      if row is not None:
        other_id = int(row['id'])
        conn.execute(
          "UPDATE goal SET status = 'queued', block_reason = NULL, "
          'updated_at = ? WHERE id = ?',
          (ts, other_id),
        )
        effects.append(
          Effect(
            record='goal',
            id=other_id,
            from_status='active',
            to_status='queued',
          )
        )
    conn.execute(
      'UPDATE goal SET status = ?, block_reason = ?, updated_at = ? '
      'WHERE id = ?',
      (target, clean_reason, ts, gid),
    )
    return MutationResult(
      record=get_goal(conn, gid), changed=True, effects=tuple(effects)
    )


# --- Ledger (log, decision, evidence) ---


def create_log(
  conn: sqlite3.Connection,
  *,
  task_id: int,
  details: str,
  now: int | None = None,
) -> MutationResult[Log]:
  tid = validate_positive_id(task_id, 'task id')
  clean_details = normalize_required_text(
    details, field='details', limit=LEDGER_MAX_LEN, multiline=True
  )
  with write_tx(conn):
    get_task(conn, tid)
    ts = _ts(now)
    cur = conn.execute(
      'INSERT INTO log (task_id, details, status, created_at, updated_at) '
      "VALUES (?, ?, 'active', ?, ?)",
      (tid, clean_details, ts, ts),
    )
    assert cur.lastrowid is not None
    return MutationResult(
      record=get_log(conn, cur.lastrowid), changed=True
    )


def update_log(
  conn: sqlite3.Connection,
  log_id: int,
  *,
  task_id: int | _UnsetType = UNSET,
  details: str | _UnsetType = UNSET,
  now: int | None = None,
) -> MutationResult[Log]:
  lid = validate_positive_id(log_id, 'log id')
  new_tid = (
    UNSET
    if isinstance(task_id, _UnsetType)
    else validate_positive_id(task_id, 'task id')
  )
  new_details = (
    UNSET
    if isinstance(details, _UnsetType)
    else normalize_required_text(
      details, field='details', limit=LEDGER_MAX_LEN, multiline=True
    )
  )
  with write_tx(conn):
    current = get_log(conn, lid)
    final_tid = (
      current.task_id if isinstance(new_tid, _UnsetType) else new_tid
    )
    final_details = (
      current.details
      if isinstance(new_details, _UnsetType)
      else new_details
    )
    if final_tid == current.task_id and final_details == current.details:
      return MutationResult(record=current, changed=False)
    if final_tid != current.task_id:
      get_task(conn, final_tid)
    ts = _ts(now)
    conn.execute(
      'UPDATE log SET task_id = ?, details = ?, updated_at = ? '
      'WHERE id = ?',
      (final_tid, final_details, ts, lid),
    )
    return MutationResult(record=get_log(conn, lid), changed=True)


def create_decision(
  conn: sqlite3.Connection,
  *,
  result: str,
  rationale: str,
  now: int | None = None,
) -> MutationResult[Decision]:
  clean_result = normalize_required_text(
    result, field='result', limit=LEDGER_MAX_LEN, multiline=True
  )
  clean_rationale = normalize_required_text(
    rationale, field='rationale', limit=LEDGER_MAX_LEN, multiline=True
  )
  with write_tx(conn):
    ts = _ts(now)
    cur = conn.execute(
      'INSERT INTO decision '
      '(result, rationale, status, created_at, updated_at) '
      "VALUES (?, ?, 'active', ?, ?)",
      (clean_result, clean_rationale, ts, ts),
    )
    assert cur.lastrowid is not None
    return MutationResult(
      record=get_decision(conn, cur.lastrowid), changed=True
    )


def update_decision(
  conn: sqlite3.Connection,
  decision_id: int,
  *,
  result: str | _UnsetType = UNSET,
  rationale: str | _UnsetType = UNSET,
  now: int | None = None,
) -> MutationResult[Decision]:
  did = validate_positive_id(decision_id, 'decision id')
  new_result = (
    UNSET
    if isinstance(result, _UnsetType)
    else normalize_required_text(
      result, field='result', limit=LEDGER_MAX_LEN, multiline=True
    )
  )
  new_rationale = (
    UNSET
    if isinstance(rationale, _UnsetType)
    else normalize_required_text(
      rationale, field='rationale', limit=LEDGER_MAX_LEN, multiline=True
    )
  )
  with write_tx(conn):
    current = get_decision(conn, did)
    final_result = (
      current.result if isinstance(new_result, _UnsetType) else new_result
    )
    final_rationale = (
      current.rationale
      if isinstance(new_rationale, _UnsetType)
      else new_rationale
    )
    if (
      final_result == current.result
      and final_rationale == current.rationale
    ):
      return MutationResult(record=current, changed=False)
    ts = _ts(now)
    conn.execute(
      'UPDATE decision SET result = ?, rationale = ?, updated_at = ? '
      'WHERE id = ?',
      (final_result, final_rationale, ts, did),
    )
    return MutationResult(record=get_decision(conn, did), changed=True)


def create_evidence(
  conn: sqlite3.Connection,
  *,
  process: str,
  result: str,
  now: int | None = None,
) -> MutationResult[Evidence]:
  clean_process = normalize_required_text(
    process, field='process', limit=LEDGER_MAX_LEN, multiline=True
  )
  clean_result = normalize_required_text(
    result, field='result', limit=LEDGER_MAX_LEN, multiline=True
  )
  with write_tx(conn):
    ts = _ts(now)
    cur = conn.execute(
      'INSERT INTO evidence '
      '(process, result, status, created_at, updated_at) '
      "VALUES (?, ?, 'active', ?, ?)",
      (clean_process, clean_result, ts, ts),
    )
    assert cur.lastrowid is not None
    return MutationResult(
      record=get_evidence(conn, cur.lastrowid), changed=True
    )


def update_evidence(
  conn: sqlite3.Connection,
  evidence_id: int,
  *,
  process: str | _UnsetType = UNSET,
  result: str | _UnsetType = UNSET,
  now: int | None = None,
) -> MutationResult[Evidence]:
  eid = validate_positive_id(evidence_id, 'evidence id')
  new_process = (
    UNSET
    if isinstance(process, _UnsetType)
    else normalize_required_text(
      process, field='process', limit=LEDGER_MAX_LEN, multiline=True
    )
  )
  new_result = (
    UNSET
    if isinstance(result, _UnsetType)
    else normalize_required_text(
      result, field='result', limit=LEDGER_MAX_LEN, multiline=True
    )
  )
  with write_tx(conn):
    current = get_evidence(conn, eid)
    final_process = (
      current.process
      if isinstance(new_process, _UnsetType)
      else new_process
    )
    final_result = (
      current.result if isinstance(new_result, _UnsetType) else new_result
    )
    if final_process == current.process and final_result == current.result:
      return MutationResult(record=current, changed=False)
    ts = _ts(now)
    conn.execute(
      'UPDATE evidence SET process = ?, result = ?, updated_at = ? '
      'WHERE id = ?',
      (final_process, final_result, ts, eid),
    )
    return MutationResult(record=get_evidence(conn, eid), changed=True)


def _set_ledger_status(
  conn: sqlite3.Connection,
  table: _LedgerTable,
  record_id: int,
  target: LedgerStatus,
  *,
  now: int | None = None,
) -> bool:
  rid = validate_positive_id(record_id, f'{table} id')
  row = conn.execute(
    f'SELECT status FROM {table} WHERE id = ?', (rid,)
  ).fetchone()
  if row is None:
    raise ProjectError(f'{table.capitalize()} {rid} does not exist')
  if str(row['status']) == target:
    return False
  ts = _ts(now)
  conn.execute(
    f'UPDATE {table} SET status = ?, updated_at = ? WHERE id = ?',
    (target, ts, rid),
  )
  return True


def set_log_status(
  conn: sqlite3.Connection,
  log_id: int,
  target: LedgerStatus,
  *,
  now: int | None = None,
) -> MutationResult[Log]:
  with write_tx(conn):
    changed = _set_ledger_status(conn, 'log', log_id, target, now=now)
    return MutationResult(record=get_log(conn, log_id), changed=changed)


def set_decision_status(
  conn: sqlite3.Connection,
  decision_id: int,
  target: LedgerStatus,
  *,
  now: int | None = None,
) -> MutationResult[Decision]:
  with write_tx(conn):
    changed = _set_ledger_status(
      conn, 'decision', decision_id, target, now=now
    )
    return MutationResult(
      record=get_decision(conn, decision_id), changed=changed
    )


def set_evidence_status(
  conn: sqlite3.Connection,
  evidence_id: int,
  target: LedgerStatus,
  *,
  now: int | None = None,
) -> MutationResult[Evidence]:
  with write_tx(conn):
    changed = _set_ledger_status(
      conn, 'evidence', evidence_id, target, now=now
    )
    return MutationResult(
      record=get_evidence(conn, evidence_id), changed=changed
    )
