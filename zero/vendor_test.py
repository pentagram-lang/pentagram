from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from zero.lib import ZeroError
from zero.tst import (
  init_git_repo,
  ram_tempdir,
  run_git,
  scrub_git_environ,
)
from zero.vendor import (
  ALLOWED_LICENSES,
  _default_untracked_runner,
  check_vendor,
  eval_spdx,
  parse_spdx,
  split_snapshot_name,
)

SHA_A = 'a' * 40
SHA_B = 'b' * 40
SHA_C = 'c' * 40
VALID_JUSTIFICATION = (
  'Upstream major versions are required by separate workspace crates.'
)
UQUERY_EXPR = 'deps(//boot/..., 100, target_deps() + exec_deps())'


def _write(path: Path, text: str) -> None:
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(text, encoding='utf-8')


def _make_valid_repo(
  root: Path,
  *,
  with_duplicates: bool = False,
) -> tuple[Callable[[Path], list[str]], Callable[[Path], list[str]]]:
  _write(
    root / 'workspace.bzl',
    'rust_members = [\n    "boot/app",\n]\n',
  )
  _write(
    root / 'boot' / 'app' / 'BUCK',
    '\n'.join(
      [
        'load("@buck//:rules.bzl", "rust_library")',
        '',
        'rust_library(',
        '    name = "boot_app",',
        '    deps = [',
        '        "vendor//:alpha",',
        '    ],',
        ')',
        '',
      ]
    ),
  )

  vendor = root / 'vendor'
  vendor.mkdir(parents=True, exist_ok=True)
  _write(vendor / 'README.md', '# Vendor\n')
  _write(vendor / 'rules.bzl', '# rules\n')

  aliases = ['alpha']
  alias_blocks = [
    'load("//:rules.bzl", "alias")',
    '',
    'alias(',
    '    name = "alpha",',
    '    actual = "//alpha-1.0.0:alpha",',
    ')',
  ]
  if with_duplicates:
    alias_blocks.extend(
      [
        '',
        'alias(',
        '    name = "beta",',
        '    actual = "//beta-1.0.0:beta",',
        ')',
      ]
    )
    aliases.append('beta')
  _write(vendor / 'BUCK', '\n'.join(alias_blocks) + '\n')

  _write(
    vendor / 'alpha-1.0.0' / '.vendor.toml',
    f'url = "https://github.com/example/alpha"\nref = "{SHA_A}"\n',
  )
  _write(
    vendor / 'alpha-1.0.0' / 'Cargo.toml',
    '\n'.join(
      [
        '[package]',
        'name = "alpha"',
        'version = "1.0.0"',
        'license = "MIT OR Apache-2.0"',
        '',
      ]
    ),
  )
  alpha_lines = [
    'load("//:rules.bzl", "rust_library")',
    '',
    'rust_library(',
    '    name = "alpha",',
    '    version = "1.0.0",',
  ]
  if with_duplicates:
    alpha_lines.append('    deps = ["//beta-1.0.0:beta"],')
  alpha_lines.extend([')', ''])
  _write(vendor / 'alpha-1.0.0' / 'BUCK', '\n'.join(alpha_lines))

  uquery_targets = [
    '//boot/app:boot_app',
    'vendor//:alpha',
    'vendor//alpha-1.0.0:alpha',
  ]

  if with_duplicates:
    _write(
      vendor / 'beta-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/beta"\nref = "{SHA_B}"\n',
    )
    _write(
      vendor / 'beta-1.0.0' / 'Cargo.toml',
      '\n'.join(
        [
          '[package]',
          'name = "beta"',
          'version = "1.0.0"',
          'license = "Apache-2.0 WITH LLVM-exception"',
          '',
        ]
      ),
    )
    _write(
      vendor / 'beta-2.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/beta"\nref = "{SHA_C}"\n',
    )
    _write(
      vendor / 'beta-2.0.0' / 'Cargo.toml',
      '\n'.join(
        [
          '[package]',
          'name = "beta"',
          'version = "2.0.0"',
          'license = "(MIT OR Apache-2.0) AND Unicode-3.0"',
          '',
        ]
      ),
    )
    _write(
      vendor / 'dup.toml',
      '\n'.join(
        [
          'version = 1',
          '',
          '[[duplicate]]',
          'name = "beta"',
          'snapshots = ["beta-1.0.0", "beta-2.0.0"]',
          'consumers = ["boot/app"]',
          f'justification = "{VALID_JUSTIFICATION}"',
          '',
        ]
      ),
    )
    _write(
      vendor / 'beta-1.0.0' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          '',
          'rust_library(',
          '    name = "beta",',
          '    version = "1.0.0",',
          ')',
          '',
        ]
      ),
    )
    # beta-2.0.0 has an untouched upstream Meta BUCK file (ignored).
    _write(
      vendor / 'beta-2.0.0' / 'BUCK',
      'load("@fbcode_macros//build_defs:cpp.bzl", "cpp_library")\n',
    )
    uquery_targets.extend(
      ['vendor//beta-1.0.0:beta', 'vendor//beta-2.0.0:beta']
    )
  else:
    _write(vendor / 'dup.toml', 'version = 1\n')

  def uquery_runner(_repo: Path) -> list[str]:
    return list(uquery_targets)

  def untracked_runner(_repo: Path) -> list[str]:
    return []

  return uquery_runner, untracked_runner


def test_split_snapshot_name() -> None:
  assert split_snapshot_name('serde_json-1.0.145') == (
    'serde_json',
    '1.0.145',
  )
  assert split_snapshot_name('windows-sys-0.61.2') == (
    'windows-sys',
    '0.61.2',
  )
  assert split_snapshot_name('base64-0.22.1') == ('base64', '0.22.1')
  assert split_snapshot_name('foo-1-2') == ('foo', '1-2')
  assert split_snapshot_name('a-0') == ('a', '0')

  for bad in (
    '',
    '.hidden-1.0.0',
    '-1.0.0',
    'foo-',
    'foo-bar',
    'no_version',
  ):
    assert split_snapshot_name(bad) is None


def test_spdx_parse_and_eval() -> None:
  for lic in ALLOWED_LICENSES:
    expr = parse_spdx(lic)
    assert expr is not None
    assert eval_spdx(expr) is True

  passing = (
    '(MIT OR Apache-2.0) AND Unicode-3.0',
    'Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT',
    'MIT/Apache-2.0',
    'CC0-1.0 OR MIT-0 OR Apache-2.0',
    'MIT OR GPL-3.0 AND BSD-3-Clause',
    'Apache-2.0 WITH LLVM-exception',
  )
  for raw in passing:
    expr = parse_spdx(raw)
    assert expr is not None, raw
    assert eval_spdx(expr) is True, raw

  rejected = (
    'GPL-3.0-only',
    'MIT AND GPL-3.0',
    'Apache-2.0 WITH Unknown-exception',
    'MIT WITH Custom-exception',
  )
  for raw in rejected:
    expr = parse_spdx(raw)
    assert expr is not None, raw
    assert eval_spdx(expr) is False, raw

  malformed = (
    '',
    '   ',
    'MIT OR',
    'OR MIT',
    '(MIT',
    'MIT)',
    '()',
    'MIT Apache-2.0',
    'MIT WITH',
    'MIT WITH AND',
    'MIT WITH A WITH B',
  )
  for raw in malformed:
    assert parse_spdx(raw) is None, raw


def test_valid_repo_passes_with_and_without_duplicates() -> None:
  for with_dups in (False, True):
    with ram_tempdir(prefix='vendor-valid-') as root:
      uquery, untracked = _make_valid_repo(root, with_duplicates=with_dups)
      diags = check_vendor(
        root, uquery_runner=uquery, untracked_runner=untracked
      )
      assert diags == []


def test_vendor_dir_missing_and_not_directory() -> None:
  with ram_tempdir(prefix='vendor-missing-') as root:
    diags = check_vendor(root)
    assert [d.format() for d in diags] == [
      'vendor: directory does not exist'
    ]
    (root / 'vendor').write_text('not a dir', encoding='utf-8')
    diags = check_vendor(root)
    assert [d.format() for d in diags] == ['vendor: must be a directory']


def test_layout_and_snapshot_metadata_errors() -> None:
  with ram_tempdir(prefix='vendor-layout-') as root:
    uquery, untracked = _make_valid_repo(root)
    (root / 'vendor' / 'extra.txt').write_text('bad', encoding='utf-8')
    (root / 'vendor' / '.DS_Store').write_text('bad', encoding='utf-8')
    (root / 'vendor' / '.hidden').mkdir()
    (root / 'vendor' / 'no-version').mkdir()
    (root / 'vendor' / 'bad-1.0.0').mkdir()
    (root / 'vendor' / 'link').symlink_to(root / 'vendor' / 'alpha-1.0.0')
    _write(
      root / 'vendor' / 'alpha-1.0.0' / '.vendor.toml',
      f'url = "  "\nref = "{SHA_A.upper()}"\nextra = true\n',
    )

    diags = check_vendor(
      root, uquery_runner=uquery, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'vendor/.DS_Store: unexpected top-level entry in vendor/',
      'vendor/.hidden: unexpected hidden directory in vendor/',
      'vendor/alpha-1.0.0/.vendor.toml: '
      'snapshot metadata must contain strictly url and ref',
      'vendor/alpha-1.0.0/.vendor.toml: '
      'url must be a non-empty stripped string',
      'vendor/alpha-1.0.0/.vendor.toml: '
      'ref must be a 40-character lowercase hex commit SHA',
      'vendor/bad-1.0.0/.vendor.toml: '
      'missing .vendor.toml snapshot metadata',
      'vendor/extra.txt: unexpected top-level entry in vendor/',
      'vendor/link: unexpected symlink in vendor/',
      'vendor/no-version: '
      "snapshot directory must match '<name>-<version>'",
      'vendor/bad-1.0.0: unused vendor snapshot directory',
    ]


def test_dup_ledger_validation_errors() -> None:
  with ram_tempdir(prefix='vendor-dup-missing-') as root:
    uquery, untracked = _make_valid_repo(root)
    (root / 'vendor' / 'dup.toml').unlink()
    diags = check_vendor(
      root, uquery_runner=uquery, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'vendor/dup.toml: missing duplicate ledger vendor/dup.toml'
    ]

  with ram_tempdir(prefix='vendor-dup-bool-') as root:
    uquery, untracked = _make_valid_repo(root)
    _write(
      root / 'vendor' / 'dup.toml',
      '\n'.join(
        [
          'version = true',
          'unknown = 1',
          '',
          '[[duplicate]]',
          'name = "stale"',
          'snapshots = ["stale-1.0.0", "stale-2.0.0"]',
          'consumers = ["boot/app"]',
          f'justification = "{VALID_JUSTIFICATION}"',
          '',
        ]
      ),
    )
    diags = check_vendor(
      root, uquery_runner=uquery, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'vendor/dup.toml: unexpected top-level keys: unknown',
      'vendor/dup.toml: version must be integer 1',
      "vendor/dup.toml: duplicate entry 'stale' does not match any "
      'duplicated snapshot group',
    ]

  with ram_tempdir(prefix='vendor-dup-shapes-') as root:
    uquery, untracked = _make_valid_repo(root)
    _write(
      root / 'vendor' / 'dup.toml',
      'version = 1\nduplicate = "not-a-list"\n',
    )
    assert [
      d.format()
      for d in check_vendor(
        root, uquery_runner=uquery, untracked_runner=untracked
      )
    ] == ['vendor/dup.toml: duplicate must be a list of tables']

    _write(
      root / 'vendor' / 'dup.toml',
      'version = 1\nduplicate = ["not-a-table", {}]\n',
    )
    assert [
      d.format()
      for d in check_vendor(
        root, uquery_runner=uquery, untracked_runner=untracked
      )
    ] == [
      'vendor/dup.toml: duplicate[0] entry must be a table',
      'vendor/dup.toml: duplicate[1] missing keys: '
      'consumers, justification, name, snapshots',
      'vendor/dup.toml: duplicate[1] name must be a non-empty stripped '
      'string',
    ]

  with ram_tempdir(prefix='vendor-dup-entries-') as root:
    uquery, untracked = _make_valid_repo(root, with_duplicates=True)
    _write(root / 'vendor' / 'dup.toml', 'version = 1\n')
    assert [
      d.format()
      for d in check_vendor(
        root, uquery_runner=uquery, untracked_runner=untracked
      )
    ] == [
      "vendor/dup.toml: missing duplicate entry for 'beta'",
    ]

    _write(
      root / 'vendor' / 'dup.toml',
      '\n'.join(
        [
          'version = 1',
          '',
          '[[duplicate]]',
          'name = "beta"',
          'snapshots = ["beta-1.0.0", "beta-1.0.0"]',
          'consumers = ["  "]',
          'justification = "Minor vendored source changes needed here."',
          'extra = 1',
          '',
          '[[duplicate]]',
          'name = "beta"',
          'snapshots = ["beta-1.0.0", "beta-2.0.0"]',
          'consumers = ["boot/app"]',
          'justification = "too short"',
          '',
        ]
      ),
    )
    assert [
      d.format()
      for d in check_vendor(
        root, uquery_runner=uquery, untracked_runner=untracked
      )
    ] == [
      'vendor/dup.toml: duplicate[0] unexpected keys: extra',
      "vendor/dup.toml: duplicate entry 'beta' snapshots must uniquely "
      "match ['beta-1.0.0', 'beta-2.0.0']",
      "vendor/dup.toml: duplicate entry 'beta' consumers must be a "
      'non-empty list of non-empty stripped strings',
      "vendor/dup.toml: duplicate entry 'beta' justification must be at "
      'least 20 characters and not a placeholder',
      "vendor/dup.toml: duplicate entry 'beta' repeated",
    ]


def test_hygiene_and_untracked_files() -> None:
  with ram_tempdir(prefix='vendor-hygiene-') as root:
    uquery, _untracked = _make_valid_repo(root)
    snap = root / 'vendor' / 'alpha-1.0.0'
    (snap / '.git').mkdir()
    (snap / '.git' / 'AGENTS.md').write_text('inside git', 'utf-8')
    for fname in (
      '.gitattributes',
      '.gitmodules',
      'AGENTS.md',
      'AGENTS.override.md',
      'CLAUDE.md',
      'CLAUDE.local.md',
      'CODEX.md',
      'GEMINI.md',
      'SKILL.md',
    ):
      (snap / fname).write_text('bad', encoding='utf-8')
    for dname in ('.agents', '.claude', '.codex', '.gemini'):
      (snap / dname).mkdir()
    (root / 'vendor' / 'AGENTS.md').write_text('top bad', 'utf-8')

    diags = check_vendor(
      root,
      uquery_runner=uquery,
      untracked_runner=lambda _r: ['vendor/alpha-1.0.0/target/debug.o'],
    )
    assert [d.format() for d in diags] == [
      "vendor/AGENTS.md: forbidden vendor file 'AGENTS.md'",
      "vendor/alpha-1.0.0/.agents: forbidden vendor directory '.agents'",
      "vendor/alpha-1.0.0/.claude: forbidden vendor directory '.claude'",
      "vendor/alpha-1.0.0/.codex: forbidden vendor directory '.codex'",
      "vendor/alpha-1.0.0/.gemini: forbidden vendor directory '.gemini'",
      "vendor/alpha-1.0.0/.git: forbidden vendor directory '.git'",
      'vendor/alpha-1.0.0/.gitattributes: '
      "forbidden vendor file '.gitattributes'",
      'vendor/alpha-1.0.0/.gitmodules: '
      "forbidden vendor file '.gitmodules'",
      "vendor/alpha-1.0.0/AGENTS.md: forbidden vendor file 'AGENTS.md'",
      'vendor/alpha-1.0.0/AGENTS.override.md: '
      "forbidden vendor file 'AGENTS.override.md'",
      'vendor/alpha-1.0.0/CLAUDE.local.md: '
      "forbidden vendor file 'CLAUDE.local.md'",
      "vendor/alpha-1.0.0/CLAUDE.md: forbidden vendor file 'CLAUDE.md'",
      "vendor/alpha-1.0.0/CODEX.md: forbidden vendor file 'CODEX.md'",
      "vendor/alpha-1.0.0/GEMINI.md: forbidden vendor file 'GEMINI.md'",
      "vendor/alpha-1.0.0/SKILL.md: forbidden vendor file 'SKILL.md'",
      'vendor/alpha-1.0.0/target/debug.o: '
      'ignored or untracked file in vendor/',
    ]


def test_default_untracked_runner_reports_ignored_and_untracked(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='vendor-git-untracked-') as root:
    home = root / 'home'
    home.mkdir()
    repo = root / 'repo'
    env = scrub_git_environ(monkeypatch, home)
    init_git_repo(repo, env=env)
    uquery, _unused = _make_valid_repo(repo)
    (repo / '.gitignore').write_text(
      'vendor/alpha-1.0.0/ignored.o\n',
      encoding='utf-8',
    )
    run_git(['add', '.'], repo=repo, env=env)
    (repo / 'vendor' / 'alpha-1.0.0' / 'ignored.o').write_text(
      'bin', encoding='utf-8'
    )
    (repo / 'vendor' / 'alpha-1.0.0' / 'untracked.txt').write_text(
      'stray', encoding='utf-8'
    )

    assert _default_untracked_runner(repo) == [
      'vendor/alpha-1.0.0/ignored.o',
      'vendor/alpha-1.0.0/untracked.txt',
    ]
    diags = check_vendor(repo, uquery_runner=uquery)
    assert [d.format() for d in diags] == [
      'vendor/alpha-1.0.0/ignored.o: ignored or untracked file in vendor/',
      'vendor/alpha-1.0.0/untracked.txt: '
      'ignored or untracked file in vendor/',
    ]


def test_layout_iterdir_and_hygiene_walk_errors_fail_closed(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='vendor-oserr-') as root:
    uquery, untracked = _make_valid_repo(root)
    vendor_dir = root / 'vendor'
    real_iterdir = Path.iterdir

    def deny_iterdir(self: Path) -> Iterator[Path]:
      if self == vendor_dir:
        raise PermissionError(13, 'denied')
      return real_iterdir(self)

    monkeypatch.setattr(Path, 'iterdir', deny_iterdir)
    with pytest.raises(
      ZeroError, match=r'Failed to list vendor/: .*denied'
    ):
      check_vendor(root, uquery_runner=uquery, untracked_runner=untracked)

    monkeypatch.setattr(Path, 'iterdir', real_iterdir)

    def failing_walk(
      _top: object,
      *,
      topdown: bool = True,
      onerror: Callable[[OSError], None] | None = None,
      followlinks: bool = False,
    ) -> list[tuple[str, list[str], list[str]]]:
      del topdown, followlinks
      if onerror is not None:
        onerror(PermissionError(13, 'denied', str(vendor_dir / 'sub')))
      return []

    monkeypatch.setattr(os, 'walk', failing_walk)
    with pytest.raises(
      ZeroError, match=r'Failed to read .*vendor/sub: .*denied'
    ):
      check_vendor(root, uquery_runner=uquery, untracked_runner=untracked)


def test_read_toml_parse_and_os_errors(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='vendor-toml-err-') as root:
    uquery, untracked = _make_valid_repo(root)
    bad_meta = root / 'vendor' / 'alpha-1.0.0' / '.vendor.toml'
    bad_meta.write_text('url = [invalid\n', encoding='utf-8')
    assert [
      d.format()
      for d in check_vendor(
        root, uquery_runner=uquery, untracked_runner=untracked
      )
    ] == [
      'vendor/alpha-1.0.0/.vendor.toml: '
      'failed to parse TOML: Invalid value (at line 1, column 8)'
    ]

    real_read_text = Path.read_text

    def deny_read(
      self: Path,
      encoding: str | None = None,
      errors: str | None = None,
      newline: str | None = None,
    ) -> str:
      if self == bad_meta:
        raise PermissionError(13, 'denied')
      return real_read_text(
        self, encoding=encoding, errors=errors, newline=newline
      )

    monkeypatch.setattr(Path, 'read_text', deny_read)
    assert [
      d.format()
      for d in check_vendor(
        root, uquery_runner=uquery, untracked_runner=untracked
      )
    ] == [
      'vendor/alpha-1.0.0/.vendor.toml: '
      'failed to read TOML file: [Errno 13] denied'
    ]


def test_uquery_reachability_and_default_runner(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='vendor-uquery-') as root:
    _uquery, untracked = _make_valid_repo(root)
    _write(
      root / 'vendor' / 'orphan-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/orphan"\nref = "{SHA_B}"\n',
    )
    diags = check_vendor(
      root,
      uquery_runner=lambda _r: ['vendor//:alpha', 'vendor//:orphan-1.0.0'],
      untracked_runner=untracked,
    )
    assert [d.format() for d in diags] == [
      'vendor/alpha-1.0.0: unused vendor snapshot directory',
      'vendor/orphan-1.0.0: unused vendor snapshot directory',
    ]

    seen: list[tuple[Path, str]] = []

    def fake_uquery(repo: Path, expr: str) -> list[str]:
      seen.append((repo, expr))
      return ['vendor//alpha-1.0.0/sub:alpha']

    monkeypatch.setattr('zero.vendor.buck_uquery', fake_uquery)
    diags = check_vendor(root, untracked_runner=untracked)
    assert seen == [(root, UQUERY_EXPR)]
    assert [d.format() for d in diags] == [
      'vendor/orphan-1.0.0: unused vendor snapshot directory'
    ]

    def fail_uquery(_repo: Path, _expr: str) -> list[str]:
      raise ZeroError('buck2 uquery failed: boom')

    monkeypatch.setattr('zero.vendor.buck_uquery', fail_uquery)
    with pytest.raises(ZeroError, match='buck2 uquery failed: boom'):
      check_vendor(root, untracked_runner=untracked)


def test_upstream_cargo_version_license_and_workspace_inheritance() -> (
  None
):
  with ram_tempdir(prefix='vendor-cargo-toml-') as root:
    _uquery, untracked = _make_valid_repo(root)
    # Self-inheriting combined workspace+package manifest (like clap).
    _write(
      root / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml',
      '\n'.join(
        [
          '[workspace.package]',
          'version = "1.0.0"',
          'license = "MIT OR Apache-2.0"',
          '',
          '[package]',
          'name = "alpha"',
          'version = { workspace = true }',
          'license = { workspace = true }',
          '',
        ]
      ),
    )
    # Nested crate inheriting from snapshot workspace root.
    _write(
      root / 'vendor' / 'ws-2.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/ws"\nref = "{SHA_B}"\n',
    )
    _write(
      root / 'vendor' / 'ws-2.0.0' / 'Cargo.toml',
      '[workspace.package]\nversion = "2.0.0"\nlicense = "MIT"\n',
    )
    _write(
      root / 'vendor' / 'ws-2.0.0' / 'sub' / 'Cargo.toml',
      '[package]\nname = "ws-sub"\nversion = { workspace = true }\n'
      'license = { workspace = true }\n',
    )
    _write(
      root / 'vendor' / 'ws-2.0.0' / 'sub' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          'rust_library(name = "ws-sub", version = "2.0.0")',
          '',
        ]
      ),
    )
    _write(
      root / 'vendor' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "alias")',
          'alias(name = "alpha", actual = "//alpha-1.0.0:alpha")',
          'alias(name = "ws-sub", actual = "//ws-2.0.0/sub:ws-sub")',
          'alias(name = "ws_sub", actual = "//ws-2.0.0/sub:ws-sub")',
          '',
        ]
      ),
    )
    assert (
      check_vendor(
        root,
        uquery_runner=lambda _r: [
          'vendor//alpha-1.0.0:alpha',
          'vendor//ws-2.0.0/sub:ws-sub',
        ],
        untracked_runner=untracked,
      )
      == []
    )

    # Now break version & license.
    _write(
      root / 'vendor' / 'ws-2.0.0' / 'sub' / 'Cargo.toml',
      '[package]\nname = "ws-sub"\nversion = "9.9.9"\n'
      'license = "GPL-3.0-only"\n',
    )
    _write(
      root / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml',
      '[package]\nname = "alpha"\nversion = "1.0.0"\n'
      'license = "MIT WITH"\n',
    )
    diags = check_vendor(
      root,
      uquery_runner=lambda _r: [
        'vendor//alpha-1.0.0:alpha',
        'vendor//ws-2.0.0/sub:ws-sub',
      ],
      untracked_runner=untracked,
    )
    assert [d.format() for d in diags] == [
      'vendor/alpha-1.0.0/Cargo.toml: vendored crate alpha 1.0.0 has '
      "invalid SPDX expression 'MIT WITH'",
      "vendor/ws-2.0.0/sub/Cargo.toml: BUCK version '2.0.0' for ws-sub "
      "does not match upstream Cargo.toml version '9.9.9'",
      'vendor/ws-2.0.0/sub/Cargo.toml: vendored crate ws-sub 2.0.0 '
      "licence 'GPL-3.0-only' is not in approved allowlist",
    ]
