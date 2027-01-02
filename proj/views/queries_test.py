from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from proj.records import (
  Charter,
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
from proj.storage.tst import ram_tempdir
from proj.views import (
  HANDOFF_BLOCKED_CAP,
  HANDOFF_DECISIONS_CAP,
  HANDOFF_EVIDENCE_CAP,
  HANDOFF_LOGS_CAP,
  HANDOFF_READY_CAP,
  STAGE_SHOW_TASK_CAP,
  TASK_SHOW_LOG_CAP,
  HandoffView,
  ProjectListItem,
  ResolvedPathEntry,
  StageRow,
  TaskRow,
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


@pytest.fixture
def shm_root() -> Iterator[Path]:
  with ram_tempdir(prefix='proj-queries-test-') as root:
    yield root


def test_multihop_topo_order_tie_breaking_readiness_and_filters() -> None:
  conn = connect_memory()
  try:
    init_charter(conn, details='Charter', now=1)
    s1 = create_stage(conn, name='Final', now=2).record
    s2 = create_stage(conn, name='Middle', now=3).record
    s3 = create_stage(conn, name='Root', now=4).record
    s4 = create_stage(conn, name='Peer', now=5).record
    s2 = update_stage(conn, s2.id, depends_on=[s3.id], now=6).record
    s1 = update_stage(conn, s1.id, depends_on=[s2.id], now=7).record

    assert list_stages(conn) == (
      StageRow(stage=s3, ready=True),
      StageRow(stage=s2, ready=False),
      StageRow(stage=s1, ready=False),
      StageRow(stage=s4, ready=True),
    )
    assert list_stages(conn, ready_only=True) == (
      StageRow(stage=s3, ready=True),
      StageRow(stage=s4, ready=True),
    )
    assert list_stages(conn, status='completed') == ()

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

    r1 = TaskRow(task=t1, ready=True)
    r2 = TaskRow(task=t2, ready=False)
    r3 = TaskRow(task=t3, ready=False)
    assert list_tasks(conn) == (r1, r2, r3)
    assert list_tasks(conn, ready_only=True) == (r1,)
    assert list_tasks(conn, stage_id=s2.id) == (r3,)
    assert list_tasks(conn, kind='verify') == (r2,)
    assert list_tasks(conn, tag='alpha') == (r1,)
    assert list_tasks(conn, tag='core') == (r1, r2)
  finally:
    conn.close()


def test_path_resolution_fragments_symlinks_and_show_child_caps(
  shm_root: Path,
) -> None:
  (shm_root / 'exists.md').write_text('ok', encoding='utf-8')
  (shm_root / 'subdir').mkdir()
  (shm_root / 'broken-link.md').symlink_to(shm_root / 'nowhere.md')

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
    c_view = read_charter_show(conn, shm_root)
    assert c_view.reading == (
      ResolvedPathEntry('exists.md', 'From charter', 'charter', 'ok'),
      ResolvedPathEntry('exists.md#part-a', 'Fragment A', 'charter', 'ok'),
    )
    assert c_view.ref == (
      ResolvedPathEntry('subdir', 'Existing directory', 'charter', 'ok'),
      ResolvedPathEntry(
        'broken-link.md', 'Broken symlink', 'charter', 'missing'
      ),
    )

    s1 = create_stage(
      conn,
      name='S1',
      reading=[
        ('exists.md', 'Overridden at stage'),
        ('exists.md#part-b', 'Fragment B'),
      ],
      now=3,
    ).record
    created_tasks = tuple(
      create_task(
        conn,
        stage_id=s1.id,
        kind='build',
        name=f'Task {i}',
        reading=[('exists.md', 'Overridden at task')] if i == 0 else (),
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=10 + i,
      ).record
      for i in range(STAGE_SHOW_TASK_CAP + 3)
    )

    s_view = read_stage_show(conn, shm_root, s1.id)
    assert s_view.total_tasks == STAGE_SHOW_TASK_CAP + 3
    assert s_view.tasks == tuple(
      TaskRow(task=t, ready=True)
      for t in created_tasks[:STAGE_SHOW_TASK_CAP]
    )
    assert s_view.reading == (
      ResolvedPathEntry('exists.md', 'Overridden at stage', 'stage', 'ok'),
      ResolvedPathEntry('exists.md#part-a', 'Fragment A', 'charter', 'ok'),
      ResolvedPathEntry('exists.md#part-b', 'Fragment B', 'stage', 'ok'),
    )

    active_logs = tuple(
      create_log(
        conn,
        task_id=created_tasks[0].id,
        details=f'active {i}',
        now=50 + i,
      ).record
      for i in range(TASK_SHOW_LOG_CAP + 2)
    )
    for i in range(2):
      lg = create_log(
        conn,
        task_id=created_tasks[0].id,
        details=f'cancelled {i}',
        now=80 + i,
      ).record
      set_log_status(conn, lg.id, 'cancelled', now=90 + i)

    t_view = read_task_show(conn, shm_root, created_tasks[0].id)
    assert t_view.total_logs == TASK_SHOW_LOG_CAP + 2
    assert t_view.logs == tuple(reversed(active_logs))[:TASK_SHOW_LOG_CAP]
    assert t_view.reading == (
      ResolvedPathEntry('exists.md', 'Overridden at task', 'task', 'ok'),
      ResolvedPathEntry('exists.md#part-a', 'Fragment A', 'charter', 'ok'),
      ResolvedPathEntry('exists.md#part-b', 'Fragment B', 'stage', 'ok'),
    )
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
    g2 = set_goal_status(conn, g2.id, 'active', now=6).record
    assert list_goals(conn) == (g1, g2)
    assert list_goals(conn, status='active') == (g2,)

    logs = tuple(
      create_log(conn, task_id=t1.id, details=f'L{i}', now=10 + i).record
      for i in range(DEFAULT_PAGE_LIMIT + 3)
    )
    decisions = tuple(
      create_decision(
        conn, result=f'D{i}', rationale=f'R{i}', now=50 + i
      ).record
      for i in range(DEFAULT_PAGE_LIMIT + 3)
    )
    evidence = tuple(
      create_evidence(
        conn, process=f'P{i}', result=f'E{i}', now=90 + i
      ).record
      for i in range(DEFAULT_PAGE_LIMIT + 3)
    )

    assert list_logs(conn) == tuple(reversed(logs))[:DEFAULT_PAGE_LIMIT]
    assert (
      list_decisions(conn)
      == (tuple(reversed(decisions))[:DEFAULT_PAGE_LIMIT])
    )
    assert (
      list_evidence(conn)
      == (tuple(reversed(evidence))[:DEFAULT_PAGE_LIMIT])
    )
    assert list_decisions(conn, limit=3) == tuple(reversed(decisions))[:3]
  finally:
    conn.close()


def test_handoff_empty_ready_stages_and_active_stage_caps(
  shm_root: Path,
) -> None:
  conn = connect_memory()
  try:
    init_charter(conn, details='Line 1\nLine 2', now=1)
    assert read_handoff(conn, shm_root, 'demo') == HandoffView(
      project='demo',
      charter=Charter(
        id=1,
        details='Line 1\nLine 2',
        reading=(),
        ref=(),
        created_at=1,
        updated_at=1,
      ),
      open_goal=None,
      total_open_goals=0,
      active_stage=None,
      active_task=None,
      reading=(),
      ref=(),
      blocked_tasks=(),
      total_blocked_tasks=0,
      ready_tasks=(),
      total_ready_tasks=0,
      ready_stages=(),
      total_ready_stages=0,
      logs=(),
      total_logs=0,
      decisions=(),
      total_decisions=0,
      evidence=(),
      total_evidence=0,
    )

    stages = tuple(
      create_stage(conn, name=f'S{i}', now=10 + i).record
      for i in range(HANDOFF_READY_CAP + 2)
    )
    h_stages = read_handoff(conn, shm_root, 'demo')
    assert (
      h_stages.ready_stages,
      h_stages.total_ready_stages,
      h_stages.ready_tasks,
    ) == (
      stages[:HANDOFF_READY_CAP],
      HANDOFF_READY_CAP + 2,
      (),
    )

    active_stage = set_stage_status(
      conn, stages[0].id, 'active', now=30
    ).record
    ready_tasks = tuple(
      create_task(
        conn,
        stage_id=stages[0].id,
        kind='build',
        name=f'Ready {i}',
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=40 + i,
      ).record
      for i in range(HANDOFF_READY_CAP + 2)
    )
    blocked_tasks = tuple(
      set_task_status(
        conn,
        create_task(
          conn,
          stage_id=stages[0].id,
          kind='build',
          name=f'Blocked {i}',
          allowed_kinds=DEFAULT_KIND_NAMES,
          now=60 + i,
        ).record.id,
        'blocked',
        reason=f'Why {i}',
        now=80 + i,
      ).record
      for i in range(HANDOFF_BLOCKED_CAP + 2)
    )
    other_bt = create_task(
      conn,
      stage_id=stages[1].id,
      kind='build',
      name='Other stage blocked',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=100,
    ).record
    set_task_status(conn, other_bt.id, 'blocked', reason='Other', now=101)

    h_stage = read_handoff(conn, shm_root, 'demo')
    assert h_stage == HandoffView(
      project='demo',
      charter=Charter(
        id=1,
        details='Line 1\nLine 2',
        reading=(),
        ref=(),
        created_at=1,
        updated_at=1,
      ),
      open_goal=None,
      total_open_goals=0,
      active_stage=active_stage,
      active_task=None,
      reading=(),
      ref=(),
      blocked_tasks=blocked_tasks[:HANDOFF_BLOCKED_CAP],
      total_blocked_tasks=HANDOFF_BLOCKED_CAP + 2,
      ready_tasks=ready_tasks[:HANDOFF_READY_CAP],
      total_ready_tasks=HANDOFF_READY_CAP + 2,
      ready_stages=(),
      total_ready_stages=0,
      logs=(),
      total_logs=0,
      decisions=(),
      total_decisions=0,
      evidence=(),
      total_evidence=0,
    )
  finally:
    conn.close()


def test_handoff_open_goal_priority_and_cancelled_ledger_exclusion(
  shm_root: Path,
) -> None:
  conn = connect_memory()
  try:
    init_charter(conn, now=1)
    s1 = create_stage(conn, name='S1', now=2).record
    set_stage_status(conn, s1.id, 'active', now=3)
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=4,
    ).record

    create_goal(conn, text='Queued older', now=10)
    g_q2 = create_goal(conn, text='Queued newer', now=20).record
    g_b1 = set_goal_status(
      conn,
      create_goal(conn, text='Blocked older', now=15).record.id,
      'blocked',
      reason='Need A',
      now=16,
    ).record
    g_b2 = set_goal_status(
      conn,
      create_goal(conn, text='Blocked newer', now=17).record.id,
      'blocked',
      reason='Need B',
      now=25,
    ).record
    g_a = set_goal_status(
      conn,
      create_goal(conn, text='Active goal', now=18).record.id,
      'active',
      now=19,
    ).record

    active_logs = tuple(
      create_log(
        conn, task_id=t1.id, details=f'log {i}', now=30 + i
      ).record
      for i in range(HANDOFF_LOGS_CAP + 2)
    )
    c_log = create_log(
      conn, task_id=t1.id, details='cancelled log', now=50
    ).record
    set_log_status(conn, c_log.id, 'cancelled', now=51)

    active_decisions = tuple(
      create_decision(
        conn, result=f'dec {i}', rationale='why', now=60 + i
      ).record
      for i in range(HANDOFF_DECISIONS_CAP + 2)
    )
    c_dec = create_decision(
      conn, result='cancelled dec', rationale='why', now=80
    ).record
    set_decision_status(conn, c_dec.id, 'cancelled', now=81)

    active_evidence = tuple(
      create_evidence(
        conn, process='check', result=f'ev {i}', now=90 + i
      ).record
      for i in range(HANDOFF_EVIDENCE_CAP + 2)
    )
    c_ev = create_evidence(
      conn, process='check', result='cancelled ev', now=110
    ).record
    set_evidence_status(conn, c_ev.id, 'cancelled', now=111)

    h_active = read_handoff(conn, shm_root, 'demo')
    assert (
      h_active.open_goal,
      h_active.total_open_goals,
      h_active.ready_tasks,
      h_active.ready_stages,
      h_active.logs,
      h_active.total_logs,
      h_active.decisions,
      h_active.total_decisions,
      h_active.evidence,
      h_active.total_evidence,
    ) == (
      g_a,
      5,
      (),
      (),
      tuple(reversed(active_logs))[:HANDOFF_LOGS_CAP],
      HANDOFF_LOGS_CAP + 2,
      tuple(reversed(active_decisions))[:HANDOFF_DECISIONS_CAP],
      HANDOFF_DECISIONS_CAP + 2,
      tuple(reversed(active_evidence))[:HANDOFF_EVIDENCE_CAP],
      HANDOFF_EVIDENCE_CAP + 2,
    )

    set_goal_status(conn, g_a.id, 'completed', now=120)
    assert read_handoff(conn, shm_root, 'demo').open_goal == g_b2

    set_goal_status(conn, g_b1.id, 'completed', now=121)
    set_goal_status(conn, g_b2.id, 'completed', now=122)
    assert read_handoff(conn, shm_root, 'demo').open_goal == g_q2
  finally:
    conn.close()


def test_list_projects_reads_charter_details(shm_root: Path) -> None:
  create_project_db(
    shm_root, name='p1', details='First line\nSecond', now=1
  )
  create_project_db(shm_root, name='p2', now=2)
  assert list_projects(shm_root) == (
    ProjectListItem(name='p1', details='First line\nSecond'),
    ProjectListItem(name='p2', details=None),
  )
