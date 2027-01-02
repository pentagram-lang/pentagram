from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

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
from proj.storage.tst import ram_tempdir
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


@pytest.fixture
def shm_root() -> Iterator[Path]:
  with ram_tempdir(prefix='proj-render-test-') as root:
    yield root


def test_mutation_formatting_noop_effects_and_goal_sync() -> None:
  assert (
    format_mutation_text('charter', 1, None, changed=False)
    == 'Charter: unchanged'
  )
  assert (
    format_mutation_text('charter', 1, None, changed=True)
    == 'Charter: updated'
  )
  assert format_mutation_text(
    'task',
    5,
    'active',
    changed=True,
    effects=(
      Effect('task', 4, 'active', 'queued'),
      Effect('stage', 2, 'queued', 'active'),
    ),
  ) == (
    'Task 5: active\n'
    'Task 4: queued (was active)\n'
    'Stage 2: active (was queued)'
  )
  assert (
    format_mutation_text('task', 5, 'active', changed=False)
    == 'Task 5: active (unchanged)'
  )
  assert format_mutation_text(
    'goal', 3, 'active', changed=True, harness_sync_project='my proj'
  ) == (
    'Goal 3: active\n'
    'Project plane only; sync the harness goal with '
    "0 proj goal text 'my proj' 3 or 0 proj goal copy 'my proj' 3."
  )
  assert (
    format_mutation_text(
      'goal', 3, 'active', changed=False, harness_sync_project='ctx'
    )
    == 'Goal 3: active (unchanged)'
  )


def test_list_tables_render_exact_multiline_truncation() -> None:
  assert format_project_list(
    (
      ProjectListItem('alpha', 'First line\nSecond line'),
      ProjectListItem('beta', None),
    )
  ) == ('Name   Details\n-----  -----------\nalpha  First line…\nbeta   -')

  conn = connect_memory()
  try:
    init_charter(conn, now=1)
    s1 = create_stage(
      conn, name='Stage A', details='Stage 1\nStage 2', now=12
    ).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='Task 0',
      tags=['t1'],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=20,
    ).record
    set_task_status(conn, t1.id, 'blocked', reason='Blk 1\nBlk 2', now=50)
    create_log(conn, task_id=t1.id, details='Log line 1\nline 2', now=60)
    g1 = create_goal(conn, text='Goal 1\nGoal 2', now=80).record
    set_goal_status(
      conn, g1.id, 'blocked', reason='GBlk 1\nGBlk 2', now=81
    )
    create_decision(
      conn, result='Dec 1\nDec 2', rationale='Rat 1\nRat 2', now=82
    )
    create_evidence(
      conn, process='Proc 1\nProc 2', result='Ev 1\nEv 2', now=83
    )

    assert format_stage_list(list_stages(conn)) == (
      'ID  Status  Ready  Deps  Name     Details\n'
      '--  ------  -----  ----  -------  --------\n'
      '1   queued  yes    -     Stage A  Stage 1…'
    )
    assert format_task_list(list_tasks(conn)) == (
      'ID  Stage  Kind   Status   Ready  Deps  Tags  Name\n'
      '--  -----  -----  -------  -----  ----  ----  ------\n'
      '1   1      build  blocked  no     -     t1    Task 0'
    )
    assert format_goal_list(list_goals(conn)) == (
      'ID  Status   Text     Blocker\n'
      '--  -------  -------  -------\n'
      '1   blocked  Goal 1…  GBlk 1…'
    )
    assert format_log_list(list_logs(conn)) == (
      'ID  Task  Status  Updated  Details\n'
      '--  ----  ------  -------  -----------\n'
      '1   1     active  60       Log line 1…'
    )
    assert format_decision_list(list_decisions(conn)) == (
      'ID  Status  Updated  Result\n'
      '--  ------  -------  ------\n'
      '1   active  82       Dec 1…'
    )
    assert format_evidence_list(list_evidence(conn)) == (
      'ID  Status  Updated  Result\n'
      '--  ------  -------  ------\n'
      '1   active  83       Ev 1…'
    )
  finally:
    conn.close()


def test_show_views_and_json_render_exact_multiline_and_child_caps(
  shm_root: Path,
) -> None:
  (shm_root / 'doc.md').write_text('hi', encoding='utf-8')
  conn = connect_memory()
  try:
    init_charter(conn, details='Charter 1\nCharter 2', now=10)
    update_charter(
      conn,
      reading=[('doc.md', 'Core doc')],
      ref=[('missing.md', 'Missing ref')],
      now=11,
    )
    c_view = read_charter_show(conn, shm_root)
    assert format_charter_show(c_view) == (
      'Details:\n'
      '  Charter 1\n'
      '  Charter 2\n'
      'Created: 10\n'
      'Updated: 11\n'
      '\n'
      'Required reading:\n'
      'Level    Status  Path    Reason\n'
      '-------  ------  ------  --------\n'
      'charter  ok      doc.md  Core doc\n'
      '\n'
      'References:\n'
      'Level    Status   Path        Reason\n'
      '-------  -------  ----------  -----------\n'
      'charter  missing  missing.md  Missing ref'
    )
    assert charter_show_to_json(c_view) == {
      'id': 1,
      'details': 'Charter 1\nCharter 2',
      'reading': [{'path': 'doc.md', 'reason': 'Core doc'}],
      'ref': [{'path': 'missing.md', 'reason': 'Missing ref'}],
      'created_at': 10,
      'updated_at': 11,
      'resolved_reading': [
        {
          'path': 'doc.md',
          'reason': 'Core doc',
          'level': 'charter',
          'status': 'ok',
        }
      ],
      'resolved_ref': [
        {
          'path': 'missing.md',
          'reason': 'Missing ref',
          'level': 'charter',
          'status': 'missing',
        }
      ],
    }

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
    g1 = set_goal_status(
      conn, g1.id, 'blocked', reason='GBlk 1\nGBlk 2', now=81
    ).record
    d1 = create_decision(
      conn, result='Dec 1\nDec 2', rationale='Rat 1\nRat 2', now=82
    ).record
    e1 = create_evidence(
      conn, process='Proc 1\nProc 2', result='Ev 1\nEv 2', now=83
    ).record

    s_view = read_stage_show(conn, shm_root, s1.id)
    assert format_stage_show(s_view, 'my proj') == (
      'ID: 1\n'
      'Name: Stage A\n'
      'Status: queued\n'
      'Ready: yes\n'
      'Deps: -\n'
      'Details:\n'
      '  Stage 1\n'
      '  Stage 2\n'
      'Created: 12\n'
      'Updated: 12\n'
      '\n'
      'Required reading:\n'
      'Level    Status  Path    Reason\n'
      '-------  ------  ------  --------\n'
      'charter  ok      doc.md  Core doc\n'
      '\n'
      'References:\n'
      'Level    Status   Path        Reason\n'
      '-------  -------  ----------  -----------\n'
      'charter  missing  missing.md  Missing ref\n'
      '\n'
      'Tasks:\n'
      + format_task_list(s_view.tasks)
      + f'\nShowing {STAGE_SHOW_TASK_CAP} of {STAGE_SHOW_TASK_CAP + 2} '
      "tasks; run 0 proj task list 'my proj' --stage 1"
    )
    assert stage_show_to_json(s_view)['total_tasks'] == (
      STAGE_SHOW_TASK_CAP + 2
    )

    t_view = read_task_show(conn, shm_root, 1)
    expected_log_lines = '\n'.join(
      f'  Log {log.id} ({log.updated_at}):\n'
      f'    Log {log.id - 1} line 1\n'
      '    line 2'
      for log in t_view.logs
    )
    assert format_task_show(t_view, 'my proj') == (
      'ID: 1\n'
      'Stage: 1\n'
      'Kind: build\n'
      'Name: Task 0\n'
      'Status: blocked\n'
      'Ready: no\n'
      'Deps: -\n'
      'Tags: t1\n'
      'Blocker:\n'
      '  Blk 1\n'
      '  Blk 2\n'
      'Details:\n'
      '  Detail 1\n'
      '  Detail 2\n'
      'Created: 20\n'
      'Updated: 50\n'
      '\n'
      'Required reading:\n'
      'Level    Status  Path    Reason\n'
      '-------  ------  ------  --------\n'
      'charter  ok      doc.md  Core doc\n'
      '\n'
      'References:\n'
      'Level    Status   Path        Reason\n'
      '-------  -------  ----------  -----------\n'
      'charter  missing  missing.md  Missing ref\n'
      '\n'
      'Active logs:\n'
      + expected_log_lines
      + f'\nShowing {TASK_SHOW_LOG_CAP} of {TASK_SHOW_LOG_CAP + 2} '
      "active logs; run 0 proj log list 'my proj' --task 1"
    )
    assert task_show_to_json(t_view)['total_logs'] == TASK_SHOW_LOG_CAP + 2

    assert format_goal_show(g1) == (
      'ID: 1\n'
      'Status: blocked\n'
      'Blocker:\n'
      '  GBlk 1\n'
      '  GBlk 2\n'
      'Text:\n'
      '  Goal 1\n'
      '  Goal 2\n'
      'Created: 80\n'
      'Updated: 81'
    )
    assert format_log_show(list_logs(conn)[0]) == (
      'ID: 10\n'
      'Task: 1\n'
      'Status: active\n'
      'Details:\n'
      '  Log 9 line 1\n'
      '  line 2\n'
      'Created: 69\n'
      'Updated: 69'
    )
    assert format_decision_show(d1) == (
      'ID: 1\n'
      'Status: active\n'
      'Result:\n'
      '  Dec 1\n'
      '  Dec 2\n'
      'Rationale:\n'
      '  Rat 1\n'
      '  Rat 2\n'
      'Created: 82\n'
      'Updated: 82'
    )
    assert format_evidence_show(e1) == (
      'ID: 1\n'
      'Status: active\n'
      'Process:\n'
      '  Proc 1\n'
      '  Proc 2\n'
      'Result:\n'
      '  Ev 1\n'
      '  Ev 2\n'
      'Created: 83\n'
      'Updated: 83'
    )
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
    assert format_history_text(page1) == (
      'Audit 2 (prior state at 14):\n'
      '  details:\n'
      '    Line 1\n'
      '    Line 2\n'
      '  tags: [x, y]\n'
      '  reading:\n'
      '    - b.md — new\n'
      '\n'
      'Showing 1 audit row; more history exists (pass a larger --limit).'
    )
    assert history_to_json(page1) == {
      'items': [
        {
          'audit_id': 2,
          'updated_at': 14,
          'previous': {
            'details': 'Line 1\nLine 2',
            'tags': ['x', 'y'],
            'reading': [{'path': 'b.md', 'reason': 'new'}],
          },
        }
      ],
      'has_more': True,
    }

    page_all = read_history(conn, 'task', t2.id, limit=10)
    assert format_history_text(page_all) == (
      'Audit 2 (prior state at 14):\n'
      '  details:\n'
      '    Line 1\n'
      '    Line 2\n'
      '  tags: [x, y]\n'
      '  reading:\n'
      '    - b.md — new\n'
      '\n'
      'Audit 1 (prior state at 13):\n'
      '  details: -\n'
      '  depends_on: [1]\n'
      '  tags: []\n'
      '  reading: []'
    )
  finally:
    conn.close()


def test_handoff_omits_empty_sections_and_renders_inline_notices(
  shm_root: Path,
) -> None:
  conn = connect_memory()
  try:
    init_charter(conn, now=1)
    assert format_handoff(read_handoff(conn, shm_root, 'empty')) == (
      'Project: empty'
    )

    stages = [
      create_stage(conn, name=f'S{i}', now=2 + i).record
      for i in range(HANDOFF_READY_CAP + 1)
    ]
    assert format_handoff(read_handoff(conn, shm_root, 'my proj')) == (
      'Project: my proj\n'
      '\n'
      'Next ready stages:\n'
      + '\n'.join(
        f'  Stage {i + 1}: S{i}' for i in range(HANDOFF_READY_CAP)
      )
      + f'\nShowing {HANDOFF_READY_CAP} of {HANDOFF_READY_CAP + 1} '
      "ready stages; run 0 proj stage list 'my proj' --ready"
    )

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
    create_decision(conn, result='Dec only', rationale='Why', now=90)
    create_evidence(conn, process='Check', result='Ev only', now=91)

    expected_blocked = '\n'.join(
      f'  Task {HANDOFF_READY_CAP + 2 + i} (build): B{i}\n'
      '    Blocker:\n'
      '      Blk A\n'
      '      Blk B'
      for i in range(HANDOFF_BLOCKED_CAP)
    )
    expected_ready = '\n'.join(
      f'  Task {i + 1} (build): R{i}' for i in range(HANDOFF_READY_CAP)
    )
    assert format_handoff(read_handoff(conn, shm_root, 'my proj')) == (
      'Project: my proj\n'
      '\n'
      'Active stage (1): S0\n'
      '  Deps: -\n'
      '\n'
      'Blocked tasks:\n'
      + expected_blocked
      + f'\nShowing {HANDOFF_BLOCKED_CAP} of {HANDOFF_BLOCKED_CAP + 1} '
      "blocked tasks; run 0 proj task list 'my proj' "
      '--stage 1 --status blocked\n'
      '\n'
      'Next ready tasks:\n'
      + expected_ready
      + f'\nShowing {HANDOFF_READY_CAP} of {HANDOFF_READY_CAP + 1} '
      "ready tasks; run 0 proj task list 'my proj' --stage 1 --ready\n"
      '\n'
      'Active decisions:\n'
      '  Decision 1 (90):\n'
      '    Dec only\n'
      "Rationale omitted; run 0 proj decision show 'my proj' ID\n"
      '\n'
      'Active evidence:\n'
      '  Evidence 1 (91):\n'
      '    Ev only\n'
      "Process omitted; run 0 proj evidence show 'my proj' ID"
    )

    g1 = create_goal(conn, text='G1\nline2', now=92).record
    create_goal(conn, text='G2', now=93)
    set_goal_status(conn, g1.id, 'blocked', reason='Wait\nmore', now=94)
    view = read_handoff(conn, shm_root, 'my proj')
    assert format_handoff(view) == (
      'Project: my proj\n'
      '\n'
      'Open goal (1, blocked):\n'
      '  Text:\n'
      '    G1\n'
      '    line2\n'
      '  Blocker:\n'
      '    Wait\n'
      '    more\n'
      "Showing 1 of 2 open goals; run 0 proj goal list 'my proj'\n"
      '\n'
      'Active stage (1): S0\n'
      '  Deps: -\n'
      '\n'
      'Blocked tasks:\n'
      + expected_blocked
      + f'\nShowing {HANDOFF_BLOCKED_CAP} of {HANDOFF_BLOCKED_CAP + 1} '
      "blocked tasks; run 0 proj task list 'my proj' "
      '--stage 1 --status blocked\n'
      '\n'
      'Active decisions:\n'
      '  Decision 1 (90):\n'
      '    Dec only\n'
      "Rationale omitted; run 0 proj decision show 'my proj' ID\n"
      '\n'
      'Active evidence:\n'
      '  Evidence 1 (91):\n'
      '    Ev only\n'
      "Process omitted; run 0 proj evidence show 'my proj' ID"
    )
    assert handoff_to_json(view)['total_open_goals'] == 2
  finally:
    conn.close()
