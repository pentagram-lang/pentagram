from __future__ import annotations

import base64
import json
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import click
import pytest
from click.testing import CliRunner

from proj.cli import project_group
from proj.records import RECORD_SPECS
from proj.storage import (
  DEFAULT_KIND_NAMES,
  DEPS_MAX_ITEMS,
  DETAILS_MAX_LEN,
  LEDGER_MAX_LEN,
  NAME_MAX_LEN,
  READING_MAX_ITEMS,
  REF_MAX_ITEMS,
  TAGS_MAX_ITEMS,
  kinds_db_path,
  load_task_kinds,
)
from proj.storage.tst import ram_tempdir

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def shm_root() -> Iterator[Path]:
  with ram_tempdir(prefix='proj-cli-test-') as root:
    yield root


def _install_clock(
  monkeypatch: pytest.MonkeyPatch, start: int = 1000
) -> None:
  tick = start

  def fake_time() -> float:
    nonlocal tick
    current = tick
    tick += 1
    return float(current)

  monkeypatch.setattr(time, 'time', fake_time)


def _invoke(root: Path, *args: str) -> tuple[int, str, str]:
  res = CliRunner().invoke(project_group, ['--root', str(root), *args])
  return res.exit_code, res.stdout, res.stderr


def _walk_command_paths(
  group: click.Group, prefix: tuple[str, ...] = ()
) -> list[tuple[str, ...]]:
  paths = [prefix]
  for name, cmd in group.commands.items():
    sub = (*prefix, name)
    if isinstance(cmd, click.Group):
      paths.extend(_walk_command_paths(cmd, sub))
    else:
      paths.append(sub)
  return paths


def test_help_structural_sweep_across_all_commands(shm_root: Path) -> None:
  all_paths = _walk_command_paths(project_group)
  assert len(all_paths) >= 40

  outputs: dict[tuple[str, ...], str] = {}
  for path in all_paths:
    code, out, _ = _invoke(shm_root, *path, '--help')
    assert code == 0, f'Failed --help on {path}: {out}'
    outputs[path] = out
    for line in out.splitlines():
      stripped = line.strip()
      if stripped.startswith('Docs: '):
        doc_rel = stripped.removeprefix('Docs: ').strip()
        assert (REPO_ROOT / doc_rel).is_file(), (
          f'Broken Docs pointer on {path}: {doc_rel}'
        )

  assert not kinds_db_path(shm_root).exists()

  root_out = outputs[()]
  assert (
    'Project commands:' in root_out
    and 'Work records:' in root_out
    and 'Ledger records:' in root_out
  )

  task_create_help = outputs[('task', 'create')]
  for expected in (
    f'<={NAME_MAX_LEN} chars',
    f'<={DETAILS_MAX_LEN} chars',
    f'<={DEPS_MAX_ITEMS} items',
    f'<={TAGS_MAX_ITEMS} items',
    f'<={READING_MAX_ITEMS} items',
    f'<={REF_MAX_ITEMS} items',
  ):
    assert expected in task_create_help

  assert f'<={LEDGER_MAX_LEN} chars' in outputs[('task', 'block')]

  for rec_name, spec in RECORD_SPECS.items():
    for verb in spec.verbs:
      out = outputs[(rec_name, verb.name)]
      if verb.gate:
        assert 'Requires:' in out, (
          f'Missing Requires on {rec_name} {verb.name}'
        )
      if verb.effect:
        assert 'Side effects:' in out, (
          f'Missing Side effects on {rec_name} {verb.name}'
        )


def test_help_reflects_live_task_kinds_readonly(shm_root: Path) -> None:
  for sub in (('task', 'create'), ('task', 'update'), ('task', 'list')):
    _, out, _ = _invoke(shm_root, *sub, '--help')
    for kind in DEFAULT_KIND_NAMES:
      assert kind in out
  assert not kinds_db_path(shm_root).exists()

  load_task_kinds(shm_root)
  conn = sqlite3.connect(kinds_db_path(shm_root))
  try:
    with conn:
      conn.execute(
        "INSERT INTO task_kind (name, summary) VALUES ('spike', 'Test')"
      )
  finally:
    conn.close()

  for sub in (('task', 'create'), ('task', 'update'), ('task', 'list')):
    _, out, _ = _invoke(shm_root, *sub, '--help')
    assert 'spike' in out


@pytest.mark.parametrize(
  ('argv', 'expected_err'),
  [
    (
      ['stage', 'show', 'demo', '0'],
      'Error: Stage id must be a positive integer (got 0)\n',
    ),
    (
      ['stage', 'show', 'demo', '--', '-1'],
      'Error: Stage id must be a positive integer (got -1)\n',
    ),
    (
      ['stage', 'show', 'demo', str(1 << 80)],
      f'Error: Stage id exceeds SQLite 64-bit integer range '
      f'(got {1 << 80})\n',
    ),
    (
      ['task', 'show', 'demo', str(1 << 80), '--json'],
      f'Error: Task id exceeds SQLite 64-bit integer range '
      f'(got {1 << 80})\n',
    ),
    (
      ['task', 'list', 'demo', '--stage', '0'],
      'Error: Stage id must be a positive integer (got 0)\n',
    ),
    (
      ['task', 'list', 'demo', '--stage', str(1 << 80)],
      f'Error: Stage id exceeds SQLite 64-bit integer range '
      f'(got {1 << 80})\n',
    ),
    (
      ['task', 'history', 'demo', '1', '--limit', '0'],
      'Error: Limit must be a positive integer (got 0)\n',
    ),
    (
      ['task', 'history', 'demo', '1', '--limit', str(1 << 80)],
      f'Error: Limit exceeds SQLite 64-bit integer range '
      f'(got {1 << 80})\n',
    ),
    (
      ['log', 'list', 'demo', '--limit', '0'],
      'Error: Limit must be a positive integer (got 0)\n',
    ),
    (
      ['log', 'list', 'demo', '--limit', '-3'],
      'Error: Limit must be a positive integer (got -3)\n',
    ),
    (
      ['log', 'list', 'demo', '--limit', str(1 << 80)],
      f'Error: Limit exceeds SQLite 64-bit integer range '
      f'(got {1 << 80})\n',
    ),
    (
      ['log', 'list', 'demo', '--task', '0'],
      'Error: Task id must be a positive integer (got 0)\n',
    ),
    (
      ['decision', 'list', 'demo', '--limit', '0'],
      'Error: Limit must be a positive integer (got 0)\n',
    ),
    (
      ['evidence', 'list', 'demo', '--limit', '0'],
      'Error: Limit must be a positive integer (got 0)\n',
    ),
    (
      ['goal', 'text', 'demo', '0'],
      'Error: Goal id must be a positive integer (got 0)\n',
    ),
    (
      ['goal', 'copy', 'demo', str(1 << 80)],
      f'Error: Goal id exceeds SQLite 64-bit integer range '
      f'(got {1 << 80})\n',
    ),
  ],
)
def test_cli_rejects_non_positive_and_overflow_integers(
  shm_root: Path, argv: list[str], expected_err: str
) -> None:
  assert _invoke(shm_root, 'create', 'demo')[0] == 0
  assert _invoke(shm_root, *argv) == (1, '', expected_err)


def test_cli_click_parse_error_exits_2(shm_root: Path) -> None:
  assert _invoke(shm_root, 'stage', 'show', 'demo', 'abc') == (
    2,
    '',
    'Usage: proj stage show [OPTIONS] PROJECT STAGE_ID\n'
    "Try 'proj stage show --help' for help.\n\n"
    "Error: Invalid value for 'STAGE_ID': 'abc' is not a valid integer.\n",
  )


def test_cli_create_validation_replace_and_archive(
  shm_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  _install_clock(monkeypatch, start=1000)

  assert _invoke(
    shm_root,
    'create',
    'badproj',
    '--details',
    'x' * (DETAILS_MAX_LEN + 1),
  ) == (
    1,
    '',
    f'Error: Details exceeds limit of {DETAILS_MAX_LEN} characters '
    f'(got {DETAILS_MAX_LEN + 1})\n',
  )
  assert not (shm_root / '.tmp' / 'badproj.sqlite3').exists()

  db_path = shm_root / '.tmp' / 'demo.sqlite3'
  assert _invoke(
    shm_root, 'create', 'demo', '--details', 'Line 1\nLine 2'
  ) == (0, f'Created demo: {db_path}\n', '')

  code, out, err = _invoke(
    shm_root, 'create', 'demo', '--details', 'Fresh', '--replace', '--json'
  )
  assert (code, err) == (0, '')
  assert json.loads(out) == {
    'name': 'demo',
    'path': str(db_path),
    'archive_path': str(
      shm_root / '.tmp' / 'archive' / 'demo-1002.sqlite3'
    ),
    'archive_dir': str(shm_root / '.tmp' / 'archive' / 'demo-1002'),
  }

  assert _invoke(shm_root, 'archive', 'demo') == (
    0,
    f'Archived demo: {shm_root / ".tmp" / "archive" / "demo-1003.sqlite3"}'
    f' (+ {shm_root / ".tmp" / "archive" / "demo-1003"})\n',
    '',
  )


def test_cli_mutations_noop_effects_clear_and_goal_commands(
  shm_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  _install_clock(monkeypatch, start=2000)
  assert _invoke(shm_root, 'create', 'demo', '--details', 'Fresh')[0] == 0

  assert _invoke(shm_root, 'charter', 'update', 'demo') == (
    0,
    'Charter: unchanged\n',
    '',
  )
  assert _invoke(
    shm_root, 'charter', 'update', 'demo', '--details', ' Fresh '
  ) == (0, 'Charter: unchanged\n', '')

  assert _invoke(shm_root, 'stage', 'create', 'demo', '--name', 'S1') == (
    0,
    'Stage 1: queued\n',
    '',
  )
  assert _invoke(shm_root, 'stage', 'create', 'demo', '--name', 'S2') == (
    0,
    'Stage 2: queued\n',
    '',
  )
  assert _invoke(
    shm_root,
    'task',
    'create',
    'demo',
    '--stage',
    '1',
    '--kind',
    'build',
    '--name',
    'T1',
    '--tag',
    'v2',
  ) == (0, 'Task 1: queued\n', '')
  assert _invoke(
    shm_root,
    'task',
    'create',
    'demo',
    '--stage',
    '2',
    '--kind',
    'build',
    '--name',
    'T2',
  ) == (0, 'Task 2: queued\n', '')

  assert _invoke(shm_root, 'task', 'activate', 'demo', '1') == (
    0,
    'Task 1: active\nStage 1: active (was queued)\n',
    '',
  )

  code, out, err = _invoke(
    shm_root, 'task', 'activate', 'demo', '2', '--json'
  )
  assert (code, err) == (0, '')
  assert json.loads(out) == {
    'id': 2,
    'stage_id': 2,
    'kind': 'build',
    'name': 'T2',
    'details': None,
    'status': 'active',
    'block_reason': None,
    'depends_on': [],
    'tags': [],
    'reading': [],
    'ref': [],
    'created_at': 2004,
    'updated_at': 2006,
    'changed': True,
    'effects': [
      {'record': 'task', 'id': 1, 'from': 'active', 'to': 'queued'},
      {'record': 'stage', 'id': 1, 'from': 'active', 'to': 'queued'},
      {'record': 'stage', 'id': 2, 'from': 'queued', 'to': 'active'},
    ],
  }

  code, out, err = _invoke(
    shm_root, 'task', 'activate', 'demo', '2', '--json'
  )
  assert (code, err) == (0, '')
  assert json.loads(out) == {
    'id': 2,
    'stage_id': 2,
    'kind': 'build',
    'name': 'T2',
    'details': None,
    'status': 'active',
    'block_reason': None,
    'depends_on': [],
    'tags': [],
    'reading': [],
    'ref': [],
    'created_at': 2004,
    'updated_at': 2006,
    'changed': False,
    'effects': [],
  }

  assert _invoke(
    shm_root, 'task', 'update', 'demo', '1', '--tag', 'x', '--clear-tags'
  ) == (1, '', 'Error: Cannot pass both --tag and --clear-tags\n')
  assert _invoke(
    shm_root, 'task', 'update', 'demo', '1', '--clear-tags'
  ) == (0, 'Task 1: queued\n', '')

  assert _invoke(
    shm_root, 'goal', 'create', 'demo', '--text', 'Ship v2'
  ) == (
    0,
    'Goal 1: queued\n'
    'Project plane only; sync the harness goal with '
    '0 proj goal text demo 1 or 0 proj goal copy demo 1.\n',
    '',
  )
  assert _invoke(shm_root, 'goal', 'queue', 'demo', '1') == (
    0,
    'Goal 1: queued (unchanged)\n',
    '',
  )
  assert _invoke(shm_root, 'goal', 'text', 'demo', '1') == (
    0,
    'Ship v2\n',
    '',
  )
  expected_b64 = base64.b64encode(b'Ship v2').decode('ascii')
  assert _invoke(shm_root, 'goal', 'copy', 'demo', '1') == (
    0,
    f'\x1b]52;c;{expected_b64}\x07',
    '',
  )


def test_cli_views_show_list_history_and_handoff_text_and_json(
  shm_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  _install_clock(monkeypatch, start=3000)
  (shm_root / 'guide.md').write_text('guide', encoding='utf-8')

  assert (
    _invoke(
      shm_root,
      'create',
      'vtest',
      '--details',
      'Charter line 1\nCharter line 2',
      '--reading',
      'guide.md',
      'Core guide',
    )[0]
    == 0
  )
  assert (
    _invoke(
      shm_root,
      'stage',
      'create',
      'vtest',
      '--name',
      'Stage 1',
      '--details',
      'S1 line 1\nS1 line 2',
    )[0]
    == 0
  )
  assert (
    _invoke(
      shm_root,
      'task',
      'create',
      'vtest',
      '--stage',
      '1',
      '--kind',
      'build',
      '--name',
      'Task 1',
      '--details',
      'T1 line 1\nT1 line 2',
      '--tag',
      'views',
    )[0]
    == 0
  )
  assert _invoke(shm_root, 'task', 'activate', 'vtest', '1')[0] == 0
  assert (
    _invoke(
      shm_root,
      'goal',
      'create',
      'vtest',
      '--text',
      'Goal line 1\nGoal line 2',
    )[0]
    == 0
  )
  assert (
    _invoke(
      shm_root,
      'log',
      'create',
      'vtest',
      '--task',
      '1',
      '--details',
      'Log line 1\nLog line 2',
    )[0]
    == 0
  )
  assert (
    _invoke(
      shm_root,
      'decision',
      'create',
      'vtest',
      '--result',
      'Dec line 1\nDec line 2',
      '--rationale',
      'Rat full',
    )[0]
    == 0
  )
  assert (
    _invoke(
      shm_root,
      'decision',
      'create',
      'vtest',
      '--result',
      'Cancelled dec',
      '--rationale',
      'Old',
    )[0]
    == 0
  )
  assert _invoke(shm_root, 'decision', 'cancel', 'vtest', '2')[0] == 0
  assert (
    _invoke(
      shm_root,
      'evidence',
      'create',
      'vtest',
      '--process',
      'Proc full',
      '--result',
      'Ev line 1\nEv line 2',
    )[0]
    == 0
  )

  assert _invoke(shm_root, 'charter', 'show', 'vtest') == (
    0,
    'Details:\n'
    '  Charter line 1\n'
    '  Charter line 2\n'
    'Created: 3000\n'
    'Updated: 3000\n'
    '\n'
    'Required reading:\n'
    'Level    Status  Path      Reason\n'
    '-------  ------  --------  ----------\n'
    'charter  ok      guide.md  Core guide\n',
    '',
  )
  assert _invoke(shm_root, 'stage', 'show', 'vtest', '1') == (
    0,
    'ID: 1\n'
    'Name: Stage 1\n'
    'Status: active\n'
    'Ready: yes\n'
    'Deps: -\n'
    'Details:\n'
    '  S1 line 1\n'
    '  S1 line 2\n'
    'Created: 3001\n'
    'Updated: 3003\n'
    '\n'
    'Required reading:\n'
    'Level    Status  Path      Reason\n'
    '-------  ------  --------  ----------\n'
    'charter  ok      guide.md  Core guide\n'
    '\n'
    'Tasks:\n'
    'ID  Stage  Kind   Status  Ready  Deps  Tags   Name\n'
    '--  -----  -----  ------  -----  ----  -----  ------\n'
    '1   1      build  active  yes    -     views  Task 1\n',
    '',
  )
  assert _invoke(shm_root, 'task', 'show', 'vtest', '1') == (
    0,
    'ID: 1\n'
    'Stage: 1\n'
    'Kind: build\n'
    'Name: Task 1\n'
    'Status: active\n'
    'Ready: yes\n'
    'Deps: -\n'
    'Tags: views\n'
    'Blocker: -\n'
    'Details:\n'
    '  T1 line 1\n'
    '  T1 line 2\n'
    'Created: 3002\n'
    'Updated: 3003\n'
    '\n'
    'Required reading:\n'
    'Level    Status  Path      Reason\n'
    '-------  ------  --------  ----------\n'
    'charter  ok      guide.md  Core guide\n'
    '\n'
    'Active logs:\n'
    '  Log 1 (3005):\n'
    '    Log line 1\n'
    '    Log line 2\n',
    '',
  )
  assert _invoke(shm_root, 'goal', 'show', 'vtest', '1') == (
    0,
    'ID: 1\n'
    'Status: queued\n'
    'Blocker: -\n'
    'Text:\n'
    '  Goal line 1\n'
    '  Goal line 2\n'
    'Created: 3004\n'
    'Updated: 3004\n',
    '',
  )
  assert _invoke(shm_root, 'log', 'show', 'vtest', '1') == (
    0,
    'ID: 1\n'
    'Task: 1\n'
    'Status: active\n'
    'Details:\n'
    '  Log line 1\n'
    '  Log line 2\n'
    'Created: 3005\n'
    'Updated: 3005\n',
    '',
  )
  assert _invoke(shm_root, 'decision', 'show', 'vtest', '1') == (
    0,
    'ID: 1\n'
    'Status: active\n'
    'Result:\n'
    '  Dec line 1\n'
    '  Dec line 2\n'
    'Rationale: Rat full\n'
    'Created: 3006\n'
    'Updated: 3006\n',
    '',
  )
  assert _invoke(shm_root, 'evidence', 'show', 'vtest', '1') == (
    0,
    'ID: 1\n'
    'Status: active\n'
    'Process: Proc full\n'
    'Result:\n'
    '  Ev line 1\n'
    '  Ev line 2\n'
    'Created: 3009\n'
    'Updated: 3009\n',
    '',
  )

  assert _invoke(shm_root, 'stage', 'list', 'vtest', '--ready') == (
    0,
    'ID  Status  Ready  Deps  Name     Details\n'
    '--  ------  -----  ----  -------  ----------\n'
    '1   active  yes    -     Stage 1  S1 line 1…\n',
    '',
  )
  assert _invoke(
    shm_root, 'task', 'list', 'vtest', '--tag', 'views', '--ready'
  ) == (
    0,
    'ID  Stage  Kind   Status  Ready  Deps  Tags   Name\n'
    '--  -----  -----  ------  -----  ----  -----  ------\n'
    '1   1      build  active  yes    -     views  Task 1\n',
    '',
  )
  assert _invoke(shm_root, 'goal', 'list', 'vtest') == (
    0,
    'ID  Status  Text          Blocker\n'
    '--  ------  ------------  -------\n'
    '1   queued  Goal line 1…  -\n',
    '',
  )
  assert _invoke(shm_root, 'log', 'list', 'vtest', '--task', '1') == (
    0,
    'ID  Task  Status  Updated  Details\n'
    '--  ----  ------  -------  -----------\n'
    '1   1     active  3005     Log line 1…\n',
    '',
  )
  code, out, err = _invoke(shm_root, 'decision', 'list', 'vtest', '--json')
  assert (code, err) == (0, '')
  assert json.loads(out) == [
    {
      'id': 2,
      'result': 'Cancelled dec',
      'rationale': 'Old',
      'status': 'cancelled',
      'created_at': 3007,
      'updated_at': 3008,
    },
    {
      'id': 1,
      'result': 'Dec line 1\nDec line 2',
      'rationale': 'Rat full',
      'status': 'active',
      'created_at': 3006,
      'updated_at': 3006,
    },
  ]
  assert _invoke(
    shm_root, 'evidence', 'list', 'vtest', '--status', 'active'
  ) == (
    0,
    'ID  Status  Updated  Result\n'
    '--  ------  -------  ----------\n'
    '1   active  3009     Ev line 1…\n',
    '',
  )

  assert _invoke(shm_root, 'handoff', 'vtest') == (
    0,
    'Project: vtest\n'
    'Charter:\n'
    '  Charter line 1\n'
    '  Charter line 2\n'
    '\n'
    'Open goal (1, queued):\n'
    '  Text:\n'
    '    Goal line 1\n'
    '    Goal line 2\n'
    '\n'
    'Active stage (1): Stage 1\n'
    '  Deps: -\n'
    '  Details:\n'
    '    S1 line 1\n'
    '    S1 line 2\n'
    '\n'
    'Active task (1, build, stage 1): Task 1\n'
    '  Deps: -\n'
    '  Tags: views\n'
    '  Details:\n'
    '    T1 line 1\n'
    '    T1 line 2\n'
    '\n'
    'Required reading:\n'
    'Level    Status  Path      Reason\n'
    '-------  ------  --------  ----------\n'
    'charter  ok      guide.md  Core guide\n'
    '\n'
    'Active logs:\n'
    '  Log 1 (task 1, 3005):\n'
    '    Log line 1\n'
    '    Log line 2\n'
    '\n'
    'Active decisions:\n'
    '  Decision 1 (3006):\n'
    '    Dec line 1\n'
    '    Dec line 2\n'
    'Rationale omitted; run 0 proj decision show vtest ID\n'
    '\n'
    'Active evidence:\n'
    '  Evidence 1 (3009):\n'
    '    Ev line 1\n'
    '    Ev line 2\n'
    'Process omitted; run 0 proj evidence show vtest ID\n',
    '',
  )

  code_j, out_j, err_j = _invoke(shm_root, 'handoff', 'vtest', '--json')
  assert (code_j, err_j) == (0, '')
  assert json.loads(out_j) == {
    'project': 'vtest',
    'charter': {
      'id': 1,
      'details': 'Charter line 1\nCharter line 2',
      'reading': [{'path': 'guide.md', 'reason': 'Core guide'}],
      'ref': [],
      'created_at': 3000,
      'updated_at': 3000,
    },
    'open_goal': {
      'id': 1,
      'text': 'Goal line 1\nGoal line 2',
      'status': 'queued',
      'block_reason': None,
      'created_at': 3004,
      'updated_at': 3004,
    },
    'total_open_goals': 1,
    'active_stage': {
      'id': 1,
      'name': 'Stage 1',
      'details': 'S1 line 1\nS1 line 2',
      'status': 'active',
      'depends_on': [],
      'reading': [],
      'ref': [],
      'created_at': 3001,
      'updated_at': 3003,
    },
    'active_task': {
      'id': 1,
      'stage_id': 1,
      'kind': 'build',
      'name': 'Task 1',
      'details': 'T1 line 1\nT1 line 2',
      'status': 'active',
      'block_reason': None,
      'depends_on': [],
      'tags': ['views'],
      'reading': [],
      'ref': [],
      'created_at': 3002,
      'updated_at': 3003,
    },
    'reading': [
      {
        'path': 'guide.md',
        'reason': 'Core guide',
        'level': 'charter',
        'status': 'ok',
      }
    ],
    'ref': [],
    'blocked_tasks': [],
    'total_blocked_tasks': 0,
    'ready_tasks': [],
    'total_ready_tasks': 0,
    'ready_stages': [],
    'total_ready_stages': 0,
    'logs': [
      {
        'id': 1,
        'task_id': 1,
        'details': 'Log line 1\nLog line 2',
        'status': 'active',
        'created_at': 3005,
        'updated_at': 3005,
      }
    ],
    'total_logs': 1,
    'decisions': [
      {
        'id': 1,
        'result': 'Dec line 1\nDec line 2',
        'rationale': 'Rat full',
        'status': 'active',
        'created_at': 3006,
        'updated_at': 3006,
      }
    ],
    'total_decisions': 1,
    'evidence': [
      {
        'id': 1,
        'process': 'Proc full',
        'result': 'Ev line 1\nEv line 2',
        'status': 'active',
        'created_at': 3009,
        'updated_at': 3009,
      }
    ],
    'total_evidence': 1,
  }

  assert _invoke(shm_root, 'decision', 'history', 'vtest', '2') == (
    0,
    'Audit 1 (prior state at 3007):\n  status: active\n',
    '',
  )
  code_h, out_h, err_h = _invoke(
    shm_root, 'decision', 'history', 'vtest', '2', '--json'
  )
  assert (code_h, err_h) == (0, '')
  assert json.loads(out_h) == {
    'items': [
      {
        'audit_id': 1,
        'updated_at': 3007,
        'previous': {'status': 'active'},
      }
    ],
    'has_more': False,
  }
