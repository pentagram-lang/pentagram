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

    # Cannot activate s2 while s1 is not completed.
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

    # Activating t1 again is a no-op.
    act_again = set_task_status(conn, t1.id, 'active', now=16)
    assert not act_again.changed
    assert act_again.record.updated_at == 15

    # Cannot activate or complete t2 before t1 is completed.
    with pytest.raises(ProjectError, match='unmet task dependencies'):
      set_task_status(conn, t2.id, 'active', now=17)
    with pytest.raises(ProjectError, match='unmet task dependencies'):
      set_task_status(
        conn, t2.id, 'complete' if False else 'completed', now=17
      )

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

    # Cannot complete s1 while t2 is still open.
    with pytest.raises(ProjectError, match='open tasks remain'):
      set_stage_status(conn, s1.id, 'completed', now=25)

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


def test_dependency_cycle_and_stage_move_on_active_task() -> None:
  conn = _db()
  try:
    s1 = create_stage(conn, name='S1', now=1).record
    s2 = create_stage(conn, name='S2', now=2).record
    update_stage(conn, s2.id, depends_on=[s1.id], now=3)
    with pytest.raises(ProjectError, match='cycle'):
      update_stage(conn, s1.id, depends_on=[s2.id], now=4)
    with pytest.raises(ProjectError, match='itself'):
      update_stage(conn, s1.id, depends_on=[s1.id], now=5)

    # Remove dep so s2 can become active when active task moves to s2.
    update_stage(conn, s2.id, depends_on=[], now=6)
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='build',
      name='Mover',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=7,
    ).record
    set_task_status(conn, t1.id, 'active', now=8)
    moved = update_task(
      conn,
      t1.id,
      stage_id=s2.id,
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=9,
    )
    assert moved.record.stage_id == s2.id
    assert moved.effects == (
      Effect('stage', s1.id, 'active', 'queued'),
      Effect('stage', s2.id, 'queued', 'active'),
    )
    assert get_stage(conn, s1.id).status == 'queued'
    assert get_stage(conn, s2.id).status == 'active'
  finally:
    conn.close()


def test_goal_and_ledger_records_lifecycle() -> None:
  conn = _db()
  try:
    g1 = create_goal(conn, text='Goal one', now=1).record
    g2 = create_goal(conn, text='Goal two', now=2).record
    assert g1.status == 'queued'
    assert set_goal_status(conn, g1.id, 'active', now=3).effects == ()
    act_g2 = set_goal_status(conn, g2.id, 'active', now=4)
    assert act_g2.effects == (Effect('goal', g1.id, 'active', 'queued'),)
    assert (
      update_goal(conn, g2.id, text='Goal two', now=5).changed is False
    )
    assert update_goal(conn, g2.id, text='Goal 2', now=6).changed is True

    s1 = create_stage(conn, name='S1', now=7).record
    t1 = create_task(
      conn,
      stage_id=s1.id,
      kind='explore',
      name='T1',
      allowed_kinds=DEFAULT_KIND_NAMES,
      now=8,
    ).record

    log1 = create_log(conn, task_id=t1.id, details='Found x', now=9).record
    assert log1.status == 'active'
    assert update_log(conn, log1.id, details='Found y', now=10).changed
    assert set_log_status(conn, log1.id, 'cancelled', now=11).changed
    assert not set_log_status(conn, log1.id, 'cancelled', now=12).changed
    assert set_log_status(conn, log1.id, 'active', now=13).changed

    dec = create_decision(
      conn, result='Use A', rationale='Simpler', now=14
    ).record
    assert update_decision(
      conn, dec.id, rationale='Clearer', now=15
    ).changed
    assert set_decision_status(conn, dec.id, 'cancelled', now=16).changed

    ev = create_evidence(
      conn, process='Ran pytest', result='21 passed', now=17
    ).record
    assert update_evidence(conn, ev.id, result='22 passed', now=18).changed
    assert set_evidence_status(conn, ev.id, 'cancelled', now=19).changed
  finally:
    conn.close()
