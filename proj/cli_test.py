from __future__ import annotations

import base64
import json
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from click.testing import CliRunner

from proj.cli import project_group


@pytest.fixture
def shm_root() -> Iterator[Path]:
  d = Path(tempfile.mkdtemp(prefix='proj-cli-test-', dir='/dev/shm'))
  try:
    yield d
  finally:
    shutil.rmtree(d, ignore_errors=True)


def _invoke(
  runner: CliRunner, root: Path, args: list[str]
) -> tuple[int, str]:
  res = runner.invoke(project_group, ['--root', str(root), *args])
  return res.exit_code, res.output


def test_cli_end_to_end_workflow(shm_root: Path) -> None:
  runner = CliRunner()

  code, out = _invoke(
    runner,
    shm_root,
    [
      'create',
      'alpha',
      '--objective',
      'Build CLI',
      '--scope',
      'Core',
      '--non-goals',
      'GUI',
      '--constraints',
      'Strict',
      '--acceptance',
      'Tests pass',
      '--json',
    ],
  )
  assert code == 0
  assert json.loads(out)['charter_complete'] is True
  assert (shm_root / '.tmp' / 'alpha').is_dir()

  code, out = _invoke(
    runner, shm_root, ['update', 'alpha', '--summary', 'Started', '--json']
  )
  assert code == 0 and json.loads(out)['summary'] == 'Started'

  code, out = _invoke(runner, shm_root, ['list', '--json'])
  assert code == 0 and [x['name'] for x in json.loads(out)] == ['alpha']

  code, out = _invoke(
    runner,
    shm_root,
    [
      'stage',
      'create',
      'alpha',
      's1',
      '--outcome',
      'Stage 1 done',
      '--strategy',
      'Initial strategy',
      '--exit-evidence',
      'Ev 1',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['strategy'] == 'Initial strategy'
  assert (shm_root / '.tmp' / 'alpha' / 'stage-1').is_dir()

  code, out = _invoke(
    runner,
    shm_root,
    [
      'stage',
      'create',
      'alpha',
      's2',
      '--outcome',
      'Stage 2 done',
      '--depends-on',
      's1',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['dependencies'] == [1]

  code, out = _invoke(
    runner,
    shm_root,
    [
      'stage',
      'update',
      'alpha',
      's1',
      '--stage-name',
      'stage-one',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['name'] == 'stage-one'

  goal_txt = 'Deliver\nalpha!'
  code, out = _invoke(
    runner,
    shm_root,
    [
      'goal',
      'create',
      'alpha',
      '--text',
      goal_txt,
      '--stage',
      'stage-one',
    ],
  )
  assert code == 0 and out.strip() == 'Goal 1: active'

  code, out = _invoke(runner, shm_root, ['goal', 'text', 'alpha'])
  assert code == 0 and out == f'{goal_txt}\n'

  code, out = _invoke(runner, shm_root, ['goal', 'copy', 'alpha'])
  b64 = base64.b64encode(goal_txt.encode('utf-8')).decode('ascii')
  assert code == 0 and out == f'\x1b]52;c;{b64}\x07'

  code, out = _invoke(
    runner,
    shm_root,
    [
      'task',
      'create',
      'alpha',
      '--title',
      'T1',
      '--stage',
      'stage-one',
      '--goal',
      'active',
      '--kind',
      'build',
      '--purpose',
      'P',
      '--scope',
      'S',
      '--exclusions',
      'E',
      '--result',
      'R',
      '--completion-evidence',
      'CE',
      '--tag',
      'core',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['tags'] == ['core']
  assert json.loads(out)['kind'] == 'build'

  code, out = _invoke(
    runner,
    shm_root,
    ['task', 'ready', 'alpha', '--kind', 'build', '--json'],
  )
  assert code == 0 and [t['id'] for t in json.loads(out)] == [1]

  code, out = _invoke(
    runner, shm_root, ['task', 'activate', 'alpha', '1', '--kind', 'build']
  )
  assert code == 0 and out.strip() == 'Task 1: active'

  code, out = _invoke(
    runner, shm_root, ['task', 'add-log', 'alpha', '1', 'Progress']
  )
  assert code == 0 and out.strip() == 'Log 2'

  code, out = _invoke(
    runner,
    shm_root,
    ['decision', 'create', 'alpha', '--summary', 'Dec 1', '--task', '1'],
  )
  assert code == 0 and out.strip() == 'Decision 1'

  code, out = _invoke(
    runner,
    shm_root,
    [
      'evidence',
      'create',
      'alpha',
      '--claim',
      'Ev 1',
      '--task',
      '1',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['stage_id'] == 1

  code, out = _invoke(runner, shm_root, ['handoff', 'alpha', '--json'])
  hj = json.loads(out)
  assert hj['focus_kind'] == 'task' and hj['focus_id'] == 1
  assert len(hj['task_logs']) == 2

  code, out = _invoke(
    runner,
    shm_root,
    [
      'blocker',
      'create',
      'alpha',
      '--description',
      'Wait',
      '--required',
      'Go',
      '--task',
      '1',
    ],
  )
  assert code == 0 and out.strip() == 'Blocker 1: open'

  code, out = _invoke(
    runner,
    shm_root,
    ['blocker', 'resolve', 'alpha', '1', '--resolution', 'Unblocked'],
  )
  assert code == 0 and out.strip() == 'Blocker 1: resolved'

  code, out = _invoke(
    runner,
    shm_root,
    ['task', 'update', 'alpha', '1', '--no-goal', '--json'],
  )
  assert code == 0 and json.loads(out)['goal_id'] is None

  code, _ = _invoke(runner, shm_root, ['task', 'activate', 'alpha', '1'])
  assert code == 0
  code, _ = _invoke(runner, shm_root, ['task', 'complete', 'alpha', '1'])
  assert code == 0
  code, out = _invoke(
    runner,
    shm_root,
    [
      'stage',
      'achieve',
      'alpha',
      'stage-one',
      '--evidence',
      '1',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['status'] == 'achieved'

  code, out = _invoke(
    runner,
    shm_root,
    ['decision', 'list', 'alpha', '--no-task', '--json'],
  )
  assert code == 0 and json.loads(out) == {'items': [], 'has_more': False}

  code, out = _invoke(runner, shm_root, ['archive', 'alpha', '--json'])
  arch_j = json.loads(out)
  assert code == 0
  assert Path(arch_j['archive_path']).is_file()
  assert Path(arch_j['archive_dir']).is_dir()


def test_cli_error_cases(shm_root: Path) -> None:
  runner = CliRunner()
  _invoke(runner, shm_root, ['create', 'beta', '--objective', 'Beta'])
  _invoke(
    runner, shm_root, ['stage', 'create', 'beta', 's1', '--outcome', 'O']
  )
  _invoke(
    runner,
    shm_root,
    ['task', 'create', 'beta', '--title', 'T1', '--stage', 's1'],
  )

  for bad_args in (
    ['show', 'missing'],
    ['blocker', 'create', 'beta', '--description', 'D', '--required', 'R'],
    ['task', 'update', 'beta', '1', '--goal', '1', '--no-goal'],
    ['task', 'activate', 'beta', '1'],
    ['kind', 'create', 'beta', 'BAD', '--summary', 'Invalid'],
    ['kind', 'update', 'beta', 'missing', '--summary', 'Missing'],
  ):
    code, out = _invoke(runner, shm_root, bad_args)
    assert code != 0 and 'Error:' in out


def test_cli_kinds_strategy_and_task_dependencies(shm_root: Path) -> None:
  runner = CliRunner()
  _invoke(
    runner,
    shm_root,
    [
      'create',
      'gamma',
      '--objective',
      'Test kinds',
      '--scope',
      'S',
      '--non-goals',
      'N',
      '--constraints',
      'C',
      '--acceptance',
      'A',
    ],
  )
  code, out = _invoke(
    runner, shm_root, ['kind', 'list', 'gamma', '--json']
  )
  assert code == 0 and len(json.loads(out)) == 8

  code, out = _invoke(
    runner,
    shm_root,
    [
      'kind',
      'create',
      'gamma',
      'audit',
      '--summary',
      'Audit checks.',
      '--no-requires-strategy',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out) == {
    'name': 'audit',
    'summary': 'Audit checks.',
    'requires_strategy': False,
  }

  code, out = _invoke(
    runner,
    shm_root,
    [
      'kind',
      'update',
      'gamma',
      'audit',
      '--requires-strategy',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['requires_strategy'] is True

  _invoke(
    runner,
    shm_root,
    ['stage', 'create', 'gamma', 's1', '--outcome', 'Out'],
  )
  _invoke(
    runner,
    shm_root,
    [
      'stage',
      'update',
      'gamma',
      's1',
      '--strategy',
      'Step-by-step plan',
    ],
  )
  _invoke(
    runner,
    shm_root,
    [
      'task',
      'create',
      'gamma',
      '--title',
      'T1',
      '--stage',
      's1',
      '--purpose',
      'P',
      '--scope',
      'S',
      '--exclusions',
      'E',
      '--result',
      'R',
      '--completion-evidence',
      'CE',
    ],
  )
  code, out = _invoke(
    runner,
    shm_root,
    [
      'task',
      'create',
      'gamma',
      '--title',
      'T2',
      '--stage',
      's1',
      '--kind',
      'build',
      '--depends-on',
      '1',
      '--purpose',
      'P',
      '--scope',
      'S',
      '--exclusions',
      'E',
      '--result',
      'R',
      '--completion-evidence',
      'CE',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['dependencies'] == [1]

  code, out = _invoke(
    runner,
    shm_root,
    ['task', 'list', 'gamma', '--kind', 'build', '--json'],
  )
  assert code == 0 and [t['id'] for t in json.loads(out)] == [2]

  code, out = _invoke(
    runner,
    shm_root,
    ['task', 'remove-dependency', 'gamma', '2', '1', '--json'],
  )
  assert code == 0 and json.loads(out)['dependencies'] == []

  code, out = _invoke(
    runner,
    shm_root,
    ['task', 'add-dependency', 'gamma', '2', '1', '--json'],
  )
  assert code == 0 and json.loads(out)['dependencies'] == [1]

  code, out = _invoke(
    runner,
    shm_root,
    ['task', 'update', 'gamma', '1', '--kind', 'explore', '--json'],
  )
  assert code == 0 and json.loads(out)['kind'] == 'explore'

  code, out = _invoke(
    runner, shm_root, ['task', 'activate', 'gamma', '1', '--json']
  )
  assert code == 0 and json.loads(out)['status'] == 'active'

  code, out = _invoke(
    runner,
    shm_root,
    [
      'task',
      'create',
      'gamma',
      '--title',
      'T3',
      '--stage',
      's1',
      '--purpose',
      'P',
      '--scope',
      'S',
      '--exclusions',
      'E',
      '--result',
      'R',
      '--completion-evidence',
      'CE',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out)['kind'] is None

  code, out = _invoke(
    runner,
    shm_root,
    ['task', 'activate', 'gamma', '3', '--kind', 'build', '--json'],
  )
  activated = json.loads(out)
  assert code == 0
  assert activated['status'] == 'active' and activated['kind'] == 'build'


def test_cli_ref_commands_and_views(shm_root: Path) -> None:
  runner = CliRunner()
  (shm_root / 'sys.md').write_text('sys\n', encoding='utf-8')
  (shm_root / '.tmp').mkdir(exist_ok=True)
  (shm_root / '.tmp' / 'notes.md').write_text('notes\n', encoding='utf-8')

  code, _ = _invoke(
    runner,
    shm_root,
    [
      'create',
      'readproj',
      '--objective',
      'Test ref',
      '--scope',
      'S',
      '--non-goals',
      'N',
      '--constraints',
      'C',
      '--acceptance',
      'A',
    ],
  )
  assert code == 0
  code, _ = _invoke(
    runner,
    shm_root,
    [
      'stage',
      'create',
      'readproj',
      's1',
      '--outcome',
      'O',
      '--strategy',
      'S',
    ],
  )
  assert code == 0
  code, _ = _invoke(
    runner,
    shm_root,
    [
      'task',
      'create',
      'readproj',
      '--title',
      'T1',
      '--stage',
      's1',
      '--kind',
      'build',
      '--purpose',
      'P',
      '--scope',
      'S',
      '--exclusions',
      'E',
      '--result',
      'R',
      '--completion-evidence',
      'CE',
    ],
  )
  assert code == 0
  code, _ = _invoke(
    runner, shm_root, ['task', 'activate', 'readproj', '1']
  )
  assert code == 0

  code, out = _invoke(runner, shm_root, ['ref', 'add', '--help'])
  assert code == 0 and 'reference relationship' in out

  code, out = _invoke(
    runner,
    shm_root,
    [
      'ref',
      'add',
      'readproj',
      'sys.md',
      '--scope',
      'L1',
      '--description',
      'R1',
      '--required-reading',
    ],
  )
  assert (
    code == 0
    and out.strip() == 'Ref sys.md [L1] (required_reading=True): ok'
  )

  # Upserting without --description or --required-reading preserves them.
  code, out = _invoke(
    runner,
    shm_root,
    ['ref', 'add', 'readproj', 'sys.md', '--scope', 'L1', '--json'],
  )
  assert code == 0 and json.loads(out) == {
    'path': 'sys.md',
    'scope': 'L1',
    'description': 'R1',
    'required_reading': True,
    'missing': False,
  }

  code, out = _invoke(
    runner, shm_root, ['ref', 'add', 'readproj', 'proj-missing.md']
  )
  assert (
    code == 0
    and out.strip()
    == 'Ref proj-missing.md (required_reading=False): missing'
  )

  code, out = _invoke(
    runner,
    shm_root,
    [
      'ref',
      'add',
      'readproj',
      'sys.md',
      '--scope',
      '',
      '--desc',
      'G1',
      '--required-reading',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out) == {
    'path': 'sys.md',
    'scope': '',
    'description': 'G1',
    'required_reading': True,
    'missing': False,
  }

  code, out = _invoke(
    runner,
    shm_root,
    [
      'ref',
      'add',
      'readproj',
      'absent.md',
      '--stage',
      's1',
      '--scope',
      'L1-9',
      '--desc',
      'Stage ref',
    ],
  )
  assert (
    code == 0
    and out.strip()
    == 'Ref absent.md [L1-9] (required_reading=False): missing'
  )

  code, out = _invoke(
    runner, shm_root, ['ref', 'list', 'readproj', '--stage', 's1']
  )
  assert code == 0 and out.rstrip('\n') == (
    'Path             Scope  Required reading  Description  Status\n'
    '---------------  -----  ----------------  -----------  -------\n'
    'sys.md           -      True              [L1] R1; G1  ok\n'
    'proj-missing.md  -      False             -            missing\n'
    'absent.md        L1-9   False             Stage ref    missing'
  )

  code, out = _invoke(
    runner,
    shm_root,
    [
      'ref',
      'list',
      'readproj',
      '--stage',
      's1',
      '--no-required-reading',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out) == [
    {
      'path': 'proj-missing.md',
      'scope': '',
      'description': '',
      'required_reading': False,
      'missing': True,
    },
    {
      'path': 'absent.md',
      'scope': 'L1-9',
      'description': 'Stage ref',
      'required_reading': False,
      'missing': True,
    },
  ]

  code, out = _invoke(
    runner,
    shm_root,
    [
      'ref',
      'add',
      'readproj',
      '.tmp/notes.md',
      '--task',
      '1',
      '--scope',
      'sec 2',
      '--desc',
      'Task notes',
      '--required-reading',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out) == {
    'path': '.tmp/notes.md',
    'scope': 'sec 2',
    'description': 'Task notes',
    'required_reading': True,
    'missing': False,
  }

  code, out = _invoke(
    runner,
    shm_root,
    ['ref', 'list', 'readproj', '--task', '1', '--json'],
  )
  assert code == 0 and json.loads(out) == [
    {
      'path': 'sys.md',
      'scope': '',
      'description': '[L1] R1; G1',
      'required_reading': True,
      'missing': False,
    },
    {
      'path': 'proj-missing.md',
      'scope': '',
      'description': '',
      'required_reading': False,
      'missing': True,
    },
    {
      'path': 'absent.md',
      'scope': 'L1-9',
      'description': 'Stage ref',
      'required_reading': False,
      'missing': True,
    },
    {
      'path': '.tmp/notes.md',
      'scope': 'sec 2',
      'description': 'Task notes',
      'required_reading': True,
      'missing': False,
    },
  ]

  code, out = _invoke(
    runner,
    shm_root,
    ['ref', 'list', 'readproj', '--task', '1', '--direct', '--json'],
  )
  assert code == 0 and json.loads(out) == [
    {
      'path': '.tmp/notes.md',
      'scope': 'sec 2',
      'description': 'Task notes',
      'required_reading': True,
      'missing': False,
    }
  ]

  code, out = _invoke(runner, shm_root, ['show', 'readproj', '--json'])
  assert code == 0
  show_j = json.loads(out)
  assert show_j['refs'] == [
    {
      'path': 'sys.md',
      'scope': '',
      'description': '[L1] R1; G1',
      'required_reading': True,
      'missing': False,
    },
    {
      'path': 'proj-missing.md',
      'scope': '',
      'description': '',
      'required_reading': False,
      'missing': True,
    },
  ]

  code, out = _invoke(runner, shm_root, ['show', 'readproj'])
  assert code == 0 and out.rstrip('\n') == (
    'Name: readproj\n'
    'Status: active\n'
    'Charter complete: True\n'
    'Objective: Test ref\n'
    'Scope: S\n'
    'Non-goals: N\n'
    'Constraints: C\n'
    'Acceptance: A\n'
    'Summary: -\n'
    'Next action: -\n'
    f'Created: {show_j["created_at"]}\n'
    f'Updated: {show_j["updated_at"]}\n\n'
    'Required reading (1):\n'
    'Path    Scope  Description  Status\n'
    '------  -----  -----------  ------\n'
    'sys.md  -      [L1] R1; G1  ok\n\n'
    'References (1):\n'
    'Path             Scope  Description  Status\n'
    '---------------  -----  -----------  -------\n'
    'proj-missing.md  -      -            missing'
  )

  code, out = _invoke(
    runner,
    shm_root,
    ['update', 'readproj', '--summary', 'Updated', '--json'],
  )
  assert code == 0
  upd_j = json.loads(out)
  assert upd_j['summary'] == 'Updated'
  assert upd_j['refs'] == show_j['refs']

  code, upd_out = _invoke(
    runner,
    shm_root,
    ['update', 'readproj', '--next-action', 'Next step'],
  )
  assert code == 0
  code, out = _invoke(runner, shm_root, ['show', 'readproj', '--json'])
  assert code == 0
  after_upd_j = json.loads(out)
  assert upd_out.rstrip('\n') == (
    'Name: readproj\n'
    'Status: active\n'
    'Charter complete: True\n'
    'Objective: Test ref\n'
    'Scope: S\n'
    'Non-goals: N\n'
    'Constraints: C\n'
    'Acceptance: A\n'
    'Summary: Updated\n'
    'Next action: Next step\n'
    f'Created: {after_upd_j["created_at"]}\n'
    f'Updated: {after_upd_j["updated_at"]}\n\n'
    'Required reading (1):\n'
    'Path    Scope  Description  Status\n'
    '------  -----  -----------  ------\n'
    'sys.md  -      [L1] R1; G1  ok\n\n'
    'References (1):\n'
    'Path             Scope  Description  Status\n'
    '---------------  -----  -----------  -------\n'
    'proj-missing.md  -      -            missing'
  )

  code, out = _invoke(
    runner, shm_root, ['task', 'show', 'readproj', '1', '--json']
  )
  assert code == 0
  task_j = json.loads(out)
  assert task_j['refs'] == [
    {
      'path': 'sys.md',
      'scope': '',
      'description': '[L1] R1; G1',
      'required_reading': True,
      'missing': False,
    },
    {
      'path': 'proj-missing.md',
      'scope': '',
      'description': '',
      'required_reading': False,
      'missing': True,
    },
    {
      'path': 'absent.md',
      'scope': 'L1-9',
      'description': 'Stage ref',
      'required_reading': False,
      'missing': True,
    },
    {
      'path': '.tmp/notes.md',
      'scope': 'sec 2',
      'description': 'Task notes',
      'required_reading': True,
      'missing': False,
    },
  ]

  code, out = _invoke(runner, shm_root, ['task', 'show', 'readproj', '1'])
  started_at = task_j['task']['started_at']
  assert code == 0 and out.rstrip('\n') == (
    'ID: 1\n'
    'Status: active\n'
    'Kind: build\n'
    'Priority: 0\n'
    'Stage: 1\n'
    'Goal: -\n'
    'Deps: -\n'
    'Tags: -\n'
    'Title: T1\n'
    'Purpose: P\n'
    'Scope: S\n'
    'Exclusions: E\n'
    'Result: R\n'
    'Completion evidence: CE\n'
    f'Started: {started_at}\n'
    'Completed: -\n\n'
    'Required reading (2):\n'
    'Path           Scope  Description  Status\n'
    '-------------  -----  -----------  ------\n'
    'sys.md         -      [L1] R1; G1  ok\n'
    '.tmp/notes.md  sec 2  Task notes   ok\n\n'
    'References (2):\n'
    'Path             Scope  Description  Status\n'
    '---------------  -----  -----------  -------\n'
    'proj-missing.md  -      -            missing\n'
    'absent.md        L1-9   Stage ref    missing\n\n'
    'Logs (1):\n'
    'ID  Occurred    Kind     Message\n'
    '--  ----------  -------  --------------\n'
    f'1   {started_at}  started  Task activated\n\n'
    'Blockers (0):\n'
    'ID  Status  Goal  Stage  Task  Description  Required  Resolution\n'
    '--  ------  ----  -----  ----  -----------  --------  ----------\n\n'
    'Decisions (0):\n'
    'ID  Decided  Goal  Stage  Task  Summary\n'
    '--  -------  ----  -----  ----  -------\n\n'
    'Evidence (0):\n'
    'ID  Captured  Goal  Stage  Task  Claim  Source  Result\n'
    '--  --------  ----  -----  ----  -----  ------  ------'
  )

  code, out = _invoke(runner, shm_root, ['handoff', 'readproj', '--json'])
  assert code == 0
  handoff_j = json.loads(out)
  assert handoff_j['refs'] == task_j['refs']

  code, out = _invoke(runner, shm_root, ['handoff', 'readproj'])
  assert code == 0 and out.rstrip('\n') == (
    'Project: readproj\n'
    'Status: active\n'
    'Charter complete: True\n'
    'Objective: Test ref\n'
    'Summary: Updated\n'
    'Next action: Next step\n'
    'Focus: task 1\n\n'
    'Active task:\n'
    'ID: 1\n'
    'Kind: build\n'
    'Stage: 1 (s1)\n'
    'Stage strategy: S\n'
    'Goal: -\n'
    'Deps: -\n'
    'Title: T1\n'
    'Result: R\n'
    'Completion evidence: CE\n\n'
    'Required reading (2):\n'
    'Path           Scope  Description  Status\n'
    '-------------  -----  -----------  ------\n'
    'sys.md         -      [L1] R1; G1  ok\n'
    '.tmp/notes.md  sec 2  Task notes   ok\n\n'
    'References (2):\n'
    'Path             Scope  Description  Status\n'
    '---------------  -----  -----------  -------\n'
    'proj-missing.md  -      -            missing\n'
    'absent.md        L1-9   Stage ref    missing\n\n'
    'Task logs (1 of 1):\n'
    'ID  Occurred    Kind     Message\n'
    '--  ----------  -------  --------------\n'
    f'1   {started_at}  started  Task activated'
  )

  code, out = _invoke(
    runner,
    shm_root,
    [
      'ref',
      'remove',
      'readproj',
      'absent.md',
      '--scope',
      'L1-9',
      '--stage',
      's1',
      '--json',
    ],
  )
  assert code == 0 and json.loads(out) == {
    'removed': 'absent.md',
    'scope': 'L1-9',
  }

  code, out = _invoke(
    runner,
    shm_root,
    [
      'ref',
      'remove',
      'readproj',
      '.tmp/notes.md',
      '--scope',
      'sec 2',
      '--task',
      '1',
    ],
  )
  assert code == 0 and out.strip() == 'Removed ref: .tmp/notes.md [sec 2]'

  code, out = _invoke(
    runner,
    shm_root,
    ['ref', 'remove', 'readproj', 'proj-missing.md'],
  )
  assert code == 0 and out.strip() == 'Removed ref: proj-missing.md'

  code, out = _invoke(
    runner,
    shm_root,
    ['ref', 'add', 'readproj', 'x.md', '--stage', 's1', '--task', '1'],
  )
  assert code != 0 and 'Error:' in out

  # Text archive omits "(+ <dir_dest>)" when no directory exists.
  code, out = _invoke(runner, shm_root, ['archive', 'readproj'])
  assert code == 0 and ' (+ ' in out
  code, _ = _invoke(
    runner, shm_root, ['create', 'nodir', '--objective', 'Legacy']
  )
  assert code == 0
  shutil.rmtree(shm_root / '.tmp' / 'nodir')
  code, out = _invoke(runner, shm_root, ['archive', 'nodir'])
  assert (
    code == 0
    and out.strip().startswith('Archived nodir: ')
    and ' (+ ' not in out
  )
