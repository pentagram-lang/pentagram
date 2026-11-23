from __future__ import annotations

from proj.fmt import (
  HANDOFF_TEXT_LIMIT,
  escape_cell,
  format_blocker_list,
  format_goal_show,
  format_kind_list,
  format_project_show,
  format_ref_list,
  format_stage_list,
  format_task_list,
  format_task_show,
  limit_notice,
  render_handoff,
  render_kv,
  render_table,
  shorten_cell,
)
from proj.ops import (
  BlockerRecord,
  DecisionRecord,
  EvidenceRecord,
  GoalDetails,
  GoalView,
  HandoffData,
  KindRecord,
  ProjectView,
  RefView,
  StageView,
  TaskDetails,
  TaskLog,
  TaskView,
)


def test_escape_shorten_and_kv() -> None:
  assert escape_cell(None) == '-'
  assert escape_cell('') == '-'
  assert escape_cell('-') == '"-"'
  assert escape_cell(True) == 'True'
  assert escape_cell(42) == '42'
  assert escape_cell(()) == '-'
  assert escape_cell(('a', 'b')) == 'a, b'
  assert escape_cell('line1\nline2') == r'line1\nline2'
  assert escape_cell('café') == 'café'

  exact = 'a' * HANDOFF_TEXT_LIMIT
  assert shorten_cell(exact) == exact
  assert shorten_cell(exact + 'b') == exact + '…'
  with_nl = ('a' * (HANDOFF_TEXT_LIMIT - 1)) + '\nb'
  assert shorten_cell(with_nl) == f'{("a" * (HANDOFF_TEXT_LIMIT - 1))}\\n…'

  assert render_kv((('A', ''), ('B', '-'))) == 'A: -\nB: "-"'
  assert limit_notice(5, False) == ''
  assert (
    limit_notice(5, True)
    == 'Showing 5 rows; more exist. Pass --limit for more.'
  )


def test_render_table_empty_and_wide_chars() -> None:
  assert render_table(('ID', 'Name'), ()) == 'ID  Name\n--  ----'

  out = render_table(('Name', 'Note'), (('界a', 'x   '), ('hi', 'y')))
  assert out == 'Name  Note\n----  ----\n界a   x   \nhi    y'


def test_format_show_blocker_and_handoff() -> None:
  b = BlockerRecord(
    1, None, 1, 2, 'Stuck', '', '', 'Need key', 'open', 50, None, ''
  )
  assert format_blocker_list([b], 'open') == (
    'Blockers (status=open):\n'
    'ID  Status  Goal  Stage  Task  Description  Required  Resolution\n'
    '--  ------  ----  -----  ----  -----------  --------  ----------\n'
    '1   open    -     1      2     Stuck        Need key  -'
  )

  long_obj = 'x' * (HANDOFF_TEXT_LIMIT + 5)
  pv = ProjectView(
    'demo',
    'active',
    long_obj,
    'S',
    'N',
    'C',
    'A',
    'Sum',
    'Next',
    True,
    10,
    20,
    (),
  )
  assert format_project_show(
    ProjectView(
      'demo',
      'active',
      'Obj',
      'S',
      'N',
      'C',
      'A',
      'Sum',
      'Next',
      True,
      10,
      20,
      (),
    )
  ) == (
    'Name: demo\nStatus: active\nCharter complete: True\nObjective: Obj\n'
    'Scope: S\nNon-goals: N\nConstraints: C\nAcceptance: A\nSummary: Sum\n'
    'Next action: Next\nCreated: 10\nUpdated: 20'
  )

  assert format_kind_list(
    [KindRecord('build', 'Implement capability.', True)]
  ) == (
    'Kind   Requires strategy  Summary\n'
    '-----  -----------------  ---------------------\n'
    'build  True               Implement capability.'
  )

  stage = StageView(
    1,
    's1',
    'Out',
    'Strat',
    '',
    '',
    'Ex',
    1,
    'active',
    (),
    None,
    None,
    10,
    10,
  )
  assert format_stage_list([stage]) == (
    'ID  Name  Status  Deps  Outcome  Strategy  Exit evidence\n'
    '--  ----  ------  ----  -------  --------  -------------\n'
    '1   s1    active  -     Out      Strat     Ex'
  )

  goal = GoalView(1, 'Goal', 'active', '', (1,), 10, 10, None, 10)
  task = TaskView(
    2,
    1,
    1,
    'build',
    'T2',
    'P',
    'S',
    'E',
    'Res',
    'CE',
    'active',
    0,
    (1,),
    (),
    11,
    12,
    None,
    12,
  )
  assert format_task_list([task]) == (
    'ID  Status  Kind   Priority  Stage  Goal  Deps  Tags  Title\n'
    '--  ------  -----  --------  -----  ----  ----  ----  -----\n'
    '2   active  build  0         1      1     1     -     T2'
  )
  logs = (
    TaskLog(2, 2, 30, 'note', 'second'),
    TaskLog(1, 2, 20, 'started', 'first'),
  )
  decs = (DecisionRecord(1, 1, 1, 2, 'Use SQLite', '', '', '', 25),)
  evs = (EvidenceRecord(1, 1, 1, 2, 'Passed', '', 'ok', 26),)

  goal_out = format_goal_show(GoalDetails(goal, (task,), (b,), decs, evs))
  assert 'Blockers (1):\nID  Status' in goal_out
  assert 'Blockers (status=' not in goal_out

  task_out = format_task_show(TaskDetails(task, logs, (b,), decs, evs, ()))
  assert 'Kind: build\n' in task_out
  assert 'Deps: 1\n' in task_out
  assert 'Completion evidence: CE' in task_out
  assert (
    'Required reading (0):\n'
    'Path  Scope  Description  Status\n'
    '----  -----  -----------  ------\n\n'
    'References (0):\n'
    'Path  Scope  Description  Status\n'
    '----  -----  -----------  ------' in task_out
  )
  assert 'Blockers (1):\nID  Status' in task_out
  assert 'Blockers (status=' not in task_out

  blocked_t = TaskView(
    3,
    1,
    1,
    'explore',
    'T3',
    'P',
    'S',
    'E',
    'R',
    'CE',
    'blocked',
    0,
    (),
    (),
    11,
    None,
    None,
    12,
  )
  data = HandoffData(
    pv,
    goal,
    task,
    stage,
    (),
    (blocked_t,),
    (),
    'task',
    2,
    decs,
    3,
    evs,
    1,
    logs,
    2,
    (),
  )
  assert render_handoff(data) == (
    f'Project: demo\n'
    f'Status: active\n'
    f'Charter complete: True\n'
    f'Objective: {"x" * HANDOFF_TEXT_LIMIT}…\n'
    f'Summary: Sum\n'
    f'Next action: Next\n'
    f'Focus: task 2\n'
    f'\n'
    f'Active goal:\n'
    f'ID: 1\n'
    f'Stages: 1\n'
    f'Text: Goal\n'
    f'\n'
    f'Active task:\n'
    f'ID: 2\n'
    f'Kind: build\n'
    f'Stage: 1 (s1)\n'
    f'Stage strategy: Strat\n'
    f'Goal: 1\n'
    f'Deps: 1\n'
    f'Title: T2\n'
    f'Result: Res\n'
    f'Completion evidence: CE\n'
    f'\n'
    f'Blocked tasks (1):\n'
    f'ID  Kind     Stage  Goal  Title\n'
    f'--  -------  -----  ----  -----\n'
    f'3   explore  1      1     T3\n'
    f'\n'
    f'Decisions (1 of 3):\n'
    f'ID  Decided  Summary\n'
    f'--  -------  ----------\n'
    f'1   25       Use SQLite\n'
    f'\n'
    f'Evidence (1 of 1):\n'
    f'ID  Captured  Claim   Result\n'
    f'--  --------  ------  ------\n'
    f'1   26        Passed  ok\n'
    f'\n'
    f'Task logs (2 of 2):\n'
    f'ID  Occurred  Kind     Message\n'
    f'--  --------  -------  -------\n'
    f'1   20        started  first\n'
    f'2   30        note     second'
  )

  refs = (
    RefView('sys.md', '', 'Core agent rules', True, False),
    RefView('.tmp/notes.md', 'L1-20', 'Scratch notes', False, True),
  )
  assert format_ref_list(refs) == (
    'Path           Scope  Required reading  Description       Status\n'
    '-------------  -----  ----------------  ----------------  -------\n'
    'sys.md         -      True              Core agent rules  ok\n'
    '.tmp/notes.md  L1-20  False             Scratch notes     missing'
  )
  pv_ref = ProjectView(
    'demo',
    'active',
    'Obj',
    'S',
    'N',
    'C',
    'A',
    'Sum',
    'Next',
    True,
    10,
    20,
    refs,
  )
  assert format_project_show(pv_ref).endswith(
    '\n\nRequired reading (1):\n'
    'Path    Scope  Description       Status\n'
    '------  -----  ----------------  ------\n'
    'sys.md  -      Core agent rules  ok\n\n'
    'References (1):\n'
    'Path           Scope  Description    Status\n'
    '-------------  -----  -------------  -------\n'
    '.tmp/notes.md  L1-20  Scratch notes  missing'
  )
  pv_only_req = ProjectView(
    'demo',
    'active',
    'Obj',
    'S',
    'N',
    'C',
    'A',
    'Sum',
    'Next',
    True,
    10,
    20,
    (refs[0],),
  )
  assert 'Required reading (1):' in format_project_show(pv_only_req)
  assert 'References (' not in format_project_show(pv_only_req)

  task_ref_out = format_task_show(
    TaskDetails(task, logs, (b,), decs, evs, refs)
  )
  assert task_ref_out == (
    'ID: 2\n'
    'Status: active\n'
    'Kind: build\n'
    'Priority: 0\n'
    'Stage: 1\n'
    'Goal: 1\n'
    'Deps: 1\n'
    'Tags: -\n'
    'Title: T2\n'
    'Purpose: P\n'
    'Scope: S\n'
    'Exclusions: E\n'
    'Result: Res\n'
    'Completion evidence: CE\n'
    'Started: 12\n'
    'Completed: -\n\n'
    'Required reading (1):\n'
    'Path    Scope  Description       Status\n'
    '------  -----  ----------------  ------\n'
    'sys.md  -      Core agent rules  ok\n\n'
    'References (1):\n'
    'Path           Scope  Description    Status\n'
    '-------------  -----  -------------  -------\n'
    '.tmp/notes.md  L1-20  Scratch notes  missing\n\n'
    'Logs (2):\n'
    'ID  Occurred  Kind     Message\n'
    '--  --------  -------  -------\n'
    '2   30        note     second\n'
    '1   20        started  first\n\n'
    'Blockers (1):\n'
    'ID  Status  Goal  Stage  Task  Description  Required  Resolution\n'
    '--  ------  ----  -----  ----  -----------  --------  ----------\n'
    '1   open    -     1      2     Stuck        Need key  -\n\n'
    'Decisions (1):\n'
    'ID  Decided  Goal  Stage  Task  Summary\n'
    '--  -------  ----  -----  ----  ----------\n'
    '1   25       1     1      2     Use SQLite\n\n'
    'Evidence (1):\n'
    'ID  Captured  Goal  Stage  Task  Claim   Source  Result\n'
    '--  --------  ----  -----  ----  ------  ------  ------\n'
    '1   26        1     1      2     Passed  -       ok'
  )
  handoff_ref = render_handoff(
    HandoffData(
      pv_ref,
      goal,
      task,
      stage,
      (),
      (),
      (),
      'task',
      2,
      decs,
      1,
      evs,
      1,
      logs,
      2,
      refs,
    )
  )
  assert (
    'Completion evidence: CE\n\n'
    'Required reading (1):\n'
    'Path    Scope  Description       Status\n'
    '------  -----  ----------------  ------\n'
    'sys.md  -      Core agent rules  ok\n\n'
    'References (1):\n'
    'Path           Scope  Description    Status\n'
    '-------------  -----  -------------  -------\n'
    '.tmp/notes.md  L1-20  Scratch notes  missing\n\n'
    'Decisions (1 of 1):'
  ) in handoff_ref

  long_refs = (
    RefView(
      'long.md',
      's' * (HANDOFF_TEXT_LIMIT + 5),
      'd' * (HANDOFF_TEXT_LIMIT + 5),
      True,
      False,
    ),
  )
  long_handoff = render_handoff(
    HandoffData(
      pv_ref,
      None,
      None,
      None,
      (),
      (),
      (),
      None,
      None,
      (),
      0,
      (),
      0,
      (),
      0,
      long_refs,
    )
  )
  assert long_handoff == (
    'Project: demo\n'
    'Status: active\n'
    'Charter complete: True\n'
    'Objective: Obj\n'
    'Summary: Sum\n'
    'Next action: Next\n'
    'Focus: none\n\n'
    'Required reading (1):\n'
    f'Path     Scope{" " * (HANDOFF_TEXT_LIMIT - 4)}  '
    f'Description{" " * (HANDOFF_TEXT_LIMIT - 10)}  Status\n'
    f'-------  {"-" * (HANDOFF_TEXT_LIMIT + 1)}  '
    f'{"-" * (HANDOFF_TEXT_LIMIT + 1)}  ------\n'
    f'long.md  {"s" * HANDOFF_TEXT_LIMIT}…  '
    f'{"d" * HANDOFF_TEXT_LIMIT}…  ok'
  )

  # Table cells in render_handoff are escaped once by render_table.
  esc_handoff = render_handoff(
    HandoffData(
      pv_ref,
      None,
      None,
      None,
      (),
      (),
      (),
      None,
      None,
      (DecisionRecord(1, None, None, None, '-', '', '', '', 25),),
      1,
      (EvidenceRecord(1, None, None, None, 'Claim', '', '', 26),),
      1,
      (),
      0,
      (),
    )
  )
  assert '1   25       "-"\n' in esc_handoff
  assert '1   26        Claim  -' in esc_handoff
