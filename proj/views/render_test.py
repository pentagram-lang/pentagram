from __future__ import annotations

from pathlib import Path

from proj.records import (
  Effect,
  create_decision,
  create_evidence,
  create_log,
  create_stage,
  create_task,
  read_history,
  update_charter,
)
from proj.storage import DEFAULT_KIND_NAMES, connect_memory, init_charter
from proj.views import (
  ProjectListItem,
  format_handoff,
  format_history_text,
  format_mutation_text,
  format_project_list,
  handoff_to_json,
  history_to_json,
  read_handoff,
)


def test_mutation_formatting_noop_effects_and_goal_sync() -> None:
  assert (
    format_mutation_text('charter', 1, None, changed=False)
    == 'Charter: unchanged'
  )
  assert (
    format_mutation_text('charter', 1, None, changed=True)
    == 'Charter: updated'
  )
  text = format_mutation_text(
    'task',
    5,
    'active',
    changed=True,
    effects=(
      Effect('task', 4, 'active', 'queued'),
      Effect('stage', 2, 'queued', 'active'),
    ),
  )
  assert text == (
    'Task 5: active\n'
    'Task 4: queued (was active)\n'
    'Stage 2: active (was queued)'
  )
  assert (
    format_mutation_text('task', 5, 'active', changed=False)
    == 'Task 5: active (unchanged)'
  )
  goal_changed = format_mutation_text(
    'goal', 3, 'active', changed=True, harness_sync_project='ctx'
  )
  assert '0 proj goal text ctx 3' in goal_changed
  assert '0 proj goal copy ctx 3' in goal_changed
  goal_noop = format_mutation_text(
    'goal', 3, 'active', changed=False, harness_sync_project='ctx'
  )
  assert 'harness' not in goal_noop


def test_multiline_list_cells_and_lossless_handoff_and_history(
  tmp_path: Path,
) -> None:
  table = format_project_list(
    (
      ProjectListItem('alpha', 'First line\nSecond line'),
      ProjectListItem('beta', None),
    )
  )
  assert 'First line…' in table
  assert 'Second line' not in table

  conn = connect_memory()
  try:
    init_charter(conn, details='Goal A\nGoal B', now=10)
    update_charter(conn, details='Goal A\nGoal B revised', now=20)
    hist = read_history(conn, 'charter', 1)
    hist_text = format_history_text(hist)
    assert 'Audit 1 (prior state at 10):' in hist_text
    assert 'Goal A' in hist_text
    assert 'Goal B' in hist_text
    hist_json = history_to_json(hist)
    assert hist_json['has_more'] is False

    s1 = create_stage(
      conn, name='S1', details='Stage\nnotes', now=21
    ).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=22,
    ).record
    create_log(
      conn, task_id=t1.id, details='Log line 1\nLog line 2', now=23
    )
    for i in range(5):
      create_decision(
        conn, result=f'Dec {i}', rationale=f'Rat {i}', now=30 + i
      )
      create_evidence(
        conn, process=f'Proc {i}', result=f'Ev {i}', now=40 + i
      )

    view = read_handoff(conn, tmp_path, 'ctx')
    rendered = format_handoff(view)
    assert 'Goal B revised' in rendered
    assert 'Log line 2' in rendered
    assert 'Rationale omitted; run 0 proj decision show ctx ID' in rendered
    assert 'Showing 4 of 5 active decisions' in rendered
    assert 'Process omitted; run 0 proj evidence show ctx ID' in rendered
    assert 'Showing 4 of 5 active evidence' in rendered

    payload = handoff_to_json(view)
    assert payload['project'] == 'ctx'
    assert payload['total_decisions'] == 5
  finally:
    conn.close()
