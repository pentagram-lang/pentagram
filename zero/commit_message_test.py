from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from zero.commit_message import (
  HeadCommit,
  check_commit_message,
  is_exempt_literal_line,
  read_head_commit,
)
from zero.lib import Diagnostic, ZeroError
from zero.tst import (
  clean_git_env,
  init_git_repo,
  ram_tempdir,
  run_git,
  scrub_git_environ,
)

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


@pytest.fixture
def shm_dir() -> Iterator[Path]:
  with ram_tempdir(prefix='zero-cm-test-') as root:
    yield root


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
    '$ devenv --no-tui shell -- pytest -W error zero proj '
    '--verbose --strict-markers\n'
    'https://example.com/very/long/url/that/exceeds/seventy-two/characters/here\n'
    'http://example.com/' + 'x/' * 30 + 'here\n'
    'zero/very/long/token/' + 'path/' * 12 + 'end\n'
    '`' + 'backtick literal ' * 5 + 'end`\n'
    '"' + 'double \\"quoted\\" ' * 5 + 'end"\n'
    "'" + "single \\'quoted\\' " * 5 + "end'\n"
    '\n\n'
  )
  assert check_commit_message(valid) == []
  assert check_commit_message('feat: ' + 'x' * 58) == []
  assert check_commit_message('feat: ' + 'x' * 58 + ' (#11)') == []
  assert check_commit_message('feat: ' + 'x' * 58 + ' (#9999)') == []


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
  assert check_commit_message('feat: add thing. (#11)') == [
    Diagnostic(
      'COMMIT_EDITMSG',
      'subject must match Conventional Commit format without trailing "."',
      1,
    )
  ]
  assert check_commit_message('feat: (#11)') == [
    Diagnostic(
      'COMMIT_EDITMSG',
      'subject must match Conventional Commit format without trailing "."',
      1,
    )
  ]

  assert check_commit_message('feat: ' + 'a' * 59) == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (65)', 1)
  ]
  assert check_commit_message('feat: ' + 'a' * 67) == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (73)', 1)
  ]
  assert check_commit_message('feat: ' + 'a' * 58 + ' (#10000)') == [
    Diagnostic(
      'COMMIT_EDITMSG',
      'subject with pull-request suffix exceeds 72 characters (73)',
      1,
    )
  ]
  assert check_commit_message('feat: ' + 'a' * 59 + ' (#11)') == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (65)', 1)
  ]
  assert check_commit_message('feat: ' + 'a' * 63 + ' (#11)') == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (69)', 1),
    Diagnostic(
      'COMMIT_EDITMSG',
      'subject with pull-request suffix exceeds 72 characters (75)',
      1,
    ),
  ]
  assert check_commit_message('feat: ' + 'a' * 58 + ' (#0)') == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (69)', 1)
  ]
  assert check_commit_message('feat: ' + 'a' * 58 + ' (#01)') == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (70)', 1)
  ]
  assert check_commit_message('feat: ' + 'a' * 58 + ' (#1\u0662)') == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (70)', 1)
  ]
  assert check_commit_message('feat: ' + 'a' * 55 + ' (#1) (#2)') == [
    Diagnostic('COMMIT_EDITMSG', 'subject exceeds 64 characters (66)', 1)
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


def test_read_head_commit(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  home_dir = shm_dir / 'home'
  home_dir.mkdir()
  repo_dir = shm_dir / 'repo'
  env = scrub_git_environ(monkeypatch, home_dir)

  init_git_repo(repo_dir, env=env)
  with pytest.raises(ZeroError, match='Failed to read HEAD commit'):
    read_head_commit(repo_dir)
  run_git(
    [
      'commit',
      '--allow-empty',
      '-q',
      '-m',
      'feat: initial commit',
      '-m',
      'Body prose.',
    ],
    repo=repo_dir,
    env=env,
  )
  sha = run_git(
    ['rev-parse', '--short', 'HEAD'],
    repo=repo_dir,
    env=env,
    capture_output=True,
  ).stdout.strip()
  head = read_head_commit(repo_dir)
  assert head == HeadCommit(
    short_sha=sha,
    subject='feat: initial commit',
    message='feat: initial commit\n\nBody prose.\n\n',
  )
  assert check_commit_message(head.message) == []

  def bad_stdout_run(
    cmd: Sequence[str],
    *,
    capture_output: bool,
    text: bool,
    encoding: str,
    check: bool,
  ) -> subprocess.CompletedProcess[str]:
    del capture_output, text, encoding, check
    return subprocess.CompletedProcess(
      args=list(cmd), returncode=0, stdout='malformed', stderr=''
    )

  monkeypatch.setattr('zero.commit_message.subprocess.run', bad_stdout_run)
  with pytest.raises(
    ZeroError, match='Failed to parse HEAD commit metadata'
  ):
    read_head_commit(repo_dir)


def test_commit_type_parity_across_tools(shm_dir: Path) -> None:
  repo = Path(__file__).resolve().parent.parent
  home_dir = shm_dir / 'home'
  home_dir.mkdir()
  repo_dir = shm_dir / 'repo'
  env = clean_git_env(home_dir)
  init_git_repo(repo_dir, env=env)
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
    run_git(
      ['commit', '--allow-empty', '-q', '-m', subject],
      repo=repo_dir,
      env=env,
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
