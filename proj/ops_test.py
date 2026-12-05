from __future__ import annotations

import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from proj.db import ProjectError, connect_memory, init_project
from proj.ops import (
  BlockerRecord,
  DecisionRecord,
  EvidenceRecord,
  GoalDetails,
  GoalView,
  HandoffData,
  KindRecord,
  ProjectSummary,
  ProjectView,
  RefView,
  StageView,
  TaskDetails,
  TaskLog,
  TaskView,
  achieve_goal,
  achieve_stage,
  activate_goal,
  activate_task,
  add_ref,
  add_stage_dependency,
  add_task_dependency,
  add_task_tags,
  append_task_log,
  block_goal,
  block_task,
  cancel_goal,
  cancel_task,
  complete_task,
  create_blocker,
  create_decision,
  create_evidence,
  create_goal,
  create_kind,
  create_stage,
  create_task,
  dataclass_to_dict,
  derive_project_status,
  derive_stage_status,
  get_goal_text,
  list_blockers,
  list_decisions,
  list_evidence,
  list_goals,
  list_kinds,
  list_ready_tasks,
  list_refs,
  list_stages,
  list_task_logs,
  list_tasks,
  parse_goal_ref,
  parse_kind_name,
  parse_ref_description,
  parse_ref_path,
  parse_ref_scope,
  parse_stage_ref,
  read_handoff,
  read_project,
  read_project_summary,
  remove_ref,
  remove_stage_dependency,
  remove_task_dependency,
  remove_task_tags,
  reopen_goal,
  reopen_task,
  resolve_blocker,
  resolve_ref_union,
  show_goal,
  show_task,
  update_kind,
  update_project,
  update_stage,
  update_task,
)


@pytest.fixture
def mem() -> Iterator[sqlite3.Connection]:
  conn = connect_memory()
  try:
    init_project(
      conn,
      name='demo',
      objective='Build proj',
      scope='Core ops',
      non_goals='UI',
      constraints_text='Strict',
      acceptance='Tests pass',
      now=100,
    )
    yield conn
  finally:
    conn.close()


def _make_ready_task(
  conn: sqlite3.Connection,
  *,
  stage: str | int = 's1',
  goal: int | None = None,
  kind: str | None = 'explore',
  title: str = 'Task 1',
  dependencies: tuple[int, ...] = (),
  now: int = 110,
) -> TaskView:
  return create_task(
    conn,
    title=title,
    stage=stage,
    goal=goal,
    kind=kind,
    purpose='Purpose',
    scope='Scope',
    exclusions='None',
    result='Done',
    completion_evidence='Verified',
    dependencies=dependencies,
    now=now,
  )


def test_pure_derivations_and_refs() -> None:
  assert derive_stage_status((), False) == 'pending'
  assert derive_stage_status(('active', 'blocked'), True) == 'active'
  assert derive_stage_status(('pending', 'blocked'), True) == 'pending'
  assert derive_stage_status(('blocked', 'completed'), True) == 'blocked'
  assert (
    derive_stage_status(('completed', 'cancelled'), True) == 'achieved'
  )
  assert (
    derive_stage_status(('completed', 'cancelled'), False) == 'pending'
  )
  assert (
    derive_stage_status(('cancelled', 'cancelled'), False) == 'superseded'
  )

  assert derive_project_status(()) == 'active'
  assert derive_project_status(('superseded',)) == 'active'
  assert derive_project_status(('achieved', 'superseded')) == 'complete'
  assert derive_project_status(('achieved', 'pending')) == 'active'
  assert derive_project_status(('achieved', 'blocked')) == 'blocked'

  assert parse_stage_ref(3) == 3
  assert parse_stage_ref('42') == 42
  assert parse_stage_ref('stage-1') == 'stage-1'
  for bad_stage in (0, -1, True, '', '0'):
    with pytest.raises(ProjectError):
      parse_stage_ref(bad_stage)

  assert parse_goal_ref('active') == 'active'
  assert parse_goal_ref('7') == 7
  assert parse_goal_ref(7) == 7
  for bad_goal in (0, -1, True, '', '0', 'other'):
    with pytest.raises(ProjectError):
      parse_goal_ref(bad_goal)


def test_project_reads_and_recharter() -> None:
  conn = connect_memory()
  try:
    init_project(conn, name='p', objective='Obj', now=10)
    assert read_project_summary(conn) == ProjectSummary(
      'p', 'active', 'Obj', '', '', 10, 10
    )
    assert read_project(conn).charter_complete is False

    pv = update_project(
      conn,
      scope='S',
      non_goals='N',
      constraints_text='C',
      acceptance='A',
      summary='Ready',
      next_action='Act',
      now=20,
    )
    assert pv == ProjectView(
      'p',
      'active',
      'Obj',
      'S',
      'N',
      'C',
      'A',
      'Ready',
      'Act',
      True,
      10,
      20,
      (),
    )
    assert dataclass_to_dict(pv)['charter_complete'] is True

    s = create_stage(
      conn, name='s1', outcome='Out', exit_evidence='Ev', now=25
    )
    t = _make_ready_task(conn, stage=s.id, now=30)
    activate_task(conn, t.id, now=35)

    with pytest.raises(ProjectError):
      update_project(conn, scope='  ', now=40)
    with pytest.raises(ProjectError):
      update_project(conn, scope='New', now=40)

    up = update_project(conn, summary='Still active', now=40)
    assert up.summary == 'Still active'

    complete_task(conn, t.id, now=45)
    ev = create_evidence(conn, claim='Proof', stage=s.id, now=45)
    achieve_stage(conn, s.id, ev.id, now=50)
    assert read_project(conn).status == 'complete'

    g = create_goal(conn, text='Goal', stages=[s.id], now=55)
    with pytest.raises(ProjectError):
      update_project(conn, scope='Rechartered', now=60)
    cancel_goal(conn, g.id, now=61)

    pv2 = update_project(conn, scope='Rechartered', now=65)
    assert pv2.scope == 'Rechartered'
    assert pv2.status == 'active'
    assert list_stages(conn)[0].achievement_evidence_id is None
  finally:
    conn.close()


def test_stages_dependencies_and_invalidation(
  mem: sqlite3.Connection,
) -> None:
  with pytest.raises(ProjectError):
    create_stage(mem, name='123', outcome='Bad name', now=104)

  s1 = create_stage(
    mem, name='s1', outcome='Out 1', exit_evidence='Ex 1', now=105
  )
  with pytest.raises(ProjectError):
    update_stage(mem, s1.id, name='99', now=105)
  s2 = create_stage(
    mem,
    name='s2',
    outcome='Out 2',
    exit_evidence='Ex 2',
    dependencies=['s1'],
    now=106,
  )
  assert s2.dependencies == (s1.id,)

  with pytest.raises(ProjectError):
    add_stage_dependency(mem, s1.id, s1.id)
  with pytest.raises(ProjectError):
    add_stage_dependency(mem, s2.id, s1.id)
  with pytest.raises(ProjectError):
    add_stage_dependency(mem, s1.id, s2.id)

  t1 = _make_ready_task(mem, stage='s1', title='T1', now=110)
  t2 = _make_ready_task(mem, stage='s2', title='T2', now=110)
  assert [t.id for t in list_ready_tasks(mem)] == [t1.id]

  with pytest.raises(ProjectError):
    activate_task(mem, t2.id, now=112)

  activate_task(mem, t1.id, now=112)
  complete_task(mem, t1.id, now=115)
  ev = create_evidence(mem, claim='Stage 1 done', stage=s1.id, now=116)
  with pytest.raises(ProjectError):
    achieve_stage(mem, s1.id, ev.id, now=114)
  s1_ach = achieve_stage(mem, s1.id, ev.id, now=118)
  assert s1_ach == StageView(
    s1.id,
    's1',
    'Out 1',
    '',
    '',
    '',
    'Ex 1',
    1,
    'achieved',
    (),
    ev.id,
    118,
    105,
    118,
  )

  activate_task(mem, t2.id, now=120)
  with pytest.raises(ProjectError):
    remove_stage_dependency(mem, s2.id, s1.id)
  with pytest.raises(ProjectError):
    update_stage(mem, s1.id, outcome='Changed', now=121)
  with pytest.raises(ProjectError):
    reopen_task(mem, t1.id, now=121)

  complete_task(mem, t2.id, now=125)
  remove_stage_dependency(mem, s2.id, s1.id)
  add_stage_dependency(mem, s2.id, s1.id)

  t_later = _make_ready_task(mem, stage=s2.id, title='Later', now=126)
  activate_task(mem, t_later.id, now=127)
  complete_task(mem, t_later.id, now=130)
  ev2 = create_evidence(mem, claim='Stage 2 done', stage=s2.id, now=130)
  achieve_stage(mem, s2.id, ev2.id, now=131)

  t_active_move = _make_ready_task(
    mem, stage=s2.id, title='Back move', now=131
  )
  activate_task(mem, t_active_move.id, now=132)
  assert list_stages(mem)[1].achievement_evidence_id is None
  t_back_to_s1 = update_task(mem, t_active_move.id, stage=s1.id, now=134)
  assert t_back_to_s1.stage_id == s1.id
  assert list_stages(mem)[0].achievement_evidence_id is None
  complete_task(mem, t_active_move.id, now=135)
  ev1_b = create_evidence(
    mem, claim='Stage 1 re-done', stage=s1.id, now=135
  )
  achieve_stage(mem, s1.id, ev1_b.id, now=136)
  ev2_b = create_evidence(
    mem, claim='Stage 2 re-done', stage=s2.id, now=136
  )
  achieve_stage(mem, s2.id, ev2_b.id, now=137)

  t_moved = update_task(mem, t_later.id, stage=s1.id, now=138)
  assert t_moved.stage_id == s1.id
  assert list_stages(mem)[0].achievement_evidence_id == ev1_b.id

  update_stage(mem, s1.id, outcome='Out 1 v2', now=138)
  stages_after = list_stages(mem)
  assert stages_after[0].achievement_evidence_id is None
  assert stages_after[1].achievement_evidence_id is None

  with pytest.raises(ProjectError):
    achieve_stage(mem, s2.id, ev2_b.id, now=139)

  s3 = create_stage(
    mem, name='s3', outcome='Out 3', exit_evidence='Ex 3', now=140
  )
  t3 = _make_ready_task(mem, stage=s3.id, title='T3', now=141)
  activate_task(mem, t3.id, now=142)
  complete_task(mem, t3.id, now=143)
  ev3 = create_evidence(mem, claim='Stage 3 done', stage=s3.id, now=143)
  achieve_stage(mem, s3.id, ev3.id, now=144)
  s3_dep = add_stage_dependency(mem, s3.id, s1.id, now=145)
  assert s3_dep.achievement_evidence_id is None


def test_goals_and_handoffs(mem: sqlite3.Connection) -> None:
  s1 = create_stage(
    mem, name='s1', outcome='Out 1', exit_evidence='Ex 1', now=105
  )
  with pytest.raises(ProjectError):
    update_stage(mem, s1.id, name='99', now=105)
  with pytest.raises(ProjectError):
    create_goal(mem, text='No stages', stages=(), now=106)
  with pytest.raises(ProjectError):
    create_goal(mem, text='a\x00b', stages=[s1.id], now=106)

  g1 = create_goal(mem, text='First goal', stages=[s1.id], now=110)
  t_g1 = _make_ready_task(
    mem, stage=s1.id, goal=g1.id, title='G1T', now=111
  )
  t_free = _make_ready_task(mem, stage=s1.id, title='FreeT', now=111)
  activate_task(mem, t_g1.id, now=112)

  g2 = create_goal(mem, text='Second goal', stages=[s1.id], now=120)
  assert g2.status == 'active'
  assert get_goal_text(mem) == 'Second goal'
  goals = {g.id: g for g in list_goals(mem)}
  assert goals[g1.id].status == 'pending'
  assert goals[g1.id].status_reason == f'Deferred for goal {g2.id}'
  assert show_task(mem, t_g1.id).task.status == 'pending'

  activate_task(mem, t_free.id, now=125)
  activate_goal(mem, g1.id, now=130)
  assert show_task(mem, t_free.id).task.status == 'active'
  assert get_goal_text(mem) == 'First goal'

  with pytest.raises(ProjectError):
    achieve_goal(mem, g1.id, now=131)
  complete_task(mem, t_free.id, now=132)
  with pytest.raises(ProjectError):
    achieve_goal(mem, g1.id, now=133)

  create_evidence(mem, claim='Goal proof', goal=g1.id, now=135)
  g1_ach = achieve_goal(mem, g1.id, now=140)
  assert g1_ach == GoalView(
    g1.id, 'First goal', 'achieved', '', (s1.id,), 110, 110, 140, 140
  )

  activate_goal(mem, g2.id, now=145)
  g2_blk = block_goal(
    mem, g2.id, description='Need decision', required='Pick X', now=150
  )
  assert g2_blk.status == 'blocked'
  with pytest.raises(ProjectError):
    reopen_goal(mem, g2.id, now=151)

  blk = list_blockers(mem)[0]
  resolve_blocker(mem, blk.id, resolution='Picked X', now=155)
  assert get_goal_text(mem) == 'Second goal'
  assert show_goal(mem, g2.id) == GoalDetails(
    GoalView(
      g2.id, 'Second goal', 'active', '', (s1.id,), 120, 120, None, 155
    ),
    (),
    (
      BlockerRecord(
        blk.id,
        g2.id,
        None,
        None,
        'Need decision',
        '',
        '',
        'Pick X',
        'resolved',
        150,
        155,
        'Picked X',
      ),
    ),
    (),
    (),
  )
  g2_can = cancel_goal(mem, g2.id, reason='Superseded', now=160)
  assert g2_can.status == 'cancelled'


def test_tasks_tags_logs_and_blockers(mem: sqlite3.Connection) -> None:
  s1 = create_stage(mem, name='s1', outcome='Out', now=105)
  g1 = create_goal(mem, text='Goal', stages=[s1.id], now=106)
  t1 = _make_ready_task(mem, stage=s1.id, goal=g1.id, title='T1', now=110)
  t2 = create_task(
    mem,
    title='T2',
    stage=s1.id,
    kind='explore',
    purpose='P',
    scope='S',
    exclusions='E',
    result='R',
    completion_evidence='CE',
    priority=5,
    tags=('core', 'mvp'),
    now=110,
  )
  assert [t.id for t in list_tasks(mem, tag='  ')] == []
  assert [t.id for t in list_tasks(mem, tag='core')] == [t2.id]
  t2 = remove_task_tags(mem, t2.id, ['mvp'])
  t2 = add_task_tags(mem, t2.id, ['fast'])
  assert t2.tags == ('core', 'fast')

  activate_task(mem, t1.id, now=115)
  activate_task(mem, t2.id, now=120)
  assert show_task(mem, t1.id).task.started_at == 115
  logs1, more1 = list_task_logs(mem, t1.id, limit=1)
  assert more1 is True
  assert len(logs1) == 1
  assert logs1[0].kind == 'handoff'

  append_task_log(mem, t2.id, 'Checked edge', kind='note', now=122)
  logs_since, more_since = list_task_logs(mem, t2.id, since=121)
  assert more_since is False
  assert logs_since == [TaskLog(4, t2.id, 122, 'note', 'Checked edge')]

  t1_blk = block_task(
    mem, t1.id, description='Blocked', required='Fix dep', now=125
  )
  assert t1_blk.status == 'blocked'
  with pytest.raises(ProjectError):
    update_task(mem, t1.id, clear_goal=True, now=126)

  blk = list_blockers(mem, status='open')[0]
  resolve_blocker(mem, blk.id, resolution='Dep fixed', now=130)
  assert show_task(mem, t1.id).task.status == 'pending'

  t1_can = cancel_task(mem, t1.id, now=135)
  assert t1_can.status == 'cancelled'
  t1_re = reopen_task(mem, t1.id, now=140)
  assert t1_re.status == 'pending'


def test_decisions_evidence_and_handoff(mem: sqlite3.Connection) -> None:
  s1 = create_stage(mem, name='s1', outcome='Out', now=105)
  create_stage(mem, name='s2', outcome='Out 2', now=105)
  g1 = create_goal(mem, text='Goal 1', stages=[s1.id], now=106)
  t1 = _make_ready_task(mem, stage=s1.id, goal=g1.id, title='T1', now=110)

  with pytest.raises(ProjectError):
    create_blocker(
      mem, description='Bad', required='Fix', stage=s1.id, now=111
    )
  with pytest.raises(ProjectError):
    create_decision(
      mem, summary='Conflict', task_id=t1.id, stage='s2', now=111
    )

  d_goal = create_decision(
    mem, summary='Goal dec', goal=g1.id, stage=s1.id, now=112
  )
  e_goal = create_evidence(
    mem, claim='Goal ev', goal=g1.id, stage=s1.id, now=113
  )
  assert d_goal == DecisionRecord(
    1, g1.id, s1.id, None, 'Goal dec', '', '', '', 112
  )
  assert e_goal == EvidenceRecord(
    1, g1.id, s1.id, None, 'Goal ev', '', '', 113
  )

  h_goal = read_handoff(mem)
  assert (h_goal.focus_kind, h_goal.focus_id) == ('goal', g1.id)
  assert h_goal.decisions == (d_goal,)
  assert h_goal.evidence == (e_goal,)
  assert h_goal.task_logs == ()

  activate_task(mem, t1.id, now=115)
  for i in range(6):
    create_decision(mem, summary=f'D{i}', task_id=t1.id, now=120 + i)
    create_evidence(mem, claim=f'E{i}', task_id=t1.id, now=120 + i)
    append_task_log(mem, t1.id, f'L{i}', now=120 + i)

  decs, more_d = list_decisions(mem, task_id=t1.id, limit=4)
  assert more_d is True and len(decs) == 4
  evs, more_e = list_evidence(mem, goal=g1.id, no_task=True)
  assert more_e is False and evs == [e_goal]

  h_task = read_handoff(mem)
  assert (h_task.focus_kind, h_task.focus_id) == ('task', t1.id)
  assert len(h_task.decisions) == 5 and h_task.decisions_total == 6
  assert len(h_task.evidence) == 5 and h_task.evidence_total == 6
  assert len(h_task.task_logs) == 5 and h_task.task_logs_total == 7

  block_task(mem, t1.id, description='Stuck', required='Help', now=130)
  h_blk = read_handoff(mem)
  assert (h_blk.focus_kind, h_blk.focus_id) == ('task', t1.id)
  assert len(h_blk.blocked_tasks) == 1
  assert isinstance(h_blk, HandoffData)

  d_task_details = show_task(mem, t1.id)
  assert isinstance(d_task_details, TaskDetails)
  assert len(d_task_details.decisions) == 6


def test_task_kinds_and_stage_strategy(mem: sqlite3.Connection) -> None:
  assert parse_kind_name('audit-1') == 'audit-1'
  for bad in ('', 'A', '1a', '-a', 'a_b', 'a\n', 'x' * 65):
    with pytest.raises(ProjectError):
      parse_kind_name(bad)

  kinds = list_kinds(mem)
  assert [k.name for k in kinds] == [
    'build',
    'explore',
    'move',
    'prototype',
    'reconcile',
    'refactor',
    'remove',
    'verify',
  ]
  assert {k.name: k.requires_strategy for k in kinds} == {
    'explore': False,
    'prototype': False,
    'remove': True,
    'move': True,
    'refactor': True,
    'build': True,
    'reconcile': True,
    'verify': True,
  }

  custom = create_kind(
    mem, name='audit', summary='Audit surface.', requires_strategy=False
  )
  assert custom == KindRecord('audit', 'Audit surface.', False)
  with pytest.raises(ProjectError):
    create_kind(mem, name='audit', summary='Dup')
  with pytest.raises(ProjectError):
    create_kind(mem, name='doc', summary='   ')
  with pytest.raises(ProjectError):
    update_kind(mem, 'missing', summary='Nope')

  s1 = create_stage(
    mem, name='s1', outcome='Out 1', exit_evidence='Ex 1', now=105
  )
  s_strat = create_stage(
    mem,
    name='s2',
    outcome='Out 2',
    strategy='Use SQLite schema',
    exit_evidence='Ex 2',
    now=106,
  )

  t_no_kind = _make_ready_task(mem, stage=s1.id, kind=None, title='NK')
  with pytest.raises(ProjectError, match='Task kind is required'):
    activate_task(mem, t_no_kind.id, now=110)

  t_build_no_strat = _make_ready_task(
    mem, stage=s1.id, kind='build', title='Build no strat'
  )
  with pytest.raises(
    ProjectError, match='requires substantive stage strategy'
  ):
    activate_task(mem, t_build_no_strat.id, now=110)

  with pytest.raises(
    ProjectError, match='requires substantive stage strategy'
  ):
    activate_task(mem, t_no_kind.id, kind='build', now=110)
  assert show_task(mem, t_no_kind.id).task.kind is None

  t_proto = _make_ready_task(
    mem, stage=s1.id, kind='prototype', title='Proto'
  )
  t_audit = _make_ready_task(mem, stage=s1.id, kind='audit', title='Audit')
  assert [t.id for t in list_ready_tasks(mem)] == [t_proto.id, t_audit.id]
  assert [t.id for t in list_ready_tasks(mem, kind='prototype')] == [
    t_proto.id
  ]
  assert list_tasks(mem, kind='  ') == []

  t_audit_active = activate_task(mem, t_audit.id, now=112)
  assert t_audit_active.status == 'active'
  with pytest.raises(ProjectError, match='must be substantive'):
    update_kind(mem, 'audit', requires_strategy=True)

  update_stage(mem, s1.id, strategy='Strategy added', now=113)
  updated_audit = update_kind(
    mem, 'audit', summary='Strict audit.', requires_strategy=True
  )
  assert updated_audit == KindRecord('audit', 'Strict audit.', True)

  with pytest.raises(ProjectError, match='must remain substantive'):
    update_stage(mem, s1.id, strategy='   ', now=114)
  with pytest.raises(ProjectError, match='substantive strategy'):
    s_empty = create_stage(mem, name='s3', outcome='Out 3', now=114)
    update_task(mem, t_audit.id, stage=s_empty.id, now=114)

  t_exp = activate_task(mem, t_no_kind.id, kind='explore', now=115)
  assert t_exp.kind == 'explore' and t_exp.status == 'active'
  s1_cleared = update_stage(mem, s1.id, strategy='', now=116)
  assert s1_cleared.strategy == ''
  complete_task(mem, t_exp.id, now=117)
  for tid in (t_build_no_strat.id, t_proto.id, t_audit.id):
    cancel_task(mem, tid, now=117)

  ev = create_evidence(mem, claim='Done', stage=s1.id, now=118)
  s1_ach = achieve_stage(mem, s1.id, ev.id, now=119)
  assert s1_ach.achievement_evidence_id == ev.id
  s1_strat_only = update_stage(
    mem, s1.id, strategy='Documented strategy', now=120
  )
  assert s1_strat_only.achievement_evidence_id == ev.id
  assert s1_strat_only.achieved_at == 119

  t_ready_b = _make_ready_task(
    mem, stage=s_strat.id, kind='remove', title='Remove old'
  )
  assert [t.id for t in list_ready_tasks(mem, kind='remove')] == [
    t_ready_b.id
  ]


def test_task_dependencies_and_reopen_guard(
  mem: sqlite3.Connection,
) -> None:
  s1 = create_stage(
    mem,
    name='s1',
    outcome='Out',
    strategy='Real strategy',
    exit_evidence='Ex',
    now=105,
  )
  t1 = _make_ready_task(mem, stage=s1.id, kind='build', title='T1')
  t2 = _make_ready_task(
    mem,
    stage=s1.id,
    kind='build',
    title='T2',
    dependencies=(t1.id, t1.id),
  )
  t3 = _make_ready_task(
    mem, stage=s1.id, kind='build', title='T3', dependencies=(t2.id,)
  )
  assert t2.dependencies == (t1.id,)

  with pytest.raises(ProjectError):
    add_task_dependency(mem, t1.id, t1.id)
  with pytest.raises(ProjectError):
    add_task_dependency(mem, t2.id, t1.id)
  with pytest.raises(ProjectError, match='cycle'):
    add_task_dependency(mem, t1.id, t3.id)

  assert [t.id for t in list_ready_tasks(mem)] == [t1.id]
  with pytest.raises(ProjectError, match='Task dependency'):
    activate_task(mem, t3.id, now=110)

  activate_task(mem, t1.id, now=111)
  cancel_task(mem, t1.id, now=112)
  assert list_ready_tasks(mem) == []
  with pytest.raises(ProjectError, match='Task dependency'):
    activate_task(mem, t2.id, now=113)

  reopen_task(mem, t1.id, now=114)
  activate_task(mem, t1.id, now=115)
  complete_task(mem, t1.id, now=116)

  t_pending = _make_ready_task(mem, stage=s1.id, kind='build', title='TP')
  assert [t.id for t in list_ready_tasks(mem)] == [t2.id, t_pending.id]
  activate_task(mem, t2.id, now=117)
  with pytest.raises(
    ProjectError, match='required by active dependent task'
  ):
    reopen_task(mem, t1.id, now=118)
  with pytest.raises(
    ProjectError,
    match='Cannot add incomplete dependency to active or completed task',
  ):
    add_task_dependency(mem, t2.id, t_pending.id)
  with pytest.raises(ProjectError, match='active task'):
    remove_task_dependency(mem, t2.id, t1.id)

  complete_task(mem, t2.id, now=119)
  activate_task(mem, t3.id, now=120)
  with pytest.raises(
    ProjectError, match='required by active dependent task'
  ):
    reopen_task(mem, t1.id, now=121)

  complete_task(mem, t3.id, now=122)
  t1_re = reopen_task(mem, t1.id, now=123)
  assert t1_re.status == 'pending'

  t_extra = _make_ready_task(mem, stage=s1.id, kind='build', title='T4')
  activate_task(mem, t_extra.id, now=124)
  complete_task(mem, t_extra.id, now=125)
  t5 = _make_ready_task(mem, stage=s1.id, kind='build', title='T5')
  activate_task(mem, t5.id, now=126)
  t5_dep = add_task_dependency(mem, t5.id, t_extra.id)
  assert t5_dep.dependencies == (t_extra.id,)

  t2_rem = remove_task_dependency(mem, t2.id, t1.id)
  assert t2_rem.dependencies == ()
  with pytest.raises(ProjectError):
    remove_task_dependency(mem, t2.id, t1.id)
  with pytest.raises(
    ProjectError,
    match='Cannot add incomplete dependency to active or completed task',
  ):
    add_task_dependency(mem, t_extra.id, t_pending.id)
  assert add_task_dependency(mem, t_extra.id, t2.id).dependencies == (
    t2.id,
  )


def test_ref_parsing_union_and_ops(mem: sqlite3.Connection) -> None:
  assert parse_ref_path('sys.md') == 'sys.md'
  assert parse_ref_path('.tmp/notes.md') == '.tmp/notes.md'
  assert parse_ref_path('.buildkite/README.md') == '.buildkite/README.md'
  for bad_path in (
    '',
    'x' * 501,
    'a\nb',
    '/abs.md',
    'dir/',
    '.',
    '..',
    './cur.md',
    '../up.md',
    'a/../b.md',
    'a//b.md',
    'a\\b.md',
    'a\x00b.md',
  ):
    with pytest.raises(ProjectError):
      parse_ref_path(bad_path)

  for parser in (parse_ref_scope, parse_ref_description):
    assert parser('  L10-20  ') == 'L10-20'
    assert parser('   ') == ''
    assert parser('x' * 500) == 'x' * 500
    for bad_text in ('a\nb', 'a\rb', 'a\x00b', 'a\x07b', 'x' * 501):
      with pytest.raises(ProjectError):
        parser(bad_text)

  # Pass 1 merges identical (path, scope); Pass 2 collapses only when
  # (path, '') has required_reading=True, preserving first-seen slot.
  assert resolve_ref_union(
    (
      ('a.md', 'L1-10', 'first', False),
      ('b.md', '', 'whole ref', False),
      ('a.md', 'L1-10', 'first', True),
      ('a.md', 'L1-10', 'second', False),
      ('c.md', 'L5-9', 'slice reason', False),
      ('c.md', '', 'whole required', True),
      ('c.md', 'L12-15', '', False),
      ('b.md', 'L1-2', 'slice req', True),
    )
  ) == (
    RefView('a.md', 'L1-10', 'first; second', True, False),
    RefView('b.md', '', 'whole ref', False, False),
    RefView(
      'c.md',
      '',
      '[L5-9] slice reason; whole required',
      True,
      False,
    ),
    RefView('b.md', 'L1-2', 'slice req', True, False),
  )

  s1 = create_stage(
    mem, name='s1', outcome='Out', strategy='Strat', now=105
  )
  g1 = create_goal(mem, text='Goal', stages=[s1.id], now=106)
  t1 = _make_ready_task(mem, stage=s1.id, goal=g1.id, title='T1', now=110)

  # Upsert preserves position and unspecified fields.
  assert add_ref(mem, 'sys.md', description='System rules') == RefView(
    'sys.md', '', 'System rules', False, False
  )
  assert add_ref(
    mem, 'README.md', description='Root guide', required_reading=False
  ) == RefView('README.md', '', 'Root guide', False, False)
  assert add_ref(mem, 'sys.md', required_reading=True) == RefView(
    'sys.md', '', 'System rules', True, False
  )
  assert list_refs(mem) == [
    RefView('sys.md', '', 'System rules', True, False),
    RefView('README.md', '', 'Root guide', False, False),
  ]

  # Stage adds a slice on sys.md (collapses into whole-file required) and
  # a slice on README.md (kept separate because README.md is not required).
  add_ref(
    mem,
    'sys.md',
    scope='L1-5',
    description='Vocabulary',
    stage='s1',
  )
  add_ref(
    mem,
    'stage.md',
    scope='S1',
    description='Stage design',
    required_reading=False,
    stage='s1',
  )
  add_ref(
    mem,
    'README.md',
    scope='L10-20',
    description='Stage slice',
    required_reading=True,
    stage='s1',
  )
  assert list_refs(mem, stage='s1', direct=True) == [
    RefView('sys.md', 'L1-5', 'Vocabulary', False, False),
    RefView('stage.md', 'S1', 'Stage design', False, False),
    RefView('README.md', 'L10-20', 'Stage slice', True, False),
  ]
  assert list_refs(mem, stage='s1') == [
    RefView(
      'sys.md',
      '',
      'System rules; [L1-5] Vocabulary',
      True,
      False,
    ),
    RefView('README.md', '', 'Root guide', False, False),
    RefView('stage.md', 'S1', 'Stage design', False, False),
    RefView('README.md', 'L10-20', 'Stage slice', True, False),
  ]
  assert list_refs(mem, stage='s1', required_reading=True) == [
    RefView(
      'sys.md',
      '',
      'System rules; [L1-5] Vocabulary',
      True,
      False,
    ),
    RefView('README.md', 'L10-20', 'Stage slice', True, False),
  ]
  assert list_refs(mem, stage='s1', required_reading=False) == [
    RefView('README.md', '', 'Root guide', False, False),
    RefView('stage.md', 'S1', 'Stage design', False, False),
  ]

  add_ref(
    mem,
    'stage.md',
    scope='T1',
    description='Task focus',
    required_reading=True,
    task=t1.id,
  )
  add_ref(
    mem,
    '.tmp/notes.md',
    scope='notes',
    description='Working notes',
    task=t1.id,
  )
  assert list_refs(mem, task=t1.id, direct=True) == [
    RefView('stage.md', 'T1', 'Task focus', True, False),
    RefView('.tmp/notes.md', 'notes', 'Working notes', False, False),
  ]
  expected_task_refs = (
    RefView(
      'sys.md',
      '',
      'System rules; [L1-5] Vocabulary',
      True,
      False,
    ),
    RefView('README.md', '', 'Root guide', False, False),
    RefView('stage.md', 'S1', 'Stage design', False, False),
    RefView('README.md', 'L10-20', 'Stage slice', True, False),
    RefView('stage.md', 'T1', 'Task focus', True, False),
    RefView('.tmp/notes.md', 'notes', 'Working notes', False, False),
  )
  assert tuple(list_refs(mem, task=t1.id)) == expected_task_refs
  assert read_project(mem).refs == (
    RefView('sys.md', '', 'System rules', True, False),
    RefView('README.md', '', 'Root guide', False, False),
  )
  assert show_task(mem, t1.id).refs == expected_task_refs

  h_goal = read_handoff(mem)
  assert h_goal.focus_kind == 'goal'
  assert h_goal.refs == (
    RefView('sys.md', '', 'System rules', True, False),
    RefView('README.md', '', 'Root guide', False, False),
  )

  activate_task(mem, t1.id, now=115)
  h_task = read_handoff(mem)
  assert h_task.focus_kind == 'task'
  assert h_task.refs == expected_task_refs

  with pytest.raises(ProjectError, match='combine stage and task'):
    add_ref(mem, 'x.md', stage='s1', task=t1.id)
  with pytest.raises(ProjectError, match='combine stage and task'):
    list_refs(mem, stage='s1', task=t1.id)
  with pytest.raises(ProjectError, match='combine stage and task'):
    remove_ref(mem, 'x.md', stage='s1', task=t1.id)
  with pytest.raises(ProjectError, match='not found'):
    remove_ref(mem, 'missing.md')
  with pytest.raises(ProjectError, match='not found'):
    remove_ref(mem, 'stage.md', scope='S1', task=t1.id)

  assert remove_ref(mem, 'stage.md', scope='T1', task=t1.id) == (
    'stage.md',
    'T1',
  )
  assert [
    (r.path, r.scope) for r in list_refs(mem, task=t1.id, direct=True)
  ] == [('.tmp/notes.md', 'notes')]


def test_ref_live_filesystem_status(mem: sqlite3.Connection) -> None:
  tmp_base = Path(
    tempfile.mkdtemp(prefix='proj-ref-test-', dir='/dev/shm')
  )
  try:
    repo = tmp_base / 'repo'
    outside = tmp_base / 'outside'
    repo.mkdir()
    outside.mkdir()
    (repo / 'sys.md').write_text('ok\n', encoding='utf-8')
    (repo / 'bare_dir').mkdir()
    (repo / '.tmp').mkdir()
    (repo / '.tmp' / 'spike.md').write_text('spike\n', encoding='utf-8')
    (outside / 'secret.md').write_text('secret\n', encoding='utf-8')
    (repo / 'escape.md').symlink_to(outside / 'secret.md')
    (repo / 'broken.md').symlink_to(repo / 'nonexistent.md')

    add_ref(mem, 'sys.md', required_reading=True)
    add_ref(mem, '.tmp/spike.md')
    add_ref(mem, 'bare_dir')
    add_ref(mem, 'absent.md')
    add_ref(mem, 'escape.md')
    add_ref(mem, 'broken.md')

    got = list_refs(mem, root=repo)
    assert got == [
      RefView('sys.md', '', '', True, False),
      RefView('.tmp/spike.md', '', '', False, False),
      RefView('bare_dir', '', '', False, True),
      RefView('absent.md', '', '', False, True),
      RefView('escape.md', '', '', False, True),
      RefView('broken.md', '', '', False, True),
    ]
    assert update_project(
      mem, summary='Live check', root=repo
    ).refs == tuple(got)
    assert len(list_refs(mem)) == 6
  finally:
    shutil.rmtree(tmp_base, ignore_errors=True)
