from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from zero.lib import Diagnostic, ZeroError
from zero.repo_policy import check_repo_paths, check_repo_policy
from zero.tst import (
  init_git_repo,
  ram_tempdir,
  run_git,
  scrub_git_environ,
)


@pytest.fixture
def shm_dir() -> Iterator[Path]:
  with ram_tempdir(prefix='zero-policy-test-') as root:
    yield root


def test_valid_repo_paths() -> None:
  paths = [
    'README.md',
    'boot/lex/src/lex.rs',
    'boot/lex/src/lex_test.rs',
    'boot/tst/src/tst.rs',
    'boot/tst/src/tst_test.rs',
    'core/math.penta',
    'core/math.test.penta',
    'doc/README.md',
    'doc/README.test.md',
    'skills/SKILL.md',
  ]
  assert check_repo_paths(paths) == []


def test_banned_names_and_dirs() -> None:
  paths = [
    'AGENTS.md',
    'sub/AGENTS.override.md',
    'CLAUDE.md',
    'nested/CLAUDE.local.md',
    'GEMINI.md',
    '.agents/foo.md',
    'a/.claude/settings.json',
    '.codex/config.toml',
    'x/.gemini/rules.md',
  ]
  assert check_repo_paths(paths) == [
    Diagnostic(
      'AGENTS.md', "prohibited agent instruction file 'AGENTS.md'"
    ),
    Diagnostic(
      'sub/AGENTS.override.md',
      "prohibited agent instruction file 'AGENTS.override.md'",
    ),
    Diagnostic(
      'CLAUDE.md', "prohibited agent instruction file 'CLAUDE.md'"
    ),
    Diagnostic(
      'nested/CLAUDE.local.md',
      "prohibited agent instruction file 'CLAUDE.local.md'",
    ),
    Diagnostic(
      'GEMINI.md', "prohibited agent instruction file 'GEMINI.md'"
    ),
    Diagnostic('.agents/foo.md', "prohibited agent directory '.agents'"),
    Diagnostic(
      'a/.claude/settings.json', "prohibited agent directory '.claude'"
    ),
    Diagnostic(
      '.codex/config.toml', "prohibited agent directory '.codex'"
    ),
    Diagnostic(
      'x/.gemini/rules.md', "prohibited agent directory '.gemini'"
    ),
  ]


def test_test_path_rules() -> None:
  paths = [
    'tests/helper.py',
    'sub/test_dir/a.rs',
    'pkg/foo.py',
    'pkg/test_foo.py',
    'pkg/foo_test_extra.py',
    'pkg/foo.bar.test.md',
    'pkg/test_test.py',
    'pkg/foo.Test.md',
    'pkg/foo_test.test',
    'pkg/orphan_test.py',
    'other/foo_test.py',
  ]
  assert check_repo_paths(paths) == [
    Diagnostic(
      'tests/helper.py',
      "prohibited test directory 'tests'; use tst for test subjects",
    ),
    Diagnostic(
      'sub/test_dir/a.rs',
      "prohibited test directory 'test_dir'; use tst for test subjects",
    ),
    Diagnostic(
      'pkg/test_foo.py',
      "invalid test filename 'test_foo.py'; "
      'expected <stem>_test.<ext> or <stem>.test.<ext>',
    ),
    Diagnostic(
      'pkg/foo_test_extra.py',
      "invalid test filename 'foo_test_extra.py'; "
      'expected <stem>_test.<ext> or <stem>.test.<ext>',
    ),
    Diagnostic(
      'pkg/foo.bar.test.md',
      "invalid test filename 'foo.bar.test.md'; "
      'expected <stem>_test.<ext> or <stem>.test.<ext>',
    ),
    Diagnostic(
      'pkg/test_test.py',
      "invalid test filename 'test_test.py'; "
      'expected <stem>_test.<ext> or <stem>.test.<ext>',
    ),
    Diagnostic(
      'pkg/foo.Test.md',
      "invalid test filename 'foo.Test.md'; "
      'expected <stem>_test.<ext> or <stem>.test.<ext>',
    ),
    Diagnostic(
      'pkg/foo_test.test',
      "invalid test filename 'foo_test.test'; "
      'expected <stem>_test.<ext> or <stem>.test.<ext>',
    ),
    Diagnostic(
      'pkg/orphan_test.py',
      "test companion 'orphan_test.py' lacks "
      'non-test sibling orphan.<ext>',
    ),
    Diagnostic(
      'other/foo_test.py',
      "test companion 'foo_test.py' lacks non-test sibling foo.<ext>",
    ),
  ]


def test_check_repo_policy_skips_deleted_and_catches_broken_symlink(
  shm_dir: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  home = shm_dir / 'home'
  home.mkdir()
  repo = shm_dir / 'repo'
  env = scrub_git_environ(monkeypatch, home)
  init_git_repo(repo, env=env)
  (repo / 'CLAUDE.md').write_text('deleted', encoding='utf-8')
  (repo / 'ok.py').write_text('', encoding='utf-8')
  run_git(['add', 'CLAUDE.md', 'ok.py'], repo=repo, env=env)
  (repo / 'CLAUDE.md').unlink()
  (repo / 'AGENTS.md').symlink_to('missing-target')

  assert check_repo_policy(repo) == [
    Diagnostic(
      'AGENTS.md', "prohibited agent instruction file 'AGENTS.md'"
    )
  ]
  assert check_repo_policy(repo, inventory=['ok.py']) == []


def test_check_repo_policy_lstat_permission_error_fails_closed(
  shm_dir: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  repo = shm_dir / 'repo'
  repo.mkdir()
  target = repo / 'secret.md'
  target.write_text('# secret', encoding='utf-8')
  (repo / 'plain.txt').write_text('file', encoding='utf-8')
  real_lstat = os.lstat

  def deny_target(path: Path | str) -> os.stat_result:
    if Path(path) == target:
      raise PermissionError(13, 'denied')
    return real_lstat(path)

  monkeypatch.setattr(os, 'lstat', deny_target)
  assert check_repo_policy(repo, inventory=['plain.txt/child.md']) == []
  with pytest.raises(
    ZeroError, match=r'Failed to stat secret\.md: .*denied'
  ):
    check_repo_policy(repo, inventory=['secret.md'])


def test_vendor_snapshot_policy_scoping() -> None:
  paths = [
    'vendor/README.md',
    'vendor/dup.toml',
    'vendor/test.md',
    'vendor/foo-1.0.0/tests/helper.rs',
    'vendor/foo-1.0.0/src/test_helper.rs',
    'vendor/foo-1.0.0/src/foo_test.rs',
    'vendor/foo-1.0.0/AGENTS.md',
    'vendor/foo-1.0.0/.claude/foo',
    'vendor/foo-1.0.0/tests/.gemini/CLAUDE.md',
    'vendor/AGENTS.md',
    'vendor/.codex/config.toml',
  ]
  assert check_repo_paths(paths) == [
    Diagnostic(
      'vendor/test.md',
      "invalid test filename 'test.md'; "
      'expected <stem>_test.<ext> or <stem>.test.<ext>',
    ),
    Diagnostic(
      'vendor/foo-1.0.0/AGENTS.md',
      "prohibited agent instruction file 'AGENTS.md'",
    ),
    Diagnostic(
      'vendor/foo-1.0.0/.claude/foo',
      "prohibited agent directory '.claude'",
    ),
    Diagnostic(
      'vendor/foo-1.0.0/tests/.gemini/CLAUDE.md',
      "prohibited agent directory '.gemini'",
    ),
    Diagnostic(
      'vendor/foo-1.0.0/tests/.gemini/CLAUDE.md',
      "prohibited agent instruction file 'CLAUDE.md'",
    ),
    Diagnostic(
      'vendor/AGENTS.md',
      "prohibited agent instruction file 'AGENTS.md'",
    ),
    Diagnostic(
      'vendor/.codex/config.toml',
      "prohibited agent directory '.codex'",
    ),
  ]
