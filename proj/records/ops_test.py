from __future__ import annotations

import sqlite3

import pytest

from proj.records import (
  Effect,
  PathEntry,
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
  DEFAULT_KIND_NAMES,
  ProjectError,
  connect_memory,
  init_charter,
)


def _db() -> sqlite3.Connection:
  conn = connect_memory()
  init_charter(conn, details='Initial charter', now=10)
  return conn


def _audit_count(conn: sqlite3.Connection, table: str) -> int:
  return int(
    conn.execute(f'SELECT COUNT(*) FROM {table}_audit').fetchone()[0]
  )


def test_charter_update_noop_and_history() -> None:
  conn = _db()
  try:
    noop = update_charter(conn, details='  Initial charter ', now=20)
    assert not noop.changed
    assert noop.record.updated_at == 10
    assert read_history(conn, 'charter', 1).items == ()

    upd = update_charter(
      conn,
      details='Revised charter',
      reading=[('doc/README.md', 'Standards')],
      now=30,
    )
    assert upd.changed
    assert upd.record.details == 'Revised charter'
    assert upd.record.reading == (PathEntry('doc/README.md', 'Standards'),)

    clear = update_charter(conn, details='', now=40)
    assert clear.changed
    assert clear.record.details is None

    page = read_history(conn, 'charter', 1, limit=1)
    assert page.has_more
    assert len(page.items) == 1
    assert page.items[0].updated_at == 30
    assert page.items[0].previous == {'details': 'Revised charter'}

    full = read_history(conn, 'charter', 1, limit=10)
    assert not full.has_more
    assert len(full.items) == 2
    assert full.items[1].previous == {
      'details': 'Initial charter',
      'reading': (),
    }
  finally:
    conn.close()


def test_stage_and_task_lifecycle_displacement_and_invariants() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='Stage 1', now=10).record
    s2 = create_stage(
      conn, name='Stage 2', depends_on=[s1.id], now=11
    ).record
    assert s1.status == 'queued'

    with pytest.raises(ProjectError, match='unmet stage dependencies'):
      set_stage_status(conn, s2.id, 'active', now=12)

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

    # Activating t1 forces s1 active.
    act_t1 = set_task_status(conn, t1.id, 'active', now=15)
    assert act_t1.changed
    assert act_t1.record.status == 'active'
    assert act_t1.effects == (Effect('stage', s1.id, 'queued', 'active'),)
    assert get_stage(conn, s1.id).status == 'active'

    # Activating t1 again is a no-op with zero audit rows added.
    before_audit = _audit_count(conn, 'task')
    act_again = set_task_status(conn, t1.id, 'active', now=16)
    assert not act_again.changed
    assert act_again.record.updated_at == 15
    assert _audit_count(conn, 'task') == before_audit

    # Cannot activate or complete t2 before t1 is completed.
    with pytest.raises(ProjectError, match='unmet task dependencies'):
      set_task_status(conn, t2.id, 'active', now=17)
    with pytest.raises(ProjectError, match='unmet task dependencies'):
      set_task_status(conn, t2.id, 'completed', now=17)

    # Queuing active stage s1 displaces its active task t1 to queued.
    q_s1 = set_stage_status(conn, s1.id, 'queued', now=18)
    assert q_s1.effects == (Effect('task', t1.id, 'active', 'queued'),)
    assert get_task(conn, t1.id).status == 'queued'

    # Block t1, repeat same reason (no-op), edit reason, then complete.
    blk = set_task_status(conn, t1.id, 'blocked', reason='Wait', now=19)
    assert blk.changed
    assert blk.record.block_reason == 'Wait'
    blk_noop = set_task_status(
      conn, t1.id, 'blocked', reason='  Wait  ', now=20
    )
    assert not blk_noop.changed
    blk_edit = set_task_status(
      conn, t1.id, 'blocked', reason='Updated wait', now=21
    )
    assert blk_edit.changed
    assert blk_edit.record.block_reason == 'Updated wait'

    comp_t1 = set_task_status(conn, t1.id, 'completed', now=22)
    assert comp_t1.record.block_reason is None

    # Now t2 can activate; s1 was queued so activating t2 activates s1.
    act_t2 = set_task_status(conn, t2.id, 'active', now=23)
    assert act_t2.effects == (Effect('stage', s1.id, 'queued', 'active'),)

    # Cannot un-complete t1 while downstream t2 is active (no cascade).
    with pytest.raises(ProjectError, match='dependent tasks'):
      set_task_status(conn, t1.id, 'queued', now=24)

    # Cannot complete or cancel s1 while open tasks remain.
    with pytest.raises(ProjectError, match='open tasks remain'):
      set_stage_status(conn, s1.id, 'completed', now=25)
    with pytest.raises(ProjectError, match='open tasks remain'):
      set_stage_status(conn, s1.id, 'cancelled', now=25)

    set_task_status(conn, t2.id, 'completed', now=26)
    comp_s1 = set_stage_status(conn, s1.id, 'completed', now=27)
    assert comp_s1.record.status == 'completed'

    # Now s2 can activate via a new task in s2.
    t3 = create_task(
      conn,
      stage_id=s2.id,
      kind='build',
      name='Task 3',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=28,
    ).record
    act_t3 = set_task_status(conn, t3.id, 'active', now=29)
    assert act_t3.effects == (Effect('stage', s2.id, 'queued', 'active'),)

    # Adding a task to completed s1 must be rejected because active s2
    # depends on s1 (reverting s1 would violate downstream dependent s2).
    with pytest.raises(ProjectError, match='dependent stages'):
      create_task(
        conn,
        stage_id=s1.id,
        kind='build',
        name='Late task',
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=30,
      )

    # Once s2 is queued, adding a task to completed s1 reverts s1.
    set_stage_status(conn, s2.id, 'queued', now=31)
    t4 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='Rework',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=32,
    )
    assert t4.effects == (Effect('stage', s1.id, 'completed', 'queued'),)
    assert get_stage(conn, s1.id).status == 'queued'
  finally:
    conn.close()


def test_multihop_transitive_deps_dependents_and_cycles() -> None:
  conn = _db()
  try:
    # 3-hop stage chain: s1 -> s2 -> s3.
    s1 = create_stage(conn, name='S1', now=1).record
    s2 = create_stage(conn, name='S2', depends_on=[s1.id], now=2).record
    s3 = create_stage(conn, name='S3', depends_on=[s2.id], now=3).record

    # Activating s3 reports BOTH unmet transitive deps 1 and 2 sorted.
    with pytest.raises(ProjectError, match=r'1 \(queued\), 2 \(queued\)'):
      set_stage_status(conn, s3.id, 'active', now=4)

    # 3-hop cycle s1 -> s3 rejected.
    with pytest.raises(ProjectError, match='cycle'):
      update_stage(conn, s1.id, depends_on=[s3.id], now=5)

    # Complete s1 and s2, activate s3; then s1 cannot leave completed.
    set_stage_status(conn, s1.id, 'completed', now=6)
    set_stage_status(conn, s2.id, 'completed', now=7)
    set_stage_status(conn, s3.id, 'active', now=8)
    for bad_status in ('queued', 'active', 'cancelled'):
      with pytest.raises(
        ProjectError, match=r'2 \(completed\), 3 \(active\)'
      ):
        set_stage_status(conn, s1.id, bad_status, now=9)

    # Adding an uncompleted dep to active s3 is rejected.
    s4 = create_stage(conn, name='S4', now=10).record
    with pytest.raises(ProjectError, match=r'4 \(queued\)'):
      update_stage(conn, s3.id, depends_on=[s2.id, s4.id], now=11)

    # 3-hop task chain in s3: t1 -> t2 -> t3.
    t1 = create_task(
      conn,
      stage_id=s3.id,
      kind='build',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=12,
    ).record
    t2 = create_task(
      conn,
      stage_id=s3.id,
      kind='build',
      name='T2',
      depends_on=[t1.id],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=13,
    ).record
    t3 = create_task(
      conn,
      stage_id=s3.id,
      kind='build',
      name='T3',
      depends_on=[t2.id],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=14,
    ).record
    with pytest.raises(ProjectError, match=r'1 \(queued\), 2 \(queued\)'):
      set_task_status(conn, t3.id, 'active', now=15)
    with pytest.raises(ProjectError, match='cycle'):
      update_task(
        conn,
        t1.id,
        depends_on=[t3.id],
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=16,
      )

    set_task_status(conn, t1.id, 'completed', now=17)
    set_task_status(conn, t2.id, 'completed', now=18)
    set_task_status(conn, t3.id, 'active', now=19)
    with pytest.raises(
      ProjectError, match=r'2 \(completed\), 3 \(active\)'
    ):
      set_task_status(conn, t1.id, 'cancelled', now=20)
    with pytest.raises(
      ProjectError, match=r'2 \(completed\), 3 \(active\)'
    ):
      set_task_status(conn, t1.id, 'blocked', reason='oops', now=20)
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

    # Activating t1 activates s1; then stage activate s2 displaces both.
    set_task_status(conn, t1.id, 'active', now=6)
    act_s2 = set_stage_status(conn, s2.id, 'active', now=7)
    assert act_s2.effects == (
      Effect('task', t1.id, 'active', 'queued'),
      Effect('stage', s1.id, 'active', 'queued'),
    )
    assert get_task(conn, t1.id).status == 'queued'
    assert get_stage(conn, s1.id).status == 'queued'

    # Activate t2 in s2, then t1 displaces t2 and s2 and activates s1.
    set_task_status(conn, t2.id, 'active', now=8)
    act_t1 = set_task_status(conn, t1.id, 'active', now=9)
    assert act_t1.effects == (
      Effect('task', t2.id, 'active', 'queued'),
      Effect('stage', s2.id, 'active', 'queued'),
      Effect('stage', s1.id, 'queued', 'active'),
    )

    # Moving active t1 into s3 fails because s3 has unmet dep s1.
    with pytest.raises(ProjectError, match='unmet stage dependencies'):
      update_task(
        conn,
        t1.id,
        stage_id=s3.id,
        allowed_kinds=DEFAULT_KIND_NAMES,
        now=10,
      )
    # Moving active t1 into s2 switches active stage cleanly.
    moved = update_task(
      conn,
      t1.id,
      stage_id=s2.id,
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=11,
    )
    assert moved.record.stage_id == s2.id
    assert moved.effects == (
      Effect('stage', s1.id, 'active', 'queued'),
      Effect('stage', s2.id, 'queued', 'active'),
    )

    # Cancelled empty stage reverts to queued when a queued task moves in.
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

    # No-flag and whitespace/order-normalized updates produce 0 audit rows.
    assert not update_charter(conn, now=20).changed
    assert not update_stage(conn, s1.id, name=' S1 ', now=20).changed
    assert not update_task(
      conn,
      t1.id,
      tags=['b', 'a', 'b'],
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=20,
    ).changed
    assert not update_goal(conn, g1.id, text=' G1 ', now=20).changed
    assert not update_log(conn, l1.id, details=' L1 ', now=20).changed
    assert not update_decision(
      conn, d1.id, result=' D1 ', rationale=' R1 ', now=20
    ).changed
    assert not update_evidence(
      conn, e1.id, process=' P1 ', result=' E1 ', now=20
    ).changed

    assert not set_stage_status(conn, s1.id, 'queued', now=20).changed
    assert not set_task_status(conn, t1.id, 'queued', now=20).changed
    assert not set_goal_status(conn, g1.id, 'queued', now=20).changed
    assert not set_log_status(conn, l1.id, 'active', now=20).changed
    assert not set_decision_status(conn, d1.id, 'active', now=20).changed
    assert not set_evidence_status(conn, e1.id, 'active', now=20).changed

    for tbl in (
      'charter',
      'stage',
      'task',
      'goal',
      'log',
      'decision',
      'evidence',
    ):
      assert _audit_count(conn, tbl) == 0
  finally:
    conn.close()


def test_goal_displacement_does_not_touch_active_task_or_stage() -> None:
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
    act_g2 = set_goal_status(conn, g2.id, 'active', now=7)
    assert act_g2.effects == (Effect('goal', g1.id, 'active', 'queued'),)
    assert get_stage(conn, s1.id).status == 'active'
    assert get_task(conn, t1.id).status == 'active'
  finally:
    conn.close()
