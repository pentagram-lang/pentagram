from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path

import click
import pytest

from zero.commit_message import (
  check_commit_message,
  is_exempt_literal_line,
  read_head_message,
)
from zero.lib import Diagnostic

CANONICAL_CLIFF_GROUPS: dict[str, str] = {
  'feat': '<!-- 0 -->🚀 Features',
  'fix': '<!-- 1 -->🐛 Bug Fixes',
  'refactor': '<!-- 2 -->🚜 Refactor',
  'doc': '<!-- 3 -->📚 Documentation',
  'perf': '<!-- 4 -->⚡ Performance',
  'style': '<!-- 5 -->🎨 Styling',
  'test': '<!-- 6 -->🧪 Testing',
  'chore': '<!-- 7 -->⚙️ Miscellaneous Tasks',
  'ci': '<!-- 7 -->⚙️ Miscellaneous Tasks',
  'revert': '<!-- 8 -->◀️ Revert',
}
REJECTED_COMMIT_TYPES = ('docs', 'build', 'unknown')


def _clean_git_env(home: Path) -> dict[str, str]:
  env = {
    key: value
    for key, value in os.environ.items()
    if not key.startswith('GIT_')
    and key not in {'HOME', 'XDG_CONFIG_HOME'}
  }
  env['HOME'] = str(home)
  env['XDG_CONFIG_HOME'] = str(home / '.config')
  env['GIT_CONFIG_GLOBAL'] = '/dev/null'
  env['GIT_CONFIG_NOSYSTEM'] = '1'
  return env


def _init_hermetic_git_repo(repo_dir: Path, env: dict[str, str]) -> None:
  subprocess.run(['git', 'init', '-q', str(repo_dir)], env=env, check=True)
  subprocess.run(
    ['git', '-C', str(repo_dir), 'config', 'user.name', 'Test'],
    env=env,
    check=True,
  )
  subprocess.run(
    [
      'git',
      '-C',
      str(repo_dir),
      'config',
      'user.email',
      'test@example.com',
    ],
    env=env,
    check=True,
  )


@pytest.fixture
def shm_dir() -> Iterator[Path]:
  d = Path(tempfile.mkdtemp(prefix='zero-cm-test-', dir='/dev/shm'))
  try:
    yield d
  finally:
    shutil.rmtree(d, ignore_errors=True)


def test_valid_commit_messages() -> None:
  types = (
    'feat',
    'fix',
    'doc',
    'perf',
    'refactor',
    'style',
    'test',
    'chore',
    'ci',
    'revert',
  )
  for kind in types:
    assert check_commit_message(f'{kind}: add thing') == []
    assert check_commit_message(f'{kind}(zero)!: add thing') == []

  valid = (
    'feat(zero): implement commit message check\n'
    '\n'
    'Short wrapped prose line.\n'
    '$ nix shell .#default -c pytest -W error zero proj --verbose --flag\n'
    'https://example.com/very/long/url/that/exceeds/seventy-two/characters/here\n'
    'http://example.com/' + 'x/' * 30 + 'here\n'
    'zero/very/long/token/' + 'path/' * 12 + 'end\n'
    '`' + 'backtick literal ' * 5 + 'end`\n'
    '"' + 'double \\"quoted\\" ' * 5 + 'end"\n'
    "'" + "single \\'quoted\\' " * 5 + "end'\n"
    '\n\n'
  )
  assert check_commit_message(valid) == []
  assert check_commit_message('feat: ' + 'x' * 66) == []


def test_invalid_commit_messages() -> None:
  assert check_commit_message('') == [
    Diagnostic('COMMIT_EDITMSG', 'commit message is empty', 1)
  ]
  assert check_commit_message('\n\n') == [
    Diagnostic('COMMIT_EDITMSG', 'commit message is empty', 1)
  ]

  bad_subject = 'build: wrong type and ends with period.'
  assert check_commit_message(bad_subject) == [
    Diagnostic(
      'COMMIT_EDITMSG',
      'subject must match Conventional Commit format without trailing "."',
      1,
    )
  ]
  assert check_commit_message('feat(a(b)): nested scope') == [
    Diagnostic(
      'COMMIT_EDITMSG',
      'subject must match Conventional Commit format without trailing "."',
      1,
    )
  ]
  assert check_commit_message('feat:x') == [
    Diagnostic(
      'COMMIT_EDITMSG',
      'subject must match Conventional Commit format without trailing "."',
      1,
    )
  ]

  long_sub = 'feat: ' + 'a' * 67
  assert check_commit_message(long_sub) == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 72 characters (73)', 1)
  ]

  msg = (
    'feat: valid subject\n'
    'missing blank line\n'
    + 'x ' * 40
    + '\n'
    + 'See https://example.com/'
    + 'x/' * 26
    + 'here\n'
    + '`bad ` inner backtick '
    + 'x' * 60
    + '`\n'
    + '"bad " inner quote '
    + 'x' * 60
    + '"\n'
    + '"escaped closing quote '
    + 'x' * 60
    + '\\"\n'
  )
  assert check_commit_message(msg) == [
    Diagnostic(
      'COMMIT_EDITMSG', 'line 2 after commit subject must be blank', 2
    ),
    Diagnostic(
      'COMMIT_EDITMSG', 'body line exceeds 72 characters (80)', 3
    ),
    Diagnostic(
      'COMMIT_EDITMSG', 'body line exceeds 72 characters (80)', 4
    ),
    Diagnostic(
      'COMMIT_EDITMSG', 'body line exceeds 72 characters (83)', 5
    ),
    Diagnostic(
      'COMMIT_EDITMSG', 'body line exceeds 72 characters (80)', 6
    ),
    Diagnostic(
      'COMMIT_EDITMSG', 'body line exceeds 72 characters (85)', 7
    ),
  ]


def test_is_exempt_literal_line_boundaries() -> None:
  assert is_exempt_literal_line('``') is True
  assert is_exempt_literal_line('""') is True
  assert is_exempt_literal_line("''") is True
  assert is_exempt_literal_line('"ok \\\\"') is True
  assert is_exempt_literal_line('"bad \\"') is False
  assert is_exempt_literal_line('$foo bar') is False


def test_read_head_message(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  home_dir = shm_dir / 'home'
  home_dir.mkdir()
  repo_dir = shm_dir / 'repo'
  env = _clean_git_env(home_dir)

  for key in list(os.environ):
    if key.startswith('GIT_') or key in {'HOME', 'XDG_CONFIG_HOME'}:
      monkeypatch.delenv(key, raising=False)
  monkeypatch.setenv('HOME', env['HOME'])
  monkeypatch.setenv('XDG_CONFIG_HOME', env['XDG_CONFIG_HOME'])
  monkeypatch.setenv('GIT_CONFIG_GLOBAL', env['GIT_CONFIG_GLOBAL'])
  monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', env['GIT_CONFIG_NOSYSTEM'])

  _init_hermetic_git_repo(repo_dir, env)
  with pytest.raises(
    click.ClickException, match='failed to read HEAD commit message'
  ):
    read_head_message(repo_dir)
  subprocess.run(
    [
      'git',
      '-C',
      str(repo_dir),
      'commit',
      '--allow-empty',
      '-q',
      '-m',
      'feat: initial commit',
      '-m',
      'Body prose.',
    ],
    env=env,
    check=True,
  )
  msg = read_head_message(repo_dir)
  assert msg == 'feat: initial commit\n\nBody prose.\n\n'
  assert check_commit_message(msg) == []


def test_commit_type_parity_across_tools(shm_dir: Path) -> None:
  repo = Path(__file__).resolve().parent.parent
  home_dir = shm_dir / 'home'
  home_dir.mkdir()
  repo_dir = shm_dir / 'repo'
  env = _clean_git_env(home_dir)
  _init_hermetic_git_repo(repo_dir, env)
  shutil.copy2(repo / 'cog.toml', repo_dir / 'cog.toml')

  canonical_subjects: list[tuple[str, str, str]] = []
  for kind in CANONICAL_CLIFF_GROUPS:
    canonical_subjects.append(
      (kind, f'plain-{kind}', f'{kind}: plain-{kind}')
    )
    canonical_subjects.append(
      (kind, f'scoped-{kind}', f'{kind}(zero)!: scoped-{kind}')
    )
  rejected_subjects: list[tuple[str, str, str]] = [
    (kind, f'rejected-{kind}', f'{kind}: rejected-{kind}')
    for kind in REJECTED_COMMIT_TYPES
  ]

  expected_zero = {
    **{subject: [] for _, _, subject in canonical_subjects},
    **{
      subject: [
        Diagnostic(
          'COMMIT_EDITMSG',
          'subject must match Conventional Commit format '
          'without trailing "."',
          1,
        )
      ]
      for _, _, subject in rejected_subjects
    },
  }
  actual_zero = {
    subject: check_commit_message(subject)
    for _, _, subject in [*canonical_subjects, *rejected_subjects]
  }
  assert actual_zero == expected_zero

  expected_cog = {
    **{subject: True for _, _, subject in canonical_subjects},
    **{subject: False for _, _, subject in rejected_subjects},
  }
  actual_cog: dict[str, bool] = {}
  for _, _, subject in [*canonical_subjects, *rejected_subjects]:
    proc = subprocess.run(
      ['cog', 'verify', subject],
      cwd=repo_dir,
      env=env,
      capture_output=True,
      text=True,
      check=False,
    )
    actual_cog[subject] = proc.returncode == 0
  assert actual_cog == expected_cog

  for _, _, subject in [*canonical_subjects, *rejected_subjects]:
    subprocess.run(
      [
        'git',
        '-C',
        str(repo_dir),
        'commit',
        '--allow-empty',
        '-q',
        '-m',
        subject,
      ],
      env=env,
      check=True,
    )
  cliff_proc = subprocess.run(
    [
      'git-cliff',
      '--config',
      str(repo / 'cliff.toml'),
      '--repository',
      str(repo_dir),
      '--workdir',
      str(repo_dir),
      '--context',
    ],
    cwd=repo_dir,
    env=env,
    capture_output=True,
    text=True,
    check=True,
  )
  raw_context: object = json.loads(cliff_proc.stdout)
  assert isinstance(raw_context, list)
  assert len(raw_context) == 1
  release = raw_context[0]
  assert isinstance(release, dict)
  raw_commits = release['commits']
  assert isinstance(raw_commits, list)

  actual_cliff_groups: dict[str, str] = {}
  for raw_commit in raw_commits:
    assert isinstance(raw_commit, dict)
    message = raw_commit['message']
    group = raw_commit['group']
    assert isinstance(message, str)
    assert isinstance(group, str)
    actual_cliff_groups[message] = group

  expected_cliff_groups = {
    message: CANONICAL_CLIFF_GROUPS[kind]
    for kind, message, _ in canonical_subjects
  }
  assert actual_cliff_groups == expected_cliff_groups
