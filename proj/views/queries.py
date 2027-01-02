from __future__ import annotations

import heapq
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from proj.records import (
  Charter,
  Decision,
  Evidence,
  Goal,
  LedgerStatus,
  Log,
  PathEntry,
  Stage,
  StageStatus,
  Task,
  WorkStatus,
  get_charter,
  get_stage,
  get_task,
  row_to_decision,
  row_to_evidence,
  row_to_goal,
  row_to_log,
  row_to_stage,
  row_to_task,
  validate_page_limit,
  validate_positive_id,
)
from proj.storage import DEFAULT_PAGE_LIMIT, open_project_dbs

STAGE_SHOW_TASK_CAP = 16
TASK_SHOW_LOG_CAP = 8
HANDOFF_BLOCKED_CAP = 8
HANDOFF_READY_CAP = 8
HANDOFF_LOGS_CAP = 8
HANDOFF_DECISIONS_CAP = 4
HANDOFF_EVIDENCE_CAP = 4

EntryLevel = Literal['charter', 'stage', 'task']
FileStatus = Literal['ok', 'missing']


@dataclass(frozen=True, slots=True)
class ProjectListItem:
  name: str
  details: str | None


@dataclass(frozen=True, slots=True)
class ResolvedPathEntry:
  path: str
  reason: str
  level: EntryLevel
  status: FileStatus


@dataclass(frozen=True, slots=True)
class StageRow:
  stage: Stage
  ready: bool


@dataclass(frozen=True, slots=True)
class TaskRow:
  task: Task
  ready: bool


@dataclass(frozen=True, slots=True)
class CharterShowView:
  charter: Charter
  reading: tuple[ResolvedPathEntry, ...]
  ref: tuple[ResolvedPathEntry, ...]


@dataclass(frozen=True, slots=True)
class StageShowView:
  stage: Stage
  ready: bool
  reading: tuple[ResolvedPathEntry, ...]
  ref: tuple[ResolvedPathEntry, ...]
  tasks: tuple[TaskRow, ...]
  total_tasks: int


@dataclass(frozen=True, slots=True)
class TaskShowView:
  task: Task
  ready: bool
  reading: tuple[ResolvedPathEntry, ...]
  ref: tuple[ResolvedPathEntry, ...]
  logs: tuple[Log, ...]
  total_logs: int


@dataclass(frozen=True, slots=True)
class HandoffView:
  project: str
  charter: Charter
  open_goal: Goal | None
  total_open_goals: int
  active_stage: Stage | None
  active_task: Task | None
  reading: tuple[ResolvedPathEntry, ...]
  ref: tuple[ResolvedPathEntry, ...]
  blocked_tasks: tuple[Task, ...]
  total_blocked_tasks: int
  ready_tasks: tuple[Task, ...]
  total_ready_tasks: int
  ready_stages: tuple[Stage, ...]
  total_ready_stages: int
  logs: tuple[Log, ...]
  total_logs: int
  decisions: tuple[Decision, ...]
  total_decisions: int
  evidence: tuple[Evidence, ...]
  total_evidence: int


def _topo_order(
  deps_by_id: Mapping[int, tuple[int, ...]],
) -> tuple[int, ...]:
  indeg: dict[int, int] = {nid: 0 for nid in deps_by_id}
  dependents: dict[int, list[int]] = {nid: [] for nid in deps_by_id}
  for nid, deps in deps_by_id.items():
    for dep in deps:
      if dep in deps_by_id:
        indeg[nid] += 1
        dependents[dep].append(nid)
  heap = [nid for nid, deg in indeg.items() if deg == 0]
  heapq.heapify(heap)
  ordered: list[int] = []
  while heap:
    nid = heapq.heappop(heap)
    ordered.append(nid)
    for child in dependents[nid]:
      indeg[child] -= 1
      if indeg[child] == 0:
        heapq.heappush(heap, child)
  if len(ordered) < len(deps_by_id):
    seen = set(ordered)
    ordered.extend(sorted(nid for nid in deps_by_id if nid not in seen))
  return tuple(ordered)


def _all_transitive_completed(
  status_by_id: Mapping[int, str],
  deps_by_id: Mapping[int, tuple[int, ...]],
  root_deps: tuple[int, ...],
) -> bool:
  visited: set[int] = set()
  stack = list(root_deps)
  while stack:
    node = stack.pop()
    if node in visited:
      continue
    visited.add(node)
    if status_by_id.get(node) != 'completed':
      return False
    stack.extend(deps_by_id.get(node, ()))
  return True


def _has_active_or_completed_dependent(
  status_by_id: Mapping[int, str],
  deps_by_id: Mapping[int, tuple[int, ...]],
  source_id: int,
) -> bool:
  reverse: dict[int, list[int]] = {}
  for nid, deps in deps_by_id.items():
    for dep in deps:
      reverse.setdefault(dep, []).append(nid)
  visited: set[int] = set()
  stack = list(reverse.get(source_id, ()))
  while stack:
    node = stack.pop()
    if node in visited:
      continue
    visited.add(node)
    if status_by_id.get(node) in ('active', 'completed'):
      return True
    stack.extend(reverse.get(node, ()))
  return False


def _stage_ready_map(stages: Mapping[int, Stage]) -> dict[int, bool]:
  status_by_id = {sid: st.status for sid, st in stages.items()}
  deps_by_id = {sid: st.depends_on for sid, st in stages.items()}
  ready: dict[int, bool] = {}
  for sid, st in stages.items():
    if st.status == 'active':
      ready[sid] = True
    elif st.status == 'queued':
      ready[sid] = _all_transitive_completed(
        status_by_id, deps_by_id, st.depends_on
      )
    else:
      ready[sid] = False
  return ready


def _task_ready_map(
  tasks: Mapping[int, Task], stages: Mapping[int, Stage]
) -> dict[int, bool]:
  task_status = {tid: t.status for tid, t in tasks.items()}
  task_deps = {tid: t.depends_on for tid, t in tasks.items()}
  stage_status = {sid: s.status for sid, s in stages.items()}
  stage_deps = {sid: s.depends_on for sid, s in stages.items()}
  ready: dict[int, bool] = {}
  for tid, task in tasks.items():
    if task.status == 'active':
      ready[tid] = True
      continue
    if task.status != 'queued':
      ready[tid] = False
      continue
    if not _all_transitive_completed(
      task_status, task_deps, task.depends_on
    ):
      ready[tid] = False
      continue
    stage = stages.get(task.stage_id)
    if stage is None:
      ready[tid] = False
      continue
    if stage.status == 'active':
      ready[tid] = True
      continue
    if stage.status == 'completed' and _has_active_or_completed_dependent(
      stage_status, stage_deps, stage.id
    ):
      ready[tid] = False
      continue
    ready[tid] = _all_transitive_completed(
      stage_status, stage_deps, stage.depends_on
    )
  return ready


def _file_status(root: Path, path_spec: str) -> FileStatus:
  base = path_spec.partition('#')[0]
  return 'ok' if (root / base).exists() else 'missing'


def resolve_path_entries(
  root: Path,
  layers: Sequence[tuple[EntryLevel, tuple[PathEntry, ...]]],
) -> tuple[ResolvedPathEntry, ...]:
  ordered_paths: list[str] = []
  by_path: dict[str, tuple[EntryLevel, str]] = {}
  for level, entries in layers:
    for entry in entries:
      if entry.path not in by_path:
        ordered_paths.append(entry.path)
      by_path[entry.path] = (level, entry.reason)
  return tuple(
    ResolvedPathEntry(
      path=path,
      reason=by_path[path][1],
      level=by_path[path][0],
      status=_file_status(root, path),
    )
    for path in ordered_paths
  )


def list_projects(root: Path) -> tuple[ProjectListItem, ...]:
  items: list[ProjectListItem] = []
  for name, conn in open_project_dbs(root):
    charter = get_charter(conn)
    items.append(ProjectListItem(name=name, details=charter.details))
  return tuple(items)


def _load_all_stages(conn: sqlite3.Connection) -> dict[int, Stage]:
  rows = conn.execute('SELECT * FROM stage ORDER BY id ASC').fetchall()
  return {int(r['id']): row_to_stage(r) for r in rows}


def _load_all_tasks(conn: sqlite3.Connection) -> dict[int, Task]:
  rows = conn.execute('SELECT * FROM task ORDER BY id ASC').fetchall()
  return {int(r['id']): row_to_task(r) for r in rows}


def list_stages(
  conn: sqlite3.Connection,
  *,
  status: StageStatus | None = None,
  ready_only: bool = False,
) -> tuple[StageRow, ...]:
  stages = _load_all_stages(conn)
  order = _topo_order({sid: s.depends_on for sid, s in stages.items()})
  ready = _stage_ready_map(stages)
  out: list[StageRow] = []
  for sid in order:
    st = stages[sid]
    is_ready = ready[sid]
    if status is not None and st.status != status:
      continue
    if ready_only and not is_ready:
      continue
    out.append(StageRow(stage=st, ready=is_ready))
  return tuple(out)


def list_tasks(
  conn: sqlite3.Connection,
  *,
  stage_id: int | None = None,
  status: WorkStatus | None = None,
  kind: str | None = None,
  tag: str | None = None,
  ready_only: bool = False,
) -> tuple[TaskRow, ...]:
  sid_filter = (
    None
    if stage_id is None
    else validate_positive_id(stage_id, 'stage id')
  )
  stages = _load_all_stages(conn)
  tasks = _load_all_tasks(conn)
  order = _topo_order({tid: t.depends_on for tid, t in tasks.items()})
  ready = _task_ready_map(tasks, stages)
  out: list[TaskRow] = []
  for tid in order:
    task = tasks[tid]
    is_ready = ready[tid]
    if sid_filter is not None and task.stage_id != sid_filter:
      continue
    if status is not None and task.status != status:
      continue
    if kind is not None and task.kind != kind:
      continue
    if tag is not None and tag not in task.tags:
      continue
    if ready_only and not is_ready:
      continue
    out.append(TaskRow(task=task, ready=is_ready))
  return tuple(out)


def list_goals(
  conn: sqlite3.Connection, *, status: WorkStatus | None = None
) -> tuple[Goal, ...]:
  if status is None:
    rows = conn.execute('SELECT * FROM goal ORDER BY id ASC').fetchall()
  else:
    rows = conn.execute(
      'SELECT * FROM goal WHERE status = ? ORDER BY id ASC', (status,)
    ).fetchall()
  return tuple(row_to_goal(r) for r in rows)


def list_logs(
  conn: sqlite3.Connection,
  *,
  task_id: int | None = None,
  status: LedgerStatus | None = None,
  limit: int = DEFAULT_PAGE_LIMIT,
) -> tuple[Log, ...]:
  page_limit = validate_page_limit(limit)
  clauses: list[str] = []
  params: list[int | str] = []
  if task_id is not None:
    clauses.append('task_id = ?')
    params.append(validate_positive_id(task_id, 'task id'))
  if status is not None:
    clauses.append('status = ?')
    params.append(status)
  where = f'WHERE {" AND ".join(clauses)} ' if clauses else ''
  params.append(page_limit)
  rows = conn.execute(
    f'SELECT * FROM log {where}ORDER BY id DESC LIMIT ?', params
  ).fetchall()
  return tuple(row_to_log(r) for r in rows)


def list_decisions(
  conn: sqlite3.Connection,
  *,
  status: LedgerStatus | None = None,
  limit: int = DEFAULT_PAGE_LIMIT,
) -> tuple[Decision, ...]:
  page_limit = validate_page_limit(limit)
  if status is None:
    rows = conn.execute(
      'SELECT * FROM decision ORDER BY id DESC LIMIT ?', (page_limit,)
    ).fetchall()
  else:
    rows = conn.execute(
      'SELECT * FROM decision WHERE status = ? ORDER BY id DESC LIMIT ?',
      (status, page_limit),
    ).fetchall()
  return tuple(row_to_decision(r) for r in rows)


def list_evidence(
  conn: sqlite3.Connection,
  *,
  status: LedgerStatus | None = None,
  limit: int = DEFAULT_PAGE_LIMIT,
) -> tuple[Evidence, ...]:
  page_limit = validate_page_limit(limit)
  if status is None:
    rows = conn.execute(
      'SELECT * FROM evidence ORDER BY id DESC LIMIT ?', (page_limit,)
    ).fetchall()
  else:
    rows = conn.execute(
      'SELECT * FROM evidence WHERE status = ? ORDER BY id DESC LIMIT ?',
      (status, page_limit),
    ).fetchall()
  return tuple(row_to_evidence(r) for r in rows)


def read_charter_show(
  conn: sqlite3.Connection, root: Path
) -> CharterShowView:
  charter = get_charter(conn)
  return CharterShowView(
    charter=charter,
    reading=resolve_path_entries(root, (('charter', charter.reading),)),
    ref=resolve_path_entries(root, (('charter', charter.ref),)),
  )


def read_stage_show(
  conn: sqlite3.Connection, root: Path, stage_id: int
) -> StageShowView:
  stage = get_stage(conn, stage_id)
  charter = get_charter(conn)
  stages = _load_all_stages(conn)
  ready = _stage_ready_map(stages)[stage.id]
  stage_tasks = list_tasks(conn, stage_id=stage.id)
  return StageShowView(
    stage=stage,
    ready=ready,
    reading=resolve_path_entries(
      root, (('charter', charter.reading), ('stage', stage.reading))
    ),
    ref=resolve_path_entries(
      root, (('charter', charter.ref), ('stage', stage.ref))
    ),
    tasks=stage_tasks[:STAGE_SHOW_TASK_CAP],
    total_tasks=len(stage_tasks),
  )


def read_task_show(
  conn: sqlite3.Connection, root: Path, task_id: int
) -> TaskShowView:
  task = get_task(conn, task_id)
  stage = get_stage(conn, task.stage_id)
  charter = get_charter(conn)
  stages = _load_all_stages(conn)
  tasks = _load_all_tasks(conn)
  ready = _task_ready_map(tasks, stages)[task.id]
  total_logs = int(
    conn.execute(
      "SELECT COUNT(*) FROM log WHERE task_id = ? AND status = 'active'",
      (task.id,),
    ).fetchone()[0]
  )
  logs = list_logs(
    conn, task_id=task.id, status='active', limit=TASK_SHOW_LOG_CAP
  )
  return TaskShowView(
    task=task,
    ready=ready,
    reading=resolve_path_entries(
      root,
      (
        ('charter', charter.reading),
        ('stage', stage.reading),
        ('task', task.reading),
      ),
    ),
    ref=resolve_path_entries(
      root,
      (
        ('charter', charter.ref),
        ('stage', stage.ref),
        ('task', task.ref),
      ),
    ),
    logs=logs,
    total_logs=total_logs,
  )


def read_handoff(
  conn: sqlite3.Connection, root: Path, project_name: str
) -> HandoffView:
  charter = get_charter(conn)
  stages = _load_all_stages(conn)
  tasks = _load_all_tasks(conn)

  # Open goals prioritized: active > blocked > queued, newest first.
  open_goal_rows = conn.execute(
    'SELECT * FROM goal '
    "WHERE status IN ('active', 'blocked', 'queued') "
    "ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'blocked' THEN 1 "
    'ELSE 2 END ASC, updated_at DESC, id DESC'
  ).fetchall()
  open_goal = row_to_goal(open_goal_rows[0]) if open_goal_rows else None
  total_open_goals = len(open_goal_rows)

  active_stage = next(
    (s for s in stages.values() if s.status == 'active'), None
  )
  active_task = next(
    (t for t in tasks.values() if t.status == 'active'), None
  )

  reading_layers: list[tuple[EntryLevel, tuple[PathEntry, ...]]] = [
    ('charter', charter.reading)
  ]
  ref_layers: list[tuple[EntryLevel, tuple[PathEntry, ...]]] = [
    ('charter', charter.ref)
  ]
  if active_stage is not None:
    reading_layers.append(('stage', active_stage.reading))
    ref_layers.append(('stage', active_stage.ref))
  if active_task is not None:
    reading_layers.append(('task', active_task.reading))
    ref_layers.append(('task', active_task.ref))

  reading = resolve_path_entries(root, reading_layers)
  ref = resolve_path_entries(root, ref_layers)

  blocked_all: list[Task] = []
  if active_stage is not None:
    blocked_all = [
      t
      for t in tasks.values()
      if t.stage_id == active_stage.id and t.status == 'blocked'
    ]
    blocked_all.sort(key=lambda t: t.id)

  ready_tasks_all: list[Task] = []
  ready_stages_all: list[Stage] = []
  if active_task is None and open_goal is None:
    if active_stage is not None:
      task_rows = list_tasks(
        conn, stage_id=active_stage.id, status='queued', ready_only=True
      )
      ready_tasks_all = [row.task for row in task_rows]
    else:
      stage_rows = list_stages(conn, status='queued', ready_only=True)
      ready_stages_all = [row.stage for row in stage_rows]

  total_logs = int(
    conn.execute(
      "SELECT COUNT(*) FROM log WHERE status = 'active'"
    ).fetchone()[0]
  )
  logs = list_logs(conn, status='active', limit=HANDOFF_LOGS_CAP)

  total_decisions = int(
    conn.execute(
      "SELECT COUNT(*) FROM decision WHERE status = 'active'"
    ).fetchone()[0]
  )
  decisions = list_decisions(
    conn, status='active', limit=HANDOFF_DECISIONS_CAP
  )

  total_evidence = int(
    conn.execute(
      "SELECT COUNT(*) FROM evidence WHERE status = 'active'"
    ).fetchone()[0]
  )
  evidence = list_evidence(
    conn, status='active', limit=HANDOFF_EVIDENCE_CAP
  )

  return HandoffView(
    project=project_name,
    charter=charter,
    open_goal=open_goal,
    total_open_goals=total_open_goals,
    active_stage=active_stage,
    active_task=active_task,
    reading=reading,
    ref=ref,
    blocked_tasks=tuple(blocked_all[:HANDOFF_BLOCKED_CAP]),
    total_blocked_tasks=len(blocked_all),
    ready_tasks=tuple(ready_tasks_all[:HANDOFF_READY_CAP]),
    total_ready_tasks=len(ready_tasks_all),
    ready_stages=tuple(ready_stages_all[:HANDOFF_READY_CAP]),
    total_ready_stages=len(ready_stages_all),
    logs=logs,
    total_logs=total_logs,
    decisions=decisions,
    total_decisions=total_decisions,
    evidence=evidence,
    total_evidence=total_evidence,
  )
