from __future__ import annotations

import base64
import json
import sqlite3
from pathlib import Path

import click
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

REPO_ROOT = Path(__file__).resolve().parents[2]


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


def test_help_structural_sweep_across_all_commands(tmp_path: Path) -> None:
  runner = CliRunner()
  all_paths = _walk_command_paths(project_group)
  assert len(all_paths) >= 40

  for path in all_paths:
    res = runner.invoke(
      project_group, ['--root', str(tmp_path), *path, '--help']
    )
    assert res.exit_code == 0, f'Failed --help on {path}: {res.output}'
    # Every Docs: pointer in --help must resolve to a real repo file.
    for line in res.output.splitlines():
      stripped = line.strip()
      if stripped.startswith('Docs: '):
        doc_rel = stripped.removeprefix('Docs: ').strip()
        assert (REPO_ROOT / doc_rel).is_file(), (
          f'Broken Docs pointer on {path}: {doc_rel}'
        )

  # Sweeping --help across the CLI must not create .tmp/.proj.sqlite3.
  assert not kinds_db_path(tmp_path).exists()

  # Root help preserves the 3 sections.
  root_help = runner.invoke(
    project_group, ['--root', str(tmp_path), '--help']
  )
  assert 'Project commands:' in root_help.output
  assert 'Work records:' in root_help.output
  assert 'Ledger records:' in root_help.output

  # Live schema limits appear in generated --help options.
  task_create_help = runner.invoke(
    project_group, ['--root', str(tmp_path), 'task', 'create', '--help']
  ).output
  for expected in (
    f'<={NAME_MAX_LEN} chars',
    f'<={DETAILS_MAX_LEN} chars',
    f'<={DEPS_MAX_ITEMS} items',
    f'<={TAGS_MAX_ITEMS} items',
    f'<={READING_MAX_ITEMS} items',
    f'<={REF_MAX_ITEMS} items',
  ):
    assert expected in task_create_help

  block_help = runner.invoke(
    project_group, ['--root', str(tmp_path), 'task', 'block', '--help']
  ).output
  assert f'<={LEDGER_MAX_LEN} chars' in block_help

  # Every gated/side-effect verb in RECORD_SPECS reports it in --help.
  for rec_name, spec in RECORD_SPECS.items():
    for verb in spec.verbs:
      out = runner.invoke(
        project_group,
        ['--root', str(tmp_path), rec_name, verb.name, '--help'],
      ).output
      if verb.gate:
        assert 'Requires:' in out, (
          f'Missing Requires on {rec_name} {verb.name}'
        )
      if verb.effect:
        assert 'Side effects:' in out, (
          f'Missing Side effects on {rec_name} {verb.name}'
        )


def test_help_reflects_live_task_kinds_readonly(tmp_path: Path) -> None:
  runner = CliRunner()
  for sub in (('task', 'create'), ('task', 'update'), ('task', 'list')):
    out = runner.invoke(
      project_group, ['--root', str(tmp_path), *sub, '--help']
    ).output
    for kind in DEFAULT_KIND_NAMES:
      assert kind in out
  assert not kinds_db_path(tmp_path).exists()

  load_task_kinds(tmp_path)
  conn = sqlite3.connect(kinds_db_path(tmp_path))
  try:
    with conn:
      conn.execute(
        "INSERT INTO task_kind (name, summary) VALUES ('spike', 'Test')"
      )
  finally:
    conn.close()

  for sub in (('task', 'create'), ('task', 'update'), ('task', 'list')):
    out = runner.invoke(
      project_group, ['--root', str(tmp_path), *sub, '--help']
    ).output
    assert 'spike' in out


def test_overflow_and_non_positive_integers_exit_1_cleanly(
  tmp_path: Path,
) -> None:
  runner = CliRunner()
  assert (
    runner.invoke(
      project_group, ['--root', str(tmp_path), 'create', 'demo']
    ).exit_code
    == 0
  )
  cases = [
    ['stage', 'show', 'demo', '0'],
    ['stage', 'show', 'demo', '--', '-1'],
    ['stage', 'show', 'demo', str(1 << 80)],
    ['task', 'show', 'demo', str(1 << 80), '--json'],
    ['task', 'list', 'demo', '--stage', '0'],
    ['task', 'list', 'demo', '--stage', str(1 << 80)],
    ['task', 'history', 'demo', '1', '--limit', '0'],
    ['task', 'history', 'demo', '1', '--limit', str(1 << 80)],
    ['log', 'list', 'demo', '--limit', '0'],
    ['log', 'list', 'demo', '--limit', '-3'],
    ['log', 'list', 'demo', '--limit', str(1 << 80)],
    ['log', 'list', 'demo', '--task', '0'],
    ['decision', 'list', 'demo', '--limit', '0'],
    ['evidence', 'list', 'demo', '--limit', '0'],
    ['goal', 'text', 'demo', '0'],
    ['goal', 'copy', 'demo', str(1 << 80)],
  ]
  for argv in cases:
    res = runner.invoke(project_group, ['--root', str(tmp_path), *argv])
    assert res.exit_code == 1, f'Expected exit 1 for {argv}: {res.stderr}'
    assert res.stdout == ''
    assert res.stderr.startswith('Error: ')
    msg = res.stderr.removeprefix('Error: ').strip()
    assert msg and msg[0].isupper()

  # Click parse/type errors exit 2 on stderr.
  bad_type = runner.invoke(
    project_group,
    ['--root', str(tmp_path), 'stage', 'show', 'demo', 'abc'],
  )
  assert bad_type.exit_code == 2
  assert bad_type.stdout == ''
  assert bad_type.stderr != ''


def test_end_to_end_cli_lifecycle_noop_effects_replace_and_errors(
  tmp_path: Path,
) -> None:
  runner = CliRunner()

  def run(*args: str) -> tuple[int, str, str]:
    res = runner.invoke(project_group, ['--root', str(tmp_path), *args])
    return res.exit_code, res.stdout, res.stderr

  # Validation failure on create leaves no database behind.
  code, out, err = run(
    'create', 'badproj', '--details', 'x' * (DETAILS_MAX_LEN + 1)
  )
  assert code == 1
  assert out == ''
  assert err.startswith('Error: Details exceeds limit')
  assert not (tmp_path / '.tmp' / 'badproj.sqlite3').exists()

  code, out, err = run('create', 'demo', '--details', 'Line 1\nLine 2')
  assert code == 0, err
  assert 'Created demo:' in out

  # --replace archives previous project and reports it in text and JSON.
  code, out, err = run(
    'create', 'demo', '--details', 'Fresh', '--replace', '--json'
  )
  assert code == 0, err
  rep = json.loads(out)
  assert rep['archive_path'] is not None
  assert rep['archive_dir'] is not None

  # No-op charter update (no flags and identical details).
  code, out, _ = run('charter', 'update', 'demo')
  assert code == 0
  assert out.strip() == 'Charter: unchanged'
  code, out, _ = run('charter', 'update', 'demo', '--details', ' Fresh ')
  assert code == 0
  assert out.strip() == 'Charter: unchanged'

  # Create two stages and two tasks; test displacement effects in JSON.
  assert run('stage', 'create', 'demo', '--name', 'S1')[0] == 0
  assert run('stage', 'create', 'demo', '--name', 'S2')[0] == 0
  assert (
    run(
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
    )[0]
    == 0
  )
  assert (
    run(
      'task',
      'create',
      'demo',
      '--stage',
      '2',
      '--kind',
      'build',
      '--name',
      'T2',
    )[0]
    == 0
  )

  code, out, _ = run('task', 'activate', 'demo', '1')
  assert code == 0
  assert out.strip() == 'Task 1: active\nStage 1: active (was queued)'

  code, out, _ = run('task', 'activate', 'demo', '2', '--json')
  assert code == 0
  act2 = json.loads(out)
  assert act2['changed'] is True
  assert act2['effects'] == [
    {'record': 'task', 'id': 1, 'from': 'active', 'to': 'queued'},
    {'record': 'stage', 'id': 1, 'from': 'active', 'to': 'queued'},
    {'record': 'stage', 'id': 2, 'from': 'queued', 'to': 'active'},
  ]

  # Repeated activate is a no-op.
  code, out, _ = run('task', 'activate', 'demo', '2', '--json')
  assert code == 0
  noop_data = json.loads(out)
  assert noop_data['changed'] is False
  assert noop_data['effects'] == []

  # Clear flags and conflict checks.
  code, out, err = run(
    'task', 'update', 'demo', '1', '--tag', 'x', '--clear-tags'
  )
  assert code == 1
  assert out == ''
  assert err.startswith('Error: Cannot pass both --tag and --clear-tags')

  code, out, _ = run('task', 'update', 'demo', '1', '--clear-tags')
  assert code == 0
  assert out.strip() == 'Task 1: queued'

  # Goal lifecycle, no-op omits harness-sync reminder, text & OSC 52 copy.
  code, out, _ = run('goal', 'create', 'demo', '--text', 'Ship v2')
  assert code == 0
  assert 'Goal 1: queued' in out
  assert '0 proj goal text demo 1' in out

  code, out, _ = run('goal', 'queue', 'demo', '1')
  assert code == 0
  assert out.strip() == 'Goal 1: queued (unchanged)'
  assert 'harness' not in out

  code, out, _ = run('goal', 'text', 'demo', '1')
  assert code == 0
  assert out == 'Ship v2\n'

  code, out, _ = run('goal', 'copy', 'demo', '1')
  assert code == 0
  expected_b64 = base64.b64encode(b'Ship v2').decode('ascii')
  assert out == f'\x1b]52;c;{expected_b64}\x07'

  # Ledger records + handoff + archive.
  assert (
    run('log', 'create', 'demo', '--task', '2', '--details', 'Log 1')[0]
    == 0
  )
  assert (
    run(
      'decision',
      'create',
      'demo',
      '--result',
      'Dec 1',
      '--rationale',
      'Why',
    )[0]
    == 0
  )
  assert (
    run(
      'evidence',
      'create',
      'demo',
      '--process',
      'Test',
      '--result',
      'Pass',
    )[0]
    == 0
  )

  code, out, _ = run('handoff', 'demo')
  assert code == 0
  assert 'Project: demo' in out
  assert 'Active task (2, build, stage 2): T2' in out
  assert 'Open goal (1, queued):' in out

  code, out, _ = run('archive', 'demo')
  assert code == 0
  assert 'Archived demo:' in out


def test_cli_read_views_show_list_history_and_handoff_json_text(
  tmp_path: Path,
) -> None:
  (tmp_path / 'guide.md').write_text('guide', encoding='utf-8')
  runner = CliRunner()

  def run(*args: str) -> tuple[int, str, str]:
    res = runner.invoke(project_group, ['--root', str(tmp_path), *args])
    return res.exit_code, res.stdout, res.stderr

  assert (
    run(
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
    run(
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
    run(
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
  assert run('task', 'activate', 'vtest', '1')[0] == 0
  assert (
    run('goal', 'create', 'vtest', '--text', 'Goal line 1\nGoal line 2')[0]
    == 0
  )
  assert (
    run(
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
    run(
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
    run(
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
  assert run('decision', 'cancel', 'vtest', '2')[0] == 0
  assert (
    run(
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

  # All 7 show commands (text + JSON) print full multiline fields.
  for argv, expected in (
    (['charter', 'show', 'vtest'], 'Charter line 2'),
    (['stage', 'show', 'vtest', '1'], 'S1 line 2'),
    (['task', 'show', 'vtest', '1'], 'T1 line 2'),
    (['goal', 'show', 'vtest', '1'], 'Goal line 2'),
    (['log', 'show', 'vtest', '1'], 'Log line 2'),
    (['decision', 'show', 'vtest', '1'], 'Rat full'),
    (['evidence', 'show', 'vtest', '1'], 'Proc full'),
  ):
    code, out, err = run(*argv)
    assert code == 0, err
    assert expected in out
    code_j, out_j, err_j = run(*argv, '--json')
    assert code_j == 0, err_j
    assert isinstance(json.loads(out_j), dict)

  # List commands show first line + ellipsis; filters and JSON work.
  code, out, _ = run('stage', 'list', 'vtest', '--ready')
  assert code == 0 and 'S1 line 1…' in out
  code, out, _ = run('task', 'list', 'vtest', '--tag', 'views', '--ready')
  assert code == 0 and 'Task 1' in out
  code, out, _ = run('goal', 'list', 'vtest')
  assert code == 0 and 'Goal line 1…' in out
  code, out, _ = run('log', 'list', 'vtest', '--task', '1')
  assert code == 0 and 'Log line 1…' in out
  code, out, _ = run('decision', 'list', 'vtest', '--json')
  assert code == 0
  dec_rows = json.loads(out)
  assert len(dec_rows) == 2 and dec_rows[0]['id'] == 2
  code, out, _ = run('evidence', 'list', 'vtest', '--status', 'active')
  assert code == 0 and 'Ev line 1…' in out

  # Handoff excludes cancelled decision 2 while showing active decision 1.
  code, out, _ = run('handoff', 'vtest')
  assert code == 0
  assert 'Charter line 2' in out
  assert 'Dec line 2' in out
  assert 'Cancelled dec' not in out
  assert 'guide.md' in out
  code_j, out_j, _ = run('handoff', 'vtest', '--json')
  assert code_j == 0
  h_data = json.loads(out_j)
  assert h_data['total_decisions'] == 1
  assert (
    len(h_data['reading']) == 1 and h_data['reading'][0]['status'] == 'ok'
  )

  # History command (text + JSON) reflects status transition on decision 2.
  code, out, _ = run('decision', 'history', 'vtest', '2')
  assert code == 0 and 'status: active' in out
  code_j, out_j, _ = run('decision', 'history', 'vtest', '2', '--json')
  assert code_j == 0
  assert json.loads(out_j)['items'][0]['previous'] == {'status': 'active'}
