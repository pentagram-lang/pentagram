from __future__ import annotations

from pathlib import Path

from proj.records import (
  create_decision,
  create_evidence,
  create_goal,
  create_log,
  create_stage,
  create_task,
  set_decision_status,
  set_evidence_status,
  set_goal_status,
  set_log_status,
  set_stage_status,
  set_task_status,
  update_charter,
  update_stage,
)
from proj.storage import (
  DEFAULT_KIND_NAMES,
  DEFAULT_PAGE_LIMIT,
  connect_memory,
  create_project_db,
  init_charter,
)
from proj.views import (
  HANDOFF_BLOCKED_CAP,
  HANDOFF_DECISIONS_CAP,
  HANDOFF_EVIDENCE_CAP,
  HANDOFF_LOGS_CAP,
  HANDOFF_READY_CAP,
  STAGE_SHOW_TASK_CAP,
  TASK_SHOW_LOG_CAP,
  list_decisions,
  list_evidence,
  list_goals,
  list_logs,
  list_projects,
  list_stages,
  list_tasks,
  read_charter_show,
  read_handoff,
  read_stage_show,
  read_task_show,
)


def test_multihop_topo_order_tie_breaking_readiness_and_filters() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, details='Charter', now=1)
    # Create stages out of dep order: s3 -> s2 -> s1, plus independent s4.
    s1 = create_stage(conn, name='Final', now=2).record
    s2 = create_stage(conn, name='Middle', now=3).record
    s3 = create_stage(conn, name='Root', now=4).record
    s4 = create_stage(conn, name='Peer', now=5).record
    update_stage(conn, s2.id, depends_on=[s3.id], now=6)
    update_stage(conn, s1.id, depends_on=[s2.id], now=7)

    # Topological order: s3 & s4 have indeg 0 (tie-broken by ID ASC),
    # then s2 (indeg becomes 0 after s3 -> id 2 < 4 so 3, 2, 1, 4!).
    stage_rows = list_stages(conn)
    assert [r.stage.id for r in stage_rows] == [s3.id, s2.id, s1.id, s4.id]
    assert [r.ready for r in stage_rows] == [True, False, False, True]
    assert [r.stage.id for r in list_stages(conn, ready_only=True)] == [
      s3.id,
      s4.id,
    ]
    assert list_stages(conn, status='completed') == ()

    # Tasks in s3 and s2 test both task-dep and stage-dep readiness gates.
    t1 = create_task(
      conn,
      stage_id=s3.id,
      kind='build',
      name='T1',
      tags=['core', 'alpha'],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=8,
    ).record
    t2 = create_task(
      conn,
      stage_id=s3.id,
      kind='verify',
      name='T2',
      depends_on=[t1.id],
      tags=['core'],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=9,
    ).record
    t3 = create_task(
      conn,
      stage_id=s2.id,
      kind='build',
      name='T3 in blocked stage',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=10,
    ).record

    all_tasks = list_tasks(conn)
    assert [r.task.id for r in all_tasks] == [t1.id, t2.id, t3.id]
    assert [r.ready for r in all_tasks] == [True, False, False]
    assert [r.task.id for r in list_tasks(conn, ready_only=True)] == [
      t1.id
    ]
    assert [r.task.id for r in list_tasks(conn, stage_id=s2.id)] == [t3.id]
    assert [r.task.id for r in list_tasks(conn, kind='verify')] == [t2.id]
    assert [r.task.id for r in list_tasks(conn, tag='alpha')] == [t1.id]
    assert [r.task.id for r in list_tasks(conn, tag='core')] == [
      t1.id,
      t2.id,
    ]
  finally:
    conn.close()


def test_path_resolution_fragments_symlinks_and_show_child_caps(
  tmp_path: Path,
) -> None:
  (tmp_path / 'exists.md').write_text('ok', encoding='utf-8')
  (tmp_path / 'subdir').mkdir()
  (tmp_path / 'broken-link.md').symlink_to(tmp_path / 'nowhere.md')

  conn = connect_memory()
  try:
    init_charter(conn, details='Charter', now=1)
    update_charter(
      conn,
      reading=[
        ('exists.md', 'From charter'),
        ('exists.md#part-a', 'Fragment A'),
      ],
      ref=[
        ('subdir', 'Existing directory'),
        ('broken-link.md', 'Broken symlink'),
      ],
      now=2,
    )
    c_view = read_charter_show(conn, tmp_path)
    assert [(e.path, e.level, e.status) for e in c_view.reading] == [
      ('exists.md', 'charter', 'ok'),
      ('exists.md#part-a', 'charter', 'ok'),
    ]
    assert [(e.path, e.status) for e in c_view.ref] == [
      ('subdir', 'ok'),
      ('broken-link.md', 'missing'),
    ]

    s1 = create_stage(
      conn,
      name='S1',
      reading=[
        ('exists.md', 'Overridden at stage'),
        ('exists.md#part-b', 'Fragment B'),
      ],
      now=3,
    ).record
    # Create STAGE_SHOW_TASK_CAP + 3 tasks to test cap & total_tasks.
    t_ids: list[int] = []
    for i in range(STAGE_SHOW_TASK_CAP + 3):
      t = create_task(
        conn,
        stage_id=s1.id,
        kind='build',
        name=f'Task {i}',
        reading=[('exists.md', 'Overridden at task')] if i == 0 else (),
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=10 + i,
      ).record
      t_ids.append(t.id)

    s_view = read_stage_show(conn, tmp_path, s1.id)
    assert len(s_view.tasks) == STAGE_SHOW_TASK_CAP
    assert s_view.total_tasks == STAGE_SHOW_TASK_CAP + 3
    assert [(e.path, e.level, e.reason) for e in s_view.reading] == [
      ('exists.md', 'stage', 'Overridden at stage'),
      ('exists.md#part-a', 'charter', 'Fragment A'),
      ('exists.md#part-b', 'stage', 'Fragment B'),
    ]

    # Add TASK_SHOW_LOG_CAP + 2 active logs and 2 cancelled logs.
    for i in range(TASK_SHOW_LOG_CAP + 2):
      create_log(conn, task_id=t_ids[0], details=f'active {i}', now=50 + i)
    for i in range(2):
      lg = create_log(
        conn, task_id=t_ids[0], details=f'cancelled {i}', now=80 + i
      ).record
      set_log_status(conn, lg.id, 'cancelled', now=90 + i)

    t_view = read_task_show(conn, tmp_path, t_ids[0])
    assert len(t_view.logs) == TASK_SHOW_LOG_CAP
    assert t_view.total_logs == TASK_SHOW_LOG_CAP + 2
    assert all(log.status == 'active' for log in t_view.logs)
    assert [(e.path, e.level, e.reason) for e in t_view.reading] == [
      ('exists.md', 'task', 'Overridden at task'),
      ('exists.md#part-a', 'charter', 'Fragment A'),
      ('exists.md#part-b', 'stage', 'Fragment B'),
    ]
  finally:
    conn.close()


def test_goal_and_ledger_list_ordering_filters_and_default_limit() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, now=1)
    s1 = create_stage(conn, name='S1', now=2).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='explore',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=3,
    ).record
    g1 = create_goal(conn, text='G1', now=4).record
    g2 = create_goal(conn, text='G2', now=5).record
    set_goal_status(conn, g2.id, 'active', now=6)
    assert [g.id for g in list_goals(conn)] == [g1.id, g2.id]
    assert [g.id for g in list_goals(conn, status='active')] == [g2.id]

    for i in range(DEFAULT_PAGE_LIMIT + 3):
      create_log(conn, task_id=t1.id, details=f'L{i}', now=10 + i)
      create_decision(conn, result=f'D{i}', rationale=f'R{i}', now=50 + i)
      create_evidence(conn, process=f'P{i}', result=f'E{i}', now=90 + i)

    logs = list_logs(conn)
    assert len(logs) == DEFAULT_PAGE_LIMIT
    assert logs[0].id > logs[-1].id
    assert len(list_decisions(conn)) == DEFAULT_PAGE_LIMIT
    assert len(list_evidence(conn)) == DEFAULT_PAGE_LIMIT
    assert len(list_decisions(conn, limit=3)) == 3
  finally:
    conn.close()


def test_handoff_slices_goal_priority_ready_caps_and_cancelled_exclusion(
  tmp_path: Path,
) -> None:
  conn = connect_memory()
  try:
    init_charter(conn, details='Line 1\nLine 2', now=1)
    # Empty project has no open goal, active stage/task, ready, or ledger.
    h_empty = read_handoff(conn, tmp_path, 'demo')
    assert h_empty.open_goal is None
    assert h_empty.active_stage is None
    assert h_empty.active_task is None
    assert h_empty.ready_stages == ()
    assert h_empty.ready_tasks == ()

    # > HANDOFF_READY_CAP ready stages when no active stage & no open goal.
    stages = [
      create_stage(conn, name=f'S{i}', now=10 + i).record
      for i in range(HANDOFF_READY_CAP + 2)
    ]
    h_stages = read_handoff(conn, tmp_path, 'demo')
    assert len(h_stages.ready_stages) == HANDOFF_READY_CAP
    assert h_stages.total_ready_stages == HANDOFF_READY_CAP + 2
    assert h_stages.ready_tasks == ()

    # Activate stage 0: ready cap & blocked tasks scoped to active stage.
    set_stage_status(conn, stages[0].id, 'active', now=30)
    t_ready = [
      create_task(
        conn,
        stage_id=stages[0].id,
        kind='build',
        name=f'Ready {i}',
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=40 + i,
      ).record
      for i in range(HANDOFF_READY_CAP + 2)
    ]
    for i in range(HANDOFF_BLOCKED_CAP + 2):
      bt = create_task(
        conn,
        stage_id=stages[0].id,
        kind='build',
        name=f'Blocked {i}',
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=60 + i,
      ).record
      set_task_status(
        conn, bt.id, 'blocked', reason=f'Why {i}', now=80 + i
      )
    # Blocked task in a non-active stage must NOT appear in handoff.
    other_bt = create_task(
      conn,
      stage_id=stages[1].id,
      kind='build',
      name='Other stage blocked',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=100,
    ).record
    set_task_status(conn, other_bt.id, 'blocked', reason='Other', now=101)

    h_stage = read_handoff(conn, tmp_path, 'demo')
    assert len(h_stage.ready_tasks) == HANDOFF_READY_CAP
    assert h_stage.total_ready_tasks == HANDOFF_READY_CAP + 2
    assert len(h_stage.blocked_tasks) == HANDOFF_BLOCKED_CAP
    assert h_stage.total_blocked_tasks == HANDOFF_BLOCKED_CAP + 2
    assert all(t.stage_id == stages[0].id for t in h_stage.blocked_tasks)

    # Open goals prioritize active > blocked > queued (updated_at DESC),
    # and suppress ready_tasks/ready_stages.
    g_q1 = create_goal(conn, text='Queued older', now=110).record
    g_q2 = create_goal(conn, text='Queued newer', now=120).record
    g_b1 = create_goal(conn, text='Blocked older', now=115).record
    set_goal_status(conn, g_b1.id, 'blocked', reason='Need A', now=116)
    g_b2 = create_goal(conn, text='Blocked newer', now=117).record
    set_goal_status(conn, g_b2.id, 'blocked', reason='Need B', now=125)
    g_a = create_goal(conn, text='Active goal', now=118).record
    set_goal_status(conn, g_a.id, 'active', now=119)
    assert g_q1.id < g_q2.id

    # Active + cancelled ledger rows: cancelled excluded from slices.
    for i in range(HANDOFF_LOGS_CAP + 2):
      create_log(
        conn, task_id=t_ready[0].id, details=f'log {i}', now=130 + i
      )
    c_log = create_log(
      conn, task_id=t_ready[0].id, details='cancelled log', now=150
    ).record
    set_log_status(conn, c_log.id, 'cancelled', now=151)

    for i in range(HANDOFF_DECISIONS_CAP + 2):
      create_decision(
        conn, result=f'dec {i}', rationale='why', now=160 + i
      )
    c_dec = create_decision(
      conn, result='cancelled dec', rationale='why', now=180
    ).record
    set_decision_status(conn, c_dec.id, 'cancelled', now=181)

    for i in range(HANDOFF_EVIDENCE_CAP + 2):
      create_evidence(conn, process='check', result=f'ev {i}', now=190 + i)
    c_ev = create_evidence(
      conn, process='check', result='cancelled ev', now=210
    ).record
    set_evidence_status(conn, c_ev.id, 'cancelled', now=211)

    h_active = read_handoff(conn, tmp_path, 'demo')
    assert (
      h_active.open_goal is not None and h_active.open_goal.id == g_a.id
    )
    assert h_active.total_open_goals == 5
    assert h_active.ready_tasks == ()
    assert h_active.ready_stages == ()
    assert len(h_active.logs) == HANDOFF_LOGS_CAP
    assert h_active.total_logs == HANDOFF_LOGS_CAP + 2
    assert all(log.status == 'active' for log in h_active.logs)
    assert len(h_active.decisions) == HANDOFF_DECISIONS_CAP
    assert h_active.total_decisions == HANDOFF_DECISIONS_CAP + 2
    assert all(d.status == 'active' for d in h_active.decisions)
    assert len(h_active.evidence) == HANDOFF_EVIDENCE_CAP
    assert h_active.total_evidence == HANDOFF_EVIDENCE_CAP + 2
    assert all(e.status == 'active' for e in h_active.evidence)

    # Completing active goal falls back to newest blocked goal (g_b2).
    set_goal_status(conn, g_a.id, 'completed', now=220)
    h_blk = read_handoff(conn, tmp_path, 'demo')
    assert h_blk.open_goal is not None and h_blk.open_goal.id == g_b2.id

    # Completing blocked goals falls back to newest queued goal (g_q2).
    set_goal_status(conn, g_b1.id, 'completed', now=221)
    set_goal_status(conn, g_b2.id, 'completed', now=222)
    h_q = read_handoff(conn, tmp_path, 'demo')
    assert h_q.open_goal is not None and h_q.open_goal.id == g_q2.id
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
