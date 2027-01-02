from __future__ import annotations

import base64
import json
import sqlite3
from pathlib import Path

from click.testing import CliRunner

from proj.cli import project_group
from proj.storage import (
  DEFAULT_KIND_NAMES,
  DETAILS_MAX_LEN,
  kinds_db_path,
  load_task_kinds,
)


def test_help_reflects_sections_limits_effects_and_live_kinds(
  tmp_path: Path,
) -> None:
  runner = CliRunner()
  root_help = runner.invoke(
    project_group, ['--root', str(tmp_path), '--help']
  )
  assert root_help.exit_code == 0
  assert 'Project commands:' in root_help.output
  assert 'Work records:' in root_help.output
  assert 'Ledger records:' in root_help.output

  # --help must not create .tmp/.proj.sqlite3 and shows default kinds.
  create_help = runner.invoke(
    project_group, ['--root', str(tmp_path), 'task', 'create', '--help']
  )
  assert create_help.exit_code == 0
  assert not kinds_db_path(tmp_path).exists()
  assert f'<={DETAILS_MAX_LEN} chars' in create_help.output
  for kind in DEFAULT_KIND_NAMES:
    assert kind in create_help.output

  # Custom kind added in .tmp/.proj.sqlite3 appears in live --help.
  load_task_kinds(tmp_path)
  conn = sqlite3.connect(kinds_db_path(tmp_path))
  try:
    with conn:
      conn.execute(
        "INSERT INTO task_kind (name, summary) VALUES ('spike', 'Test')"
      )
  finally:
    conn.close()
  live_help = runner.invoke(
    project_group, ['--root', str(tmp_path), 'task', 'create', '--help']
  )
  assert live_help.exit_code == 0
  assert 'spike' in live_help.output

  # Side-effect commands note their effect in --help.
  act_help = runner.invoke(
    project_group, ['--root', str(tmp_path), 'task', 'activate', '--help']
  )
  assert act_help.exit_code == 0
  assert 'Side effects:' in act_help.output
  assert 'Requires:' in act_help.output


def test_end_to_end_cli_lifecycle_json_noop_history_and_errors(
  tmp_path: Path,
) -> None:
  runner = CliRunner()

  def run(*args: str) -> tuple[int, str, str]:
    res = runner.invoke(project_group, ['--root', str(tmp_path), *args])
    return res.exit_code, res.stdout, res.stderr

  code, out, err = run('create', 'demo', '--details', 'Line 1\nLine 2')
  assert code == 0, err
  assert 'Created demo:' in out

  code, out, _ = run('list')
  assert code == 0
  assert 'Line 1…' in out

  code, out, _ = run(
    'charter', 'update', 'demo', '--details', 'Line 1\nLine 2'
  )
  assert code == 0
  assert out.strip() == 'Charter: unchanged'

  code, out, _ = run('stage', 'create', 'demo', '--name', 'Core', '--json')
  assert code == 0
  st_data = json.loads(out)
  assert st_data['id'] == 1
  assert st_data['changed'] is True
  assert st_data['effects'] == []

  code, out, _ = run(
    'task',
    'create',
    'demo',
    '--stage',
    '1',
    '--kind',
    'build',
    '--name',
    'Build core',
    '--tag',
    'v2',
  )
  assert code == 0
  assert out.strip() == 'Task 1: queued'

  code, out, _ = run('task', 'activate', 'demo', '1')
  assert code == 0
  assert out.strip() == ('Task 1: active\nStage 1: active (was queued)')

  # Repeated activate is a no-op.
  code, out, _ = run('task', 'activate', 'demo', '1', '--json')
  assert code == 0
  noop_data = json.loads(out)
  assert noop_data['changed'] is False
  assert noop_data['effects'] == []

  # Clear tags via --clear-tags; conflicting --tag + --clear-tags errors.
  code, out, err = run(
    'task', 'update', 'demo', '1', '--tag', 'x', '--clear-tags'
  )
  assert code == 1
  assert out == ''
  assert 'Error:' in err

  code, out, _ = run('task', 'update', 'demo', '1', '--clear-tags')
  assert code == 0
  assert out.strip() == 'Task 1: active'

  code, out, _ = run('task', 'history', 'demo', '1')
  assert code == 0
  assert 'Audit ' in out

  # Goal text & OSC 52 copy.
  code, out, _ = run('goal', 'create', 'demo', '--text', 'Ship v2')
  assert code == 0
  assert 'Goal 1: queued' in out
  assert '0 proj goal text demo 1' in out

  code, out, _ = run('goal', 'text', 'demo', '1')
  assert code == 0
  assert out == 'Ship v2\n'

  code, out, _ = run('goal', 'copy', 'demo', '1')
  assert code == 0
  expected_b64 = base64.b64encode(b'Ship v2').decode('ascii')
  assert out == f'\x1b]52;c;{expected_b64}\x07'

  # Ledger records + handoff.
  assert (
    run('log', 'create', 'demo', '--task', '1', '--details', 'Log 1')[0]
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
      'evidence', 'create', 'demo', '--process', 'Test', '--result', 'Pass'
    )[0]
    == 0
  )

  code, out, _ = run('handoff', 'demo')
  assert code == 0
  assert 'Project: demo' in out
  assert 'Active task (1, build, stage 1): Build core' in out
  assert 'Open goal (1, queued):' in out

  # 64-bit integer overflow produces exit 1 with clean Error: on stderr.
  code, out, err = run('task', 'show', 'demo', str(1 << 80), '--json')
  assert code == 1
  assert out == ''
  assert 'Error:' in err

  # Archive project.
  code, out, _ = run('archive', 'demo')
  assert code == 0
  assert 'Archived demo:' in out
