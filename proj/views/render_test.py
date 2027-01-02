from __future__ import annotations

from pathlib import Path

from proj.records import (
  Effect,
  create_decision,
  create_evidence,
  create_goal,
  create_log,
  create_stage,
  create_task,
  read_history,
  set_goal_status,
  set_stage_status,
  set_task_status,
  update_charter,
  update_task,
)
from proj.storage import DEFAULT_KIND_NAMES, connect_memory, init_charter
from proj.views import (
  HANDOFF_BLOCKED_CAP,
  HANDOFF_READY_CAP,
  STAGE_SHOW_TASK_CAP,
  TASK_SHOW_LOG_CAP,
  ProjectListItem,
  charter_show_to_json,
  format_charter_show,
  format_decision_list,
  format_decision_show,
  format_evidence_list,
  format_evidence_show,
  format_goal_list,
  format_goal_show,
  format_handoff,
  format_history_text,
  format_log_list,
  format_log_show,
  format_mutation_text,
  format_project_list,
  format_stage_list,
  format_stage_show,
  format_task_list,
  format_task_show,
  handoff_to_json,
  history_to_json,
  list_decisions,
  list_evidence,
  list_goals,
  list_logs,
  list_stages,
  list_tasks,
  read_charter_show,
  read_handoff,
  read_stage_show,
  read_task_show,
  stage_show_to_json,
  task_show_to_json,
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
    'goal', 3, 'active', changed=True, harness_sync_project='my proj'
  )
  assert "0 proj goal text 'my proj' 3" in goal_changed
  assert "0 proj goal copy 'my proj' 3" in goal_changed
  goal_noop = format_mutation_text(
    'goal', 3, 'active', changed=False, harness_sync_project='ctx'
  )
  assert 'harness' not in goal_noop


def test_all_list_and_show_formatters_multiline_and_child_notices(
  tmp_path: Path,
) -> None:
  (tmp_path / 'doc.md').write_text('hi', encoding='utf-8')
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
    init_charter(conn, details='Charter 1\nCharter 2', now=10)
    update_charter(
      conn,
      reading=[('doc.md', 'Core doc')],
      ref=[('missing.md', 'Missing ref')],
      now=11,
    )
    c_view = read_charter_show(conn, tmp_path)
    c_text = format_charter_show(c_view)
    assert 'Charter 1\n  Charter 2' in c_text
    assert 'Required reading:' in c_text
    assert 'References:' in c_text
    assert charter_show_to_json(c_view)['resolved_reading'] == [
      {
        'path': 'doc.md',
        'reason': 'Core doc',
        'level': 'charter',
        'status': 'ok',
      }
    ]

    s1 = create_stage(
      conn, name='Stage A', details='Stage 1\nStage 2', now=12
    ).record
    for i in range(STAGE_SHOW_TASK_CAP + 2):
      create_task(
        conn,
        stage_id=s1.id,
        kind='build',
        name=f'Task {i}',
        details='Detail 1\nDetail 2' if i == 0 else None,
        tags=['t1'] if i == 0 else (),
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=20 + i,
      )
    set_task_status(conn, 1, 'blocked', reason='Blk 1\nBlk 2', now=50)
    for i in range(TASK_SHOW_LOG_CAP + 2):
      create_log(
        conn, task_id=1, details=f'Log {i} line 1\nline 2', now=60 + i
      )
    g1 = create_goal(conn, text='Goal 1\nGoal 2', now=80).record
    set_goal_status(
      conn, g1.id, 'blocked', reason='GBlk 1\nGBlk 2', now=81
    )
    d1 = create_decision(
      conn, result='Dec 1\nDec 2', rationale='Rat 1\nRat 2', now=82
    ).record
    e1 = create_evidence(
      conn, process='Proc 1\nProc 2', result='Ev 1\nEv 2', now=83
    ).record

    # List tables show first line + ellipsis for multiline fields.
    assert 'Stage 1…' in format_stage_list(list_stages(conn))
    assert 'Task 0' in format_task_list(list_tasks(conn))
    g_list = format_goal_list(list_goals(conn))
    assert 'Goal 1…' in g_list and 'GBlk 1…' in g_list
    assert 'Log 9 line 1…' in format_log_list(list_logs(conn))
    assert 'Dec 1…' in format_decision_list(list_decisions(conn))
    assert 'Ev 1…' in format_evidence_list(list_evidence(conn))

    # Show views print full multiline blocks + bounded child notices.
    s_view = read_stage_show(conn, tmp_path, s1.id)
    s_text = format_stage_show(s_view, 'my proj')
    assert 'Stage 1\n  Stage 2' in s_text
    assert (
      f'Showing {STAGE_SHOW_TASK_CAP} of {STAGE_SHOW_TASK_CAP + 2} tasks; '
      f"run 0 proj task list 'my proj' --stage {s1.id}"
    ) in s_text
    assert stage_show_to_json(s_view)['total_tasks'] == (
      STAGE_SHOW_TASK_CAP + 2
    )

    t_view = read_task_show(conn, tmp_path, 1)
    t_text = format_task_show(t_view, 'my proj')
    assert 'Detail 1\n  Detail 2' in t_text
    assert 'Blk 1\n  Blk 2' in t_text
    assert (
      f'Showing {TASK_SHOW_LOG_CAP} of {TASK_SHOW_LOG_CAP + 2} '
      "active logs; run 0 proj log list 'my proj' --task 1"
    ) in t_text
    assert task_show_to_json(t_view)['total_logs'] == TASK_SHOW_LOG_CAP + 2

    g_show = format_goal_show(list_goals(conn)[0])
    assert 'Goal 1\n  Goal 2' in g_show and 'GBlk 1\n  GBlk 2' in g_show
    assert 'Log 9 line 1\n  line 2' in format_log_show(list_logs(conn)[0])
    d_show = format_decision_show(d1)
    assert 'Dec 1\n  Dec 2' in d_show and 'Rat 1\n  Rat 2' in d_show
    e_show = format_evidence_show(e1)
    assert 'Proc 1\n  Proc 2' in e_show and 'Ev 1\n  Ev 2' in e_show
  finally:
    conn.close()


def test_history_formatting_empty_types_and_pagination() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, details='v1\nline2', now=10)
    assert format_history_text(read_history(conn, 'charter', 1)) == (
      'No history.'
    )

    s1 = create_stage(conn, name='S1', now=11).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      tags=['a'],
      reading=[('a.md', 'why')],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=12,
    ).record
    t2 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T2',
      depends_on=[t1.id],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=13,
    ).record
    # Edit 1: clear details (NULL -> non-NULL), tags, reading, depends_on.
    update_task(
      conn,
      t2.id,
      details='Line 1\nLine 2',
      depends_on=[],
      tags=['x', 'y'],
      reading=[('b.md', 'new')],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=14,
    )
    # Edit 2: clear details back to NULL so previous is multiline string.
    update_task(
      conn,
      t2.id,
      details='',
      tags=[],
      reading=[],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=15,
    )

    page1 = read_history(conn, 'task', t2.id, limit=1)
    txt1 = format_history_text(page1)
    assert 'Showing 1 audit row; more history exists' in txt1
    assert 'Line 1\n    Line 2' in txt1
    assert 'tags: [x, y]' in txt1
    assert '- b.md — new' in txt1
    assert history_to_json(page1)['has_more'] is True

    page_all = read_history(conn, 'task', t2.id, limit=10)
    txt_all = format_history_text(page_all)
    assert 'more history exists' not in txt_all
    assert 'details: -' in txt_all
    assert 'depends_on: [1]' in txt_all
    assert 'tags: []' in txt_all
  finally:
    conn.close()


def test_handoff_omits_empty_sections_and_prints_inline_notices(
  tmp_path: Path,
) -> None:
  conn = connect_memory()
  try:
    init_charter(conn, now=1)
    minimal = format_handoff(read_handoff(conn, tmp_path, 'empty'))
    assert minimal == 'Project: empty'

    # Ready stages overflow notice when no active stage & no open goal.
    stages = [
      create_stage(conn, name=f'S{i}', now=2 + i).record
      for i in range(HANDOFF_READY_CAP + 1)
    ]
    r_stages = format_handoff(read_handoff(conn, tmp_path, 'my proj'))
    assert (
      f'Showing {HANDOFF_READY_CAP} of {HANDOFF_READY_CAP + 1} '
      "ready stages; run 0 proj stage list 'my proj' --ready"
    ) in r_stages

    # Active stage: ready tasks + blocked tasks overflow notices.
    set_stage_status(conn, stages[0].id, 'active', now=20)
    for i in range(HANDOFF_READY_CAP + 1):
      create_task(
        conn,
        stage_id=stages[0].id,
        kind='build',
        name=f'R{i}',
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=30 + i,
      )
    for i in range(HANDOFF_BLOCKED_CAP + 1):
      bt = create_task(
        conn,
        stage_id=stages[0].id,
        kind='build',
        name=f'B{i}',
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=50 + i,
      ).record
      set_task_status(
        conn, bt.id, 'blocked', reason='Blk A\nBlk B', now=70 + i
      )
    # Single decision & evidence (< cap) still emit field-omission notices.
    create_decision(conn, result='Dec only', rationale='Why', now=90)
    create_evidence(conn, process='Check', result='Ev only', now=91)

    r_stage = format_handoff(read_handoff(conn, tmp_path, 'my proj'))
    assert (
      f'Showing {HANDOFF_BLOCKED_CAP} of {HANDOFF_BLOCKED_CAP + 1} '
      f"blocked tasks; run 0 proj task list 'my proj' "
      f'--stage {stages[0].id} --status blocked'
    ) in r_stage
    assert (
      f'Showing {HANDOFF_READY_CAP} of {HANDOFF_READY_CAP + 1} '
      f"ready tasks; run 0 proj task list 'my proj' "
      f'--stage {stages[0].id} --ready'
    ) in r_stage
    assert (
      "Rationale omitted; run 0 proj decision show 'my proj' ID" in r_stage
    )
    assert (
      "Process omitted; run 0 proj evidence show 'my proj' ID" in r_stage
    )
    assert 'Showing 1 of' not in r_stage

    # Multiple open goals emit inline count and suppress ready tasks.
    g1 = create_goal(conn, text='G1\nline2', now=92).record
    create_goal(conn, text='G2', now=93)
    set_goal_status(conn, g1.id, 'blocked', reason='Wait\nmore', now=94)
    view = read_handoff(conn, tmp_path, 'my proj')
    rendered = format_handoff(view)
    assert (
      "Showing 1 of 2 open goals; run 0 proj goal list 'my proj'"
      in rendered
    )
    assert 'G1\n    line2' in rendered
    assert 'Wait\n    more' in rendered
    assert 'Next ready tasks:' not in rendered
    assert handoff_to_json(view)['total_open_goals'] == 2
  finally:
    conn.close()
