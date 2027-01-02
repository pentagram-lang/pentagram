from __future__ import annotations

from pathlib import Path

from proj.records import (
  create_decision,
  create_evidence,
  create_goal,
  create_log,
  create_stage,
  create_task,
  set_goal_status,
  set_stage_status,
  set_task_status,
  update_charter,
)
from proj.storage import (
  DEFAULT_KIND_NAMES,
  connect_memory,
  create_project_db,
  init_charter,
)
from proj.views import (
  HANDOFF_DECISIONS_CAP,
  HANDOFF_EVIDENCE_CAP,
  HANDOFF_LOGS_CAP,
  list_projects,
  list_stages,
  list_tasks,
  read_handoff,
  read_stage_show,
  read_task_show,
)


def test_topo_order_readiness_and_path_resolution(tmp_path: Path) -> None:
  (tmp_path / 'exists.md').write_text('ok', encoding='utf-8')
  conn = connect_memory()
  try:
    init_charter(conn, details='Charter', now=1)
    update_charter(
      conn,
      reading=[('exists.md', 'From charter')],
      ref=[('missing.md#L1', 'Missing file')],
      now=2,
    )
    s2 = create_stage(conn, name='Later', now=3).record
    s1 = create_stage(
      conn,
      name='First',
      reading=[('exists.md', 'Overridden at stage')],
      now=4,
    ).record
    # Make s2 depend on s1 even though s2 has smaller ID!
    from proj.records import update_stage

    update_stage(conn, s2.id, depends_on=[s1.id], now=5)
    stage_rows = list_stages(conn)
    assert [r.stage.id for r in stage_rows] == [s1.id, s2.id]
    assert [r.ready for r in stage_rows] == [True, False]

    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      reading=[('exists.md', 'Overridden at task')],
      now=6,
    ).record
    t2 = create_task(
      conn,
      stage_id=s1.id,
      kind='verify',
      name='T2',
      depends_on=[t1.id],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=7,
    ).record

    task_rows = list_tasks(conn, ready_only=True)
    assert [r.task.id for r in task_rows] == [t1.id]

    t_view = read_task_show(conn, tmp_path, t1.id)
    assert len(t_view.reading) == 1
    assert t_view.reading[0].level == 'task'
    assert t_view.reading[0].reason == 'Overridden at task'
    assert t_view.reading[0].status == 'ok'
    assert len(t_view.ref) == 1
    assert t_view.ref[0].level == 'charter'
    assert t_view.ref[0].status == 'missing'

    s_view = read_stage_show(conn, tmp_path, s1.id)
    assert s_view.total_tasks == 2
    assert [r.task.id for r in s_view.tasks] == [t1.id, t2.id]
  finally:
    conn.close()


def test_handoff_slices_goal_priority_and_ready_suppression(
  tmp_path: Path,
) -> None:
  conn = connect_memory()
  try:
    init_charter(conn, details='Line 1\nLine 2', now=1)
    s1 = create_stage(conn, name='S1', now=2).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=3,
    ).record

    # No active stage, no goal -> next ready stages shown.
    h0 = read_handoff(conn, tmp_path, 'demo')
    assert [s.id for s in h0.ready_stages] == [s1.id]
    assert h0.ready_tasks == ()

    # Activate stage only -> next ready tasks shown.
    set_stage_status(conn, s1.id, 'active', now=4)
    h1 = read_handoff(conn, tmp_path, 'demo')
    assert h1.active_stage is not None and h1.active_stage.id == s1.id
    assert [t.id for t in h1.ready_tasks] == [t1.id]
    assert h1.ready_stages == ()

    # Add queued + blocked + active goals: active wins, suppresses ready!
    g_q = create_goal(conn, text='Queued goal', now=5).record
    g_b = create_goal(conn, text='Blocked goal', now=6).record
    set_goal_status(conn, g_b.id, 'blocked', reason='Waiting', now=7)
    g_a = create_goal(conn, text='Active goal', now=8).record
    set_goal_status(conn, g_a.id, 'active', now=9)
    assert g_q.id != g_a.id

    for i in range(HANDOFF_LOGS_CAP + 2):
      create_log(conn, task_id=t1.id, details=f'log {i}', now=10 + i)
    for i in range(HANDOFF_DECISIONS_CAP + 2):
      create_decision(conn, result=f'dec {i}', rationale='why', now=30 + i)
    for i in range(HANDOFF_EVIDENCE_CAP + 2):
      create_evidence(conn, process='check', result=f'ev {i}', now=50 + i)

    h2 = read_handoff(conn, tmp_path, 'demo')
    assert h2.open_goal is not None and h2.open_goal.id == g_a.id
    assert h2.total_open_goals == 3
    assert h2.ready_tasks == ()
    assert h2.ready_stages == ()
    assert len(h2.logs) == HANDOFF_LOGS_CAP
    assert h2.total_logs == HANDOFF_LOGS_CAP + 2
    assert len(h2.decisions) == HANDOFF_DECISIONS_CAP
    assert h2.total_decisions == HANDOFF_DECISIONS_CAP + 2
    assert len(h2.evidence) == HANDOFF_EVIDENCE_CAP
    assert h2.total_evidence == HANDOFF_EVIDENCE_CAP + 2

    # Completing active goal falls back to blocked goal before queued goal.
    set_goal_status(conn, g_a.id, 'completed', now=70)
    h3 = read_handoff(conn, tmp_path, 'demo')
    assert h3.open_goal is not None and h3.open_goal.id == g_b.id

    # Activate task and ensure blocked tasks are scoped to active stage.
    t2 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='Blocked T2',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=71,
    ).record
    set_task_status(conn, t2.id, 'blocked', reason='Need spec', now=72)
    set_task_status(conn, t1.id, 'active', now=73)
    h4 = read_handoff(conn, tmp_path, 'demo')
    assert h4.active_task is not None and h4.active_task.id == t1.id
    assert [t.id for t in h4.blocked_tasks] == [t2.id]
  finally:
    conn.close()


def test_list_projects_reads_charter_details(tmp_path: Path) -> None:
  create_project_db(
    tmp_path, name='p1', details='First line\nSecond', now=1
  )
  create_project_db(tmp_path, name='p2', now=2)
  items = list_projects(tmp_path)
  assert [(i.name, i.details) for i in items] == [
    ('p1', 'First line\nSecond'),
    ('p2', None),
  ]
