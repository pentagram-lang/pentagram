from __future__ import annotations

import shlex
from collections.abc import Sequence

from proj.records import (
  AuditValue,
  Charter,
  Decision,
  Effect,
  Evidence,
  Goal,
  HistoryPage,
  Log,
  PathEntry,
  RecordName,
  Stage,
  Task,
)
from proj.views.queries import (
  CharterShowView,
  HandoffView,
  ProjectListItem,
  ResolvedPathEntry,
  StageRow,
  StageShowView,
  TaskRow,
  TaskShowView,
)

type JsonScalar = str | int | float | bool | None
type JsonValue = JsonScalar | list[JsonValue] | dict[str, JsonValue]


# --- JSON serializers ---


def path_entries_to_json(
  entries: Sequence[PathEntry],
) -> list[JsonValue]:
  return [{'path': e.path, 'reason': e.reason} for e in entries]


def resolved_entries_to_json(
  entries: Sequence[ResolvedPathEntry],
) -> list[JsonValue]:
  return [
    {
      'path': e.path,
      'reason': e.reason,
      'level': e.level,
      'status': e.status,
    }
    for e in entries
  ]


def charter_to_json(charter: Charter) -> dict[str, JsonValue]:
  return {
    'id': charter.id,
    'details': charter.details,
    'reading': path_entries_to_json(charter.reading),
    'ref': path_entries_to_json(charter.ref),
    'created_at': charter.created_at,
    'updated_at': charter.updated_at,
  }


def stage_to_json(
  stage: Stage, *, ready: bool | None = None
) -> dict[str, JsonValue]:
  data: dict[str, JsonValue] = {
    'id': stage.id,
    'name': stage.name,
    'details': stage.details,
    'status': stage.status,
    'depends_on': list(stage.depends_on),
    'reading': path_entries_to_json(stage.reading),
    'ref': path_entries_to_json(stage.ref),
    'created_at': stage.created_at,
    'updated_at': stage.updated_at,
  }
  if ready is not None:
    data['ready'] = ready
  return data


def task_to_json(
  task: Task, *, ready: bool | None = None
) -> dict[str, JsonValue]:
  data: dict[str, JsonValue] = {
    'id': task.id,
    'stage_id': task.stage_id,
    'kind': task.kind,
    'name': task.name,
    'details': task.details,
    'status': task.status,
    'block_reason': task.block_reason,
    'depends_on': list(task.depends_on),
    'tags': list(task.tags),
    'reading': path_entries_to_json(task.reading),
    'ref': path_entries_to_json(task.ref),
    'created_at': task.created_at,
    'updated_at': task.updated_at,
  }
  if ready is not None:
    data['ready'] = ready
  return data


def goal_to_json(goal: Goal) -> dict[str, JsonValue]:
  return {
    'id': goal.id,
    'text': goal.text,
    'status': goal.status,
    'block_reason': goal.block_reason,
    'created_at': goal.created_at,
    'updated_at': goal.updated_at,
  }


def log_to_json(log: Log) -> dict[str, JsonValue]:
  return {
    'id': log.id,
    'task_id': log.task_id,
    'details': log.details,
    'status': log.status,
    'created_at': log.created_at,
    'updated_at': log.updated_at,
  }


def decision_to_json(dec: Decision) -> dict[str, JsonValue]:
  return {
    'id': dec.id,
    'result': dec.result,
    'rationale': dec.rationale,
    'status': dec.status,
    'created_at': dec.created_at,
    'updated_at': dec.updated_at,
  }


def evidence_to_json(ev: Evidence) -> dict[str, JsonValue]:
  return {
    'id': ev.id,
    'process': ev.process,
    'result': ev.result,
    'status': ev.status,
    'created_at': ev.created_at,
    'updated_at': ev.updated_at,
  }


def effects_to_json(effects: Sequence[Effect]) -> list[JsonValue]:
  return [
    {
      'record': e.record,
      'id': e.id,
      'from': e.from_status,
      'to': e.to_status,
    }
    for e in effects
  ]


def mutation_to_json(
  record_data: dict[str, JsonValue],
  *,
  changed: bool,
  effects: Sequence[Effect] = (),
) -> dict[str, JsonValue]:
  payload = dict(record_data)
  payload['changed'] = changed
  payload['effects'] = effects_to_json(effects)
  return payload


def _audit_val_to_json(value: AuditValue) -> JsonValue:
  if value is None or isinstance(value, (str, int)):
    return value
  if not value:
    return []
  first = value[0]
  if isinstance(first, PathEntry):
    entries: list[JsonValue] = [
      {'path': item.path, 'reason': item.reason}
      for item in value
      if isinstance(item, PathEntry)
    ]
    return entries
  return [item for item in value if isinstance(item, (str, int))]


def history_to_json(page: HistoryPage) -> dict[str, JsonValue]:
  return {
    'items': [
      {
        'audit_id': entry.audit_id,
        'updated_at': entry.updated_at,
        'previous': {
          col: _audit_val_to_json(val)
          for col, val in entry.previous.items()
        },
      }
      for entry in page.items
    ],
    'has_more': page.has_more,
  }


def project_list_to_json(
  items: Sequence[ProjectListItem],
) -> list[JsonValue]:
  return [{'name': item.name, 'details': item.details} for item in items]


def charter_show_to_json(view: CharterShowView) -> dict[str, JsonValue]:
  data = charter_to_json(view.charter)
  data['resolved_reading'] = resolved_entries_to_json(view.reading)
  data['resolved_ref'] = resolved_entries_to_json(view.ref)
  return data


def stage_show_to_json(view: StageShowView) -> dict[str, JsonValue]:
  data = stage_to_json(view.stage, ready=view.ready)
  data['resolved_reading'] = resolved_entries_to_json(view.reading)
  data['resolved_ref'] = resolved_entries_to_json(view.ref)
  data['tasks'] = [
    task_to_json(row.task, ready=row.ready) for row in view.tasks
  ]
  data['total_tasks'] = view.total_tasks
  return data


def task_show_to_json(view: TaskShowView) -> dict[str, JsonValue]:
  data = task_to_json(view.task, ready=view.ready)
  data['resolved_reading'] = resolved_entries_to_json(view.reading)
  data['resolved_ref'] = resolved_entries_to_json(view.ref)
  data['logs'] = [log_to_json(log) for log in view.logs]
  data['total_logs'] = view.total_logs
  return data


def handoff_to_json(view: HandoffView) -> dict[str, JsonValue]:
  return {
    'project': view.project,
    'charter': charter_to_json(view.charter),
    'open_goal': (
      None if view.open_goal is None else goal_to_json(view.open_goal)
    ),
    'total_open_goals': view.total_open_goals,
    'active_stage': (
      None
      if view.active_stage is None
      else stage_to_json(view.active_stage)
    ),
    'active_task': (
      None if view.active_task is None else task_to_json(view.active_task)
    ),
    'reading': resolved_entries_to_json(view.reading),
    'ref': resolved_entries_to_json(view.ref),
    'blocked_tasks': [task_to_json(t) for t in view.blocked_tasks],
    'total_blocked_tasks': view.total_blocked_tasks,
    'ready_tasks': [task_to_json(t) for t in view.ready_tasks],
    'total_ready_tasks': view.total_ready_tasks,
    'ready_stages': [stage_to_json(s) for s in view.ready_stages],
    'total_ready_stages': view.total_ready_stages,
    'logs': [log_to_json(log) for log in view.logs],
    'total_logs': view.total_logs,
    'decisions': [decision_to_json(d) for d in view.decisions],
    'total_decisions': view.total_decisions,
    'evidence': [evidence_to_json(e) for e in view.evidence],
    'total_evidence': view.total_evidence,
  }


# --- Text formatting primitives ---


def _first_line(text: str | None) -> str:
  if text is None:
    return '-'
  lines = text.splitlines()
  if not lines:
    return '-'
  return f'{lines[0]}…' if len(lines) > 1 else lines[0]


def _id_csv(ids: Sequence[int]) -> str:
  return ', '.join(str(i) for i in ids) if ids else '-'


def _str_csv(items: Sequence[str]) -> str:
  return ', '.join(items) if items else '-'


def _format_block(
  label: str, text: str | None, indent: str = ''
) -> list[str]:
  if text is None:
    return [f'{indent}{label}: -']
  lines = text.splitlines()
  if len(lines) <= 1:
    return [f'{indent}{label}: {text}']
  out = [f'{indent}{label}:']
  sub = f'{indent}  '
  for line in lines:
    out.append(f'{sub}{line}' if line else '')
  return out


def _format_table(
  headers: Sequence[str], rows: Sequence[Sequence[str]]
) -> str:
  widths = [len(h) for h in headers]
  for row in rows:
    for i, cell in enumerate(row):
      widths[i] = max(widths[i], len(cell))
  lines = [
    '  '.join(h.ljust(widths[i]) for i, h in enumerate(headers)).rstrip(),
    '  '.join('-' * widths[i] for i in range(len(headers))),
  ]
  for row in rows:
    lines.append(
      '  '.join(
        cell.ljust(widths[i]) for i, cell in enumerate(row)
      ).rstrip()
    )
  return '\n'.join(lines)


def _format_resolved_table(
  entries: Sequence[ResolvedPathEntry],
) -> str:
  return _format_table(
    ('Level', 'Status', 'Path', 'Reason'),
    [(e.level, e.status, e.path, e.reason) for e in entries],
  )


# --- Mutation & history text ---


def format_mutation_text(
  record_name: RecordName,
  record_id: int,
  status: str | None,
  *,
  changed: bool,
  effects: Sequence[Effect] = (),
  harness_sync_project: str | None = None,
) -> str:
  if record_name == 'charter':
    lines = ['Charter: updated' if changed else 'Charter: unchanged']
  else:
    suffix = '' if changed else ' (unchanged)'
    lines = [f'{record_name.capitalize()} {record_id}: {status}{suffix}']
  for eff in effects:
    lines.append(
      f'{eff.record.capitalize()} {eff.id}: '
      f'{eff.to_status} (was {eff.from_status})'
    )
  if harness_sync_project is not None and changed:
    quoted = shlex.quote(harness_sync_project)
    lines.append(
      'Project plane only; sync the harness goal with '
      f'0 proj goal text {quoted} {record_id} or '
      f'0 proj goal copy {quoted} {record_id}.'
    )
  return '\n'.join(lines)


def _format_audit_value(col: str, val: AuditValue) -> list[str]:
  if val is None:
    return [f'  {col}: -']
  if isinstance(val, int):
    return [f'  {col}: {val}']
  if isinstance(val, str):
    return _format_block(col, val, indent='  ')
  if not val:
    return [f'  {col}: []']
  if isinstance(val[0], PathEntry):
    lines = [f'  {col}:']
    for item in val:
      if isinstance(item, PathEntry):
        lines.append(f'    - {item.path} — {item.reason}')
    return lines
  joined = ', '.join(str(item) for item in val)
  return [f'  {col}: [{joined}]']


def format_history_text(page: HistoryPage) -> str:
  if not page.items:
    return 'No history.'
  blocks: list[str] = []
  for entry in page.items:
    lines = [
      f'Audit {entry.audit_id} (prior state at {entry.updated_at}):'
    ]
    for col, val in entry.previous.items():
      lines.extend(_format_audit_value(col, val))
    blocks.append('\n'.join(lines))
  text = '\n\n'.join(blocks)
  if page.has_more:
    count = len(page.items)
    noun = 'row' if count == 1 else 'rows'
    text += (
      f'\n\nShowing {count} audit {noun}; '
      'more history exists (pass a larger --limit).'
    )
  return text


# --- List views ---


def format_project_list(items: Sequence[ProjectListItem]) -> str:
  return _format_table(
    ('Name', 'Details'),
    [(item.name, _first_line(item.details)) for item in items],
  )


def format_stage_list(rows: Sequence[StageRow]) -> str:
  return _format_table(
    ('ID', 'Status', 'Ready', 'Deps', 'Name', 'Details'),
    [
      (
        str(row.stage.id),
        row.stage.status,
        'yes' if row.ready else 'no',
        _id_csv(row.stage.depends_on),
        row.stage.name,
        _first_line(row.stage.details),
      )
      for row in rows
    ],
  )


def format_task_list(rows: Sequence[TaskRow]) -> str:
  return _format_table(
    ('ID', 'Stage', 'Kind', 'Status', 'Ready', 'Deps', 'Tags', 'Name'),
    [
      (
        str(row.task.id),
        str(row.task.stage_id),
        row.task.kind,
        row.task.status,
        'yes' if row.ready else 'no',
        _id_csv(row.task.depends_on),
        _str_csv(row.task.tags),
        row.task.name,
      )
      for row in rows
    ],
  )


def format_goal_list(goals: Sequence[Goal]) -> str:
  return _format_table(
    ('ID', 'Status', 'Text', 'Blocker'),
    [
      (
        str(g.id),
        g.status,
        _first_line(g.text),
        _first_line(g.block_reason),
      )
      for g in goals
    ],
  )


def format_log_list(logs: Sequence[Log]) -> str:
  return _format_table(
    ('ID', 'Task', 'Status', 'Updated', 'Details'),
    [
      (
        str(log.id),
        str(log.task_id),
        log.status,
        str(log.updated_at),
        _first_line(log.details),
      )
      for log in logs
    ],
  )


def format_decision_list(decisions: Sequence[Decision]) -> str:
  return _format_table(
    ('ID', 'Status', 'Updated', 'Result'),
    [
      (str(d.id), d.status, str(d.updated_at), _first_line(d.result))
      for d in decisions
    ],
  )


def format_evidence_list(items: Sequence[Evidence]) -> str:
  return _format_table(
    ('ID', 'Status', 'Updated', 'Result'),
    [
      (str(e.id), e.status, str(e.updated_at), _first_line(e.result))
      for e in items
    ],
  )


# --- Show views ---


def format_charter_show(view: CharterShowView) -> str:
  lines = [
    *_format_block('Details', view.charter.details),
    f'Created: {view.charter.created_at}',
    f'Updated: {view.charter.updated_at}',
  ]
  if view.reading:
    lines.extend(
      ['', 'Required reading:', _format_resolved_table(view.reading)]
    )
  if view.ref:
    lines.extend(['', 'References:', _format_resolved_table(view.ref)])
  return '\n'.join(lines)


def format_stage_show(view: StageShowView, project_name: str) -> str:
  st = view.stage
  lines = [
    f'ID: {st.id}',
    f'Name: {st.name}',
    f'Status: {st.status}',
    f'Ready: {"yes" if view.ready else "no"}',
    f'Deps: {_id_csv(st.depends_on)}',
    *_format_block('Details', st.details),
    f'Created: {st.created_at}',
    f'Updated: {st.updated_at}',
  ]
  if view.reading:
    lines.extend(
      ['', 'Required reading:', _format_resolved_table(view.reading)]
    )
  if view.ref:
    lines.extend(['', 'References:', _format_resolved_table(view.ref)])
  if view.tasks:
    lines.extend(['', 'Tasks:', format_task_list(view.tasks)])
    if view.total_tasks > len(view.tasks):
      quoted = shlex.quote(project_name)
      lines.append(
        f'Showing {len(view.tasks)} of {view.total_tasks} tasks; '
        f'run 0 proj task list {quoted} --stage {st.id}'
      )
  return '\n'.join(lines)


def format_task_show(view: TaskShowView, project_name: str) -> str:
  t = view.task
  lines = [
    f'ID: {t.id}',
    f'Stage: {t.stage_id}',
    f'Kind: {t.kind}',
    f'Name: {t.name}',
    f'Status: {t.status}',
    f'Ready: {"yes" if view.ready else "no"}',
    f'Deps: {_id_csv(t.depends_on)}',
    f'Tags: {_str_csv(t.tags)}',
    *_format_block('Blocker', t.block_reason),
    *_format_block('Details', t.details),
    f'Created: {t.created_at}',
    f'Updated: {t.updated_at}',
  ]
  if view.reading:
    lines.extend(
      ['', 'Required reading:', _format_resolved_table(view.reading)]
    )
  if view.ref:
    lines.extend(['', 'References:', _format_resolved_table(view.ref)])
  if view.logs:
    lines.append('')
    lines.append('Active logs:')
    for log in view.logs:
      lines.append(f'  Log {log.id} ({log.updated_at}):')
      for ln in log.details.splitlines():
        lines.append(f'    {ln}' if ln else '')
    if view.total_logs > len(view.logs):
      quoted = shlex.quote(project_name)
      lines.append(
        f'Showing {len(view.logs)} of {view.total_logs} active logs; '
        f'run 0 proj log list {quoted} --task {t.id}'
      )
  return '\n'.join(lines)


def format_goal_show(goal: Goal) -> str:
  lines = [
    f'ID: {goal.id}',
    f'Status: {goal.status}',
    *_format_block('Blocker', goal.block_reason),
    *_format_block('Text', goal.text),
    f'Created: {goal.created_at}',
    f'Updated: {goal.updated_at}',
  ]
  return '\n'.join(lines)


def format_log_show(log: Log) -> str:
  lines = [
    f'ID: {log.id}',
    f'Task: {log.task_id}',
    f'Status: {log.status}',
    *_format_block('Details', log.details),
    f'Created: {log.created_at}',
    f'Updated: {log.updated_at}',
  ]
  return '\n'.join(lines)


def format_decision_show(dec: Decision) -> str:
  lines = [
    f'ID: {dec.id}',
    f'Status: {dec.status}',
    *_format_block('Result', dec.result),
    *_format_block('Rationale', dec.rationale),
    f'Created: {dec.created_at}',
    f'Updated: {dec.updated_at}',
  ]
  return '\n'.join(lines)


def format_evidence_show(ev: Evidence) -> str:
  lines = [
    f'ID: {ev.id}',
    f'Status: {ev.status}',
    *_format_block('Process', ev.process),
    *_format_block('Result', ev.result),
    f'Created: {ev.created_at}',
    f'Updated: {ev.updated_at}',
  ]
  return '\n'.join(lines)


# --- Handoff view ---


def format_handoff(view: HandoffView) -> str:
  quoted = shlex.quote(view.project)
  sections: list[str] = []

  header = [f'Project: {view.project}']
  if view.charter.details is not None:
    header.extend(_format_block('Charter', view.charter.details))
  sections.append('\n'.join(header))

  if view.open_goal is not None:
    g = view.open_goal
    lines = [
      f'Open goal ({g.id}, {g.status}):',
      *_format_block('Text', g.text, indent='  '),
    ]
    if g.block_reason is not None:
      lines.extend(_format_block('Blocker', g.block_reason, indent='  '))
    if view.total_open_goals > 1:
      lines.append(
        f'Showing 1 of {view.total_open_goals} open goals; '
        f'run 0 proj goal list {quoted}'
      )
    sections.append('\n'.join(lines))

  if view.active_stage is not None:
    st = view.active_stage
    lines = [
      f'Active stage ({st.id}): {st.name}',
      f'  Deps: {_id_csv(st.depends_on)}',
    ]
    if st.details is not None:
      lines.extend(_format_block('Details', st.details, indent='  '))
    sections.append('\n'.join(lines))

  if view.active_task is not None:
    t = view.active_task
    lines = [
      f'Active task ({t.id}, {t.kind}, stage {t.stage_id}): {t.name}',
      f'  Deps: {_id_csv(t.depends_on)}',
      f'  Tags: {_str_csv(t.tags)}',
    ]
    if t.details is not None:
      lines.extend(_format_block('Details', t.details, indent='  '))
    sections.append('\n'.join(lines))

  if view.reading:
    sections.append(
      'Required reading:\n' + _format_resolved_table(view.reading)
    )

  if view.ref:
    sections.append('References:\n' + _format_resolved_table(view.ref))

  if view.blocked_tasks and view.active_stage is not None:
    lines = ['Blocked tasks:']
    for t in view.blocked_tasks:
      lines.append(f'  Task {t.id} ({t.kind}): {t.name}')
      lines.extend(_format_block('Blocker', t.block_reason, indent='    '))
    if view.total_blocked_tasks > len(view.blocked_tasks):
      lines.append(
        f'Showing {len(view.blocked_tasks)} of {view.total_blocked_tasks} '
        f'blocked tasks; run 0 proj task list {quoted} '
        f'--stage {view.active_stage.id} --status blocked'
      )
    sections.append('\n'.join(lines))

  if view.ready_tasks and view.active_stage is not None:
    lines = ['Next ready tasks:']
    for t in view.ready_tasks:
      lines.append(f'  Task {t.id} ({t.kind}): {t.name}')
    if view.total_ready_tasks > len(view.ready_tasks):
      lines.append(
        f'Showing {len(view.ready_tasks)} of {view.total_ready_tasks} '
        f'ready tasks; run 0 proj task list {quoted} '
        f'--stage {view.active_stage.id} --ready'
      )
    sections.append('\n'.join(lines))

  if view.ready_stages:
    lines = ['Next ready stages:']
    for st in view.ready_stages:
      lines.append(f'  Stage {st.id}: {st.name}')
    if view.total_ready_stages > len(view.ready_stages):
      lines.append(
        f'Showing {len(view.ready_stages)} of {view.total_ready_stages} '
        f'ready stages; run 0 proj stage list {quoted} --ready'
      )
    sections.append('\n'.join(lines))

  if view.logs:
    lines = ['Active logs:']
    for log in view.logs:
      lines.append(
        f'  Log {log.id} (task {log.task_id}, {log.updated_at}):'
      )
      for ln in log.details.splitlines():
        lines.append(f'    {ln}' if ln else '')
    if view.total_logs > len(view.logs):
      lines.append(
        f'Showing {len(view.logs)} of {view.total_logs} active logs; '
        f'run 0 proj log list {quoted}'
      )
    sections.append('\n'.join(lines))

  if view.decisions:
    lines = ['Active decisions:']
    for d in view.decisions:
      lines.append(f'  Decision {d.id} ({d.updated_at}):')
      for ln in d.result.splitlines():
        lines.append(f'    {ln}' if ln else '')
    note = f'Rationale omitted; run 0 proj decision show {quoted} ID'
    if view.total_decisions > len(view.decisions):
      lines.append(
        f'Showing {len(view.decisions)} of {view.total_decisions} active '
        f'decisions ({note}); run 0 proj decision list {quoted}'
      )
    else:
      lines.append(note)
    sections.append('\n'.join(lines))

  if view.evidence:
    lines = ['Active evidence:']
    for e in view.evidence:
      lines.append(f'  Evidence {e.id} ({e.updated_at}):')
      for ln in e.result.splitlines():
        lines.append(f'    {ln}' if ln else '')
    note = f'Process omitted; run 0 proj evidence show {quoted} ID'
    if view.total_evidence > len(view.evidence):
      lines.append(
        f'Showing {len(view.evidence)} of {view.total_evidence} active '
        f'evidence ({note}); run 0 proj evidence list {quoted}'
      )
    else:
      lines.append(note)
    sections.append('\n'.join(lines))

  return '\n\n'.join(sections)
