from __future__ import annotations

import sqlite3

import pytest

from proj.records import (
  AuditEntry,
  Charter,
  Effect,
  Goal,
  HistoryPage,
  MutationResult,
  PathEntry,
  Stage,
  Task,
  create_decision,
  create_evidence,
  create_goal,
  create_log,
  create_stage,
  create_task,
  get_stage,
  get_task,
  read_history,
  set_decision_status,
  set_evidence_status,
  set_goal_status,
  set_log_status,
  set_stage_status,
  set_task_status,
  update_charter,
  update_decision,
  update_evidence,
  update_goal,
  update_log,
  update_stage,
  update_task,
)
from proj.storage import (
  CORE_TABLES,
  DEFAULT_KIND_NAMES,
  ProjectError,
  connect_memory,
  init_charter,
)


def _db() -> sqlite3.Connection:
  conn = connect_memory()
  init_charter(conn, details='Initial charter', now=10)
  return conn


def _audit_counts(conn: sqlite3.Connection) -> dict[str, int]:
  return {
    table: int(
      conn.execute(f'SELECT COUNT(*) FROM {table}_audit').fetchone()[0]
    )
    for table in CORE_TABLES
  }


def test_charter_update_noop_and_history() -> None:
  conn = _db()
  try:
    assert update_charter(
      conn, details='  Initial charter ', now=20
    ) == MutationResult(
      record=Charter(
        id=1,
        details='Initial charter',
        reading=(),
        ref=(),
        created_at=10,
        updated_at=10,
      ),
      changed=False,
    )
    assert read_history(conn, 'charter', 1) == HistoryPage(
      items=(), has_more=False
    )

    assert update_charter(
      conn,
      details='Revised charter',
      reading=[('doc/README.md', 'Standards')],
      now=30,
    ) == MutationResult(
      record=Charter(
        id=1,
        details='Revised charter',
        reading=(PathEntry('doc/README.md', 'Standards'),),
        ref=(),
        created_at=10,
        updated_at=30,
      ),
      changed=True,
    )

    assert update_charter(conn, details='', now=40) == MutationResult(
      record=Charter(
        id=1,
        details=None,
        reading=(PathEntry('doc/README.md', 'Standards'),),
        ref=(),
        created_at=10,
        updated_at=40,
      ),
      changed=True,
    )

    assert read_history(conn, 'charter', 1, limit=1) == HistoryPage(
      items=(
        AuditEntry(
          audit_id=2,
          updated_at=30,
          previous={'details': 'Revised charter'},
        ),
      ),
      has_more=True,
    )
    assert read_history(conn, 'charter', 1, limit=10) == HistoryPage(
      items=(
        AuditEntry(
          audit_id=2,
          updated_at=30,
          previous={'details': 'Revised charter'},
        ),
        AuditEntry(
          audit_id=1,
          updated_at=10,
          previous={'details': 'Initial charter', 'reading': ()},
        ),
      ),
      has_more=False,
    )
  finally:
    conn.close()


def test_task_activation_stage_forcing_block_and_rework_revert() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='Stage 1', now=10).record
    s2 = create_stage(
      conn, name='Stage 2', depends_on=[s1.id], now=11
    ).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='Task 1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=13,
    ).record
    t2 = create_task(
      conn,
      stage_id=s1.id,
      kind='verify',
      name='Task 2',
      depends_on=[t1.id],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=14,
    ).record

    assert set_task_status(
      conn, t1.id, 'active', now=15
    ) == MutationResult(
      record=Task(
        id=1,
        stage_id=1,
        kind='build',
        name='Task 1',
        details=None,
        status='active',
        block_reason=None,
        depends_on=(),
        tags=(),
        reading=(),
        ref=(),
        created_at=13,
        updated_at=15,
      ),
      changed=True,
      effects=(Effect('stage', 1, 'queued', 'active'),),
    )

    assert set_task_status(
      conn, t1.id, 'active', now=16
    ) == MutationResult(
      record=get_task(conn, t1.id),
      changed=False,
    )
    assert _audit_counts(conn)['task'] == 1

    assert set_stage_status(
      conn, s1.id, 'queued', now=18
    ) == MutationResult(
      record=Stage(
        id=1,
        name='Stage 1',
        details=None,
        status='queued',
        depends_on=(),
        reading=(),
        ref=(),
        created_at=10,
        updated_at=18,
      ),
      changed=True,
      effects=(Effect('task', 1, 'active', 'queued'),),
    )

    assert set_task_status(
      conn, t1.id, 'blocked', reason='Wait', now=19
    ) == MutationResult(
      record=Task(
        id=1,
        stage_id=1,
        kind='build',
        name='Task 1',
        details=None,
        status='blocked',
        block_reason='Wait',
        depends_on=(),
        tags=(),
        reading=(),
        ref=(),
        created_at=13,
        updated_at=19,
      ),
      changed=True,
    )
    assert (
      set_task_status(
        conn, t1.id, 'blocked', reason='  Wait  ', now=20
      ).changed
      is False
    )
    assert (
      set_task_status(
        conn, t1.id, 'blocked', reason='Updated wait', now=21
      ).record.block_reason
      == 'Updated wait'
    )
    comp_t1 = set_task_status(conn, t1.id, 'completed', now=22)
    assert (comp_t1.record.status, comp_t1.record.block_reason) == (
      'completed',
      None,
    )

    assert set_task_status(conn, t2.id, 'active', now=23).effects == (
      Effect('stage', 1, 'queued', 'active'),
    )

    with pytest.raises(ProjectError) as open_complete_err:
      set_stage_status(conn, s1.id, 'completed', now=25)
    assert str(open_complete_err.value) == (
      'Cannot complete stage 1: open tasks remain: 2 (active)'
    )
    with pytest.raises(ProjectError) as open_cancel_err:
      set_stage_status(conn, s1.id, 'cancelled', now=25)
    assert str(open_cancel_err.value) == (
      'Cannot cancel stage 1: open tasks remain: 2 (active)'
    )

    set_task_status(conn, t2.id, 'completed', now=26)
    set_stage_status(conn, s1.id, 'completed', now=27)
    t3 = create_task(
      conn,
      stage_id=s2.id,
      kind='build',
      name='Task 3',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=28,
    ).record
    set_task_status(conn, t3.id, 'active', now=29)

    with pytest.raises(ProjectError) as revert_blocked_err:
      create_task(
        conn,
        stage_id=s1.id,
        kind='build',
        name='Late task',
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=30,
      )
    assert str(revert_blocked_err.value) == (
      'Cannot revert stage 1: active or completed dependent stages '
      'require it completed: 2 (active)'
    )

    set_stage_status(conn, s2.id, 'queued', now=31)
    rework = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='Rework',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=32,
    )
    assert rework.effects == (Effect('stage', 1, 'completed', 'queued'),)
    assert get_stage(conn, s1.id).status == 'queued'
  finally:
    conn.close()


def test_multihop_stage_deps_dependents_and_cycles() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='S1', now=1).record
    s2 = create_stage(conn, name='S2', depends_on=[s1.id], now=2).record
    s3 = create_stage(conn, name='S3', depends_on=[s2.id], now=3).record

    with pytest.raises(ProjectError) as unmet_err:
      set_stage_status(conn, s3.id, 'active', now=4)
    assert str(unmet_err.value) == (
      'Cannot activate stage 3: unmet stage dependencies: '
      '1 (queued), 2 (queued)'
    )

    with pytest.raises(ProjectError) as cycle_err:
      update_stage(conn, s1.id, depends_on=[s3.id], now=5)
    assert str(cycle_err.value) == (
      'Stage 1 dependency update would introduce a cycle'
    )

    set_stage_status(conn, s1.id, 'completed', now=6)
    set_stage_status(conn, s2.id, 'completed', now=7)
    set_stage_status(conn, s3.id, 'active', now=8)
    for bad_status, verb in (
      ('queued', 'queue'),
      ('active', 'activate'),
      ('cancelled', 'cancel'),
    ):
      with pytest.raises(ProjectError) as dep_err:
        set_stage_status(conn, s1.id, bad_status, now=9)
      assert str(dep_err.value) == (
        f'Cannot {verb} stage 1: active or completed dependent stages '
        'require it completed: 2 (completed), 3 (active)'
      )

    s4 = create_stage(conn, name='S4', now=10).record
    with pytest.raises(ProjectError) as add_dep_err:
      update_stage(conn, s3.id, depends_on=[s2.id, s4.id], now=11)
    assert str(add_dep_err.value) == (
      'Cannot update stage 3: unmet stage dependencies: 4 (queued)'
    )
  finally:
    conn.close()


def test_multihop_task_deps_dependents_and_cycles() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='S1', now=1).record
    set_stage_status(conn, s1.id, 'active', now=2)
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=3,
    ).record
    t2 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T2',
      depends_on=[t1.id],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=4,
    ).record
    t3 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T3',
      depends_on=[t2.id],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=5,
    ).record

    with pytest.raises(ProjectError) as unmet_err:
      set_task_status(conn, t3.id, 'active', now=6)
    assert str(unmet_err.value) == (
      'Cannot activate task 3: unmet task dependencies: '
      '1 (queued), 2 (queued)'
    )

    with pytest.raises(ProjectError) as cycle_err:
      update_task(
        conn,
        t1.id,
        depends_on=[t3.id],
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=7,
      )
    assert str(cycle_err.value) == (
      'Task 1 dependency update would introduce a cycle'
    )

    set_task_status(conn, t1.id, 'completed', now=8)
    set_task_status(conn, t2.id, 'completed', now=9)
    set_task_status(conn, t3.id, 'active', now=10)

    with pytest.raises(ProjectError) as cancel_err:
      set_task_status(conn, t1.id, 'cancelled', now=11)
    assert str(cancel_err.value) == (
      'Cannot cancel task 1: active or completed dependent tasks '
      'require it completed: 2 (completed), 3 (active)'
    )
    with pytest.raises(ProjectError) as block_err:
      set_task_status(conn, t1.id, 'blocked', reason='oops', now=11)
    assert str(block_err.value) == (
      'Cannot block task 1: active or completed dependent tasks '
      'require it completed: 2 (completed), 3 (active)'
    )
  finally:
    conn.close()


def test_displacement_and_stage_move_edge_cases() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='S1', now=1).record
    s2 = create_stage(conn, name='S2', now=2).record
    s3 = create_stage(conn, name='S3', depends_on=[s1.id], now=3).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=4,
    ).record
    t2 = create_task(
      conn,
      stage_id=s2.id,
      kind='build',
      name='T2',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=5,
    ).record

    set_task_status(conn, t1.id, 'active', now=6)
    assert set_stage_status(conn, s2.id, 'active', now=7).effects == (
      Effect('task', 1, 'active', 'queued'),
      Effect('stage', 1, 'active', 'queued'),
    )

    set_task_status(conn, t2.id, 'active', now=8)
    assert set_task_status(conn, t1.id, 'active', now=9).effects == (
      Effect('task', 2, 'active', 'queued'),
      Effect('stage', 2, 'active', 'queued'),
      Effect('stage', 1, 'queued', 'active'),
    )

    with pytest.raises(ProjectError) as move_err:
      update_task(
        conn,
        t1.id,
        stage_id=s3.id,
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=10,
      )
    assert str(move_err.value) == (
      'Cannot activate stage 3: unmet stage dependencies: 1 (active)'
    )

    moved = update_task(
      conn,
      t1.id,
      stage_id=s2.id,
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=11,
    )
    assert (moved.record.stage_id, moved.effects) == (
      2,
      (
        Effect('stage', 1, 'active', 'queued'),
        Effect('stage', 2, 'queued', 'active'),
      ),
    )

    s_empty = create_stage(conn, name='Empty', now=12).record
    set_stage_status(conn, s_empty.id, 'cancelled', now=13)
    moved_q = update_task(
      conn,
      t2.id,
      stage_id=s_empty.id,
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=14,
    )
    assert moved_q.effects == (
      Effect('stage', s_empty.id, 'cancelled', 'queued'),
    )
  finally:
    conn.close()


def test_uniform_noop_across_all_seven_records() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='S1', details='d', now=1).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='T1',
      tags=['a', 'b'],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=2,
    ).record
    g1 = create_goal(conn, text='G1', now=3).record
    l1 = create_log(conn, task_id=t1.id, details='L1', now=4).record
    d1 = create_decision(conn, result='D1', rationale='R1', now=5).record
    e1 = create_evidence(conn, process='P1', result='E1', now=6).record

    changed_flags = (
      update_charter(conn, now=20).changed,
      update_stage(conn, s1.id, name=' S1 ', now=20).changed,
      update_task(
        conn,
        t1.id,
        tags=['b', 'a', 'b'],
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=20,
      ).changed,
      update_goal(conn, g1.id, text=' G1 ', now=20).changed,
      update_log(conn, l1.id, details=' L1 ', now=20).changed,
      update_decision(
        conn, d1.id, result=' D1 ', rationale=' R1 ', now=20
      ).changed,
      update_evidence(
        conn, e1.id, process=' P1 ', result=' E1 ', now=20
      ).changed,
      set_stage_status(conn, s1.id, 'queued', now=20).changed,
      set_task_status(conn, t1.id, 'queued', now=20).changed,
      set_goal_status(conn, g1.id, 'queued', now=20).changed,
      set_log_status(conn, l1.id, 'active', now=20).changed,
      set_decision_status(conn, d1.id, 'active', now=20).changed,
      set_evidence_status(conn, e1.id, 'active', now=20).changed,
    )
    assert changed_flags == (False,) * 13
    assert _audit_counts(conn) == {table: 0 for table in CORE_TABLES}
  finally:
    conn.close()


def test_goal_displacement_preserves_active_task_and_stage() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='S1', now=1).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='explore',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=2,
    ).record
    set_task_status(conn, t1.id, 'active', now=3)

    g1 = create_goal(conn, text='Goal one', now=4).record
    g2 = create_goal(conn, text='Goal two', now=5).record
    set_goal_status(conn, g1.id, 'active', now=6)
    assert set_goal_status(conn, g2.id, 'active', now=7) == MutationResult(
      record=Goal(
        id=2,
        text='Goal two',
        status='active',
        block_reason=None,
        created_at=5,
        updated_at=7,
      ),
      changed=True,
      effects=(Effect('goal', 1, 'active', 'queued'),),
    )
    assert (
      get_stage(conn, s1.id).status,
      get_task(conn, t1.id).status,
    ) == (
      'active',
      'active',
    )
  finally:
    conn.close()
