from __future__ import annotations

import os
import subprocess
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


def _write_toml(path: Path, text: str) -> None:
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(text, encoding='utf-8')


def _make_valid_repo(
  root: Path,
  *,
  with_duplicates: bool = False,
) -> tuple[
  Callable[[Path], dict[str, object]], Callable[[Path], list[str]]
]:
  _write_toml(
    root / 'Cargo.toml',
    '\n'.join(
      [
        '[workspace]',
        'members = ["crates/app"]',
        'exclude = ["vendor"]',
        'resolver = "2"',
        '',
        '[workspace.dependencies]',
        'alpha = "1.0.0"',
        *(
          ['beta_v1 = { package = "beta", version = "1.0.0" }']
          if with_duplicates
          else []
        ),
        '',
        '[patch.crates-io]',
        'alpha = { path = "vendor/alpha-1.0.0" }',
        *(
          [
            'beta = { path = "vendor/beta-1.0.0" }',
            'beta_2 = { package = "beta", path = "vendor/beta-2.0.0" }',
          ]
          if with_duplicates
          else []
        ),
        '',
      ]
    ),
  )
  _write_toml(
    root / 'crates' / 'app' / 'Cargo.toml',
    '\n'.join(
      [
        '[package]',
        'name = "app"',
        'version = "0.1.0"',
        'edition = "2021"',
        '',
        '[dependencies]',
        'alpha = { workspace = true }',
        '',
      ]
    ),
  )
  (root / 'vendor').mkdir(exist_ok=True)
  (root / 'vendor' / 'README.md').write_text(
    '# Vendor\n', encoding='utf-8'
  )

  _write_toml(
    root / 'vendor' / 'alpha-1.0.0' / '.vendor.toml',
    f'url = "https://github.com/example/alpha"\nref = "{SHA_A}"\n',
  )
  _write_toml(
    root / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml',
    '\n'.join(
      [
        '[package]',
        'name = "alpha"',
        'version = "1.0.0"',
        'license = "MIT OR Apache-2.0"',
        '',
        '[dependencies]',
        'serde_stub = "0.1"',
        '',
      ]
    ),
  )

  packages: list[dict[str, object]] = [
    {
      'name': 'app',
      'version': '0.1.0',
      'source': None,
      'license': 'MIT OR Apache-2.0',
      'manifest_path': str(root / 'crates' / 'app' / 'Cargo.toml'),
    },
    {
      'name': 'alpha',
      'version': '1.0.0',
      'source': None,
      'license': 'MIT OR Apache-2.0',
      'manifest_path': str(root / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml'),
    },
  ]
  lock_blocks = [
    '[[package]]\nname = "app"\nversion = "0.1.0"\n',
    '[[package]]\nname = "alpha"\nversion = "1.0.0"\n',
  ]

  if with_duplicates:
    _write_toml(
      root / 'vendor' / 'beta-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/beta"\nref = "{SHA_B}"\n',
    )
    _write_toml(
      root / 'vendor' / 'beta-1.0.0' / 'Cargo.toml',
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
    _write_toml(
      root / 'vendor' / 'beta-2.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/beta"\nref = "{SHA_C}"\n',
    )
    _write_toml(
      root / 'vendor' / 'beta-2.0.0' / 'Cargo.toml',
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
    _write_toml(
      root / 'vendor' / 'dup.toml',
      '\n'.join(
        [
          'version = 1',
          '',
          '[[duplicate]]',
          'name = "beta"',
          'snapshots = ["beta-1.0.0", "beta-2.0.0"]',
          'consumers = ["crates/app"]',
          f'justification = "{VALID_JUSTIFICATION}"',
          '',
        ]
      ),
    )
    packages.extend(
      [
        {
          'name': 'beta',
          'version': '1.0.0',
          'source': None,
          'license': 'Apache-2.0 WITH LLVM-exception',
          'manifest_path': str(
            root / 'vendor' / 'beta-1.0.0' / 'Cargo.toml'
          ),
        },
        {
          'name': 'beta',
          'version': '2.0.0',
          'source': None,
          'license': '(MIT OR Apache-2.0) AND Unicode-3.0',
          'manifest_path': str(
            root / 'vendor' / 'beta-2.0.0' / 'Cargo.toml'
          ),
        },
      ]
    )
    lock_blocks.extend(
      [
        '[[package]]\nname = "beta"\nversion = "1.0.0"\n',
        '[[package]]\nname = "beta"\nversion = "2.0.0"\n',
      ]
    )
  else:
    _write_toml(root / 'vendor' / 'dup.toml', 'version = 1\n')

  _write_toml(root / 'Cargo.lock', '\n'.join(lock_blocks))

  def metadata_runner(_repo: Path) -> dict[str, object]:
    return {'packages': packages}

  def untracked_runner(_repo: Path) -> list[str]:
    return []

  return metadata_runner, untracked_runner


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
      meta, untracked = _make_valid_repo(root, with_duplicates=with_dups)
      diags = check_vendor(
        root, metadata_runner=meta, untracked_runner=untracked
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
    meta, untracked = _make_valid_repo(root)
    (root / 'vendor' / 'extra.txt').write_text('bad', encoding='utf-8')
    (root / 'vendor' / '.DS_Store').write_text('bad', encoding='utf-8')
    (root / 'vendor' / '.hidden').mkdir()
    (root / 'vendor' / 'no-version').mkdir()
    (root / 'vendor' / 'bad-1.0.0').mkdir()
    (root / 'vendor' / 'link').symlink_to(root / 'vendor' / 'alpha-1.0.0')
    _write_toml(
      root / 'vendor' / 'alpha-1.0.0' / '.vendor.toml',
      f'url = "  "\nref = "{SHA_A.upper()}"\nextra = true\n',
    )

    diags = check_vendor(
      root, metadata_runner=meta, untracked_runner=untracked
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
    meta, untracked = _make_valid_repo(root)
    (root / 'vendor' / 'dup.toml').unlink()
    diags = check_vendor(
      root, metadata_runner=meta, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'vendor/dup.toml: missing duplicate ledger vendor/dup.toml'
    ]

  with ram_tempdir(prefix='vendor-dup-bool-') as root:
    meta, untracked = _make_valid_repo(root)
    _write_toml(
      root / 'vendor' / 'dup.toml',
      '\n'.join(
        [
          'version = true',
          'unknown = 1',
          '',
          '[[duplicate]]',
          'name = "stale"',
          'snapshots = ["stale-1.0.0", "stale-2.0.0"]',
          'consumers = ["crates/app"]',
          f'justification = "{VALID_JUSTIFICATION}"',
          '',
        ]
      ),
    )
    diags = check_vendor(
      root, metadata_runner=meta, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'vendor/dup.toml: unexpected top-level keys: unknown',
      'vendor/dup.toml: version must be integer 1',
      "vendor/dup.toml: duplicate entry 'stale' does not match any "
      'duplicated snapshot group',
    ]

  with ram_tempdir(prefix='vendor-dup-shapes-') as root:
    meta, untracked = _make_valid_repo(root)
    _write_toml(
      root / 'vendor' / 'dup.toml',
      'version = 1\nduplicate = "not-a-list"\n',
    )
    assert [
      d.format()
      for d in check_vendor(
        root, metadata_runner=meta, untracked_runner=untracked
      )
    ] == ['vendor/dup.toml: duplicate must be a list of tables']

    _write_toml(
      root / 'vendor' / 'dup.toml',
      'version = 1\nduplicate = ["not-a-table", {}]\n',
    )
    assert [
      d.format()
      for d in check_vendor(
        root, metadata_runner=meta, untracked_runner=untracked
      )
    ] == [
      'vendor/dup.toml: duplicate[0] entry must be a table',
      'vendor/dup.toml: duplicate[1] missing keys: '
      'consumers, justification, name, snapshots',
      'vendor/dup.toml: duplicate[1] name must be a non-empty stripped '
      'string',
    ]

  with ram_tempdir(prefix='vendor-dup-entries-') as root:
    meta, untracked = _make_valid_repo(root, with_duplicates=True)
    _write_toml(root / 'vendor' / 'dup.toml', 'version = 1\n')
    assert [
      d.format()
      for d in check_vendor(
        root, metadata_runner=meta, untracked_runner=untracked
      )
    ] == ["vendor/dup.toml: missing duplicate entry for 'beta'"]

    _write_toml(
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
          'consumers = ["crates/app"]',
          'justification = "too short"',
          '',
        ]
      ),
    )
    assert [
      d.format()
      for d in check_vendor(
        root, metadata_runner=meta, untracked_runner=untracked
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
    meta, _untracked = _make_valid_repo(root)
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
      metadata_runner=meta,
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
    (repo / '.gitignore').write_text(
      'vendor/alpha-1.0.0/ignored.o\n', encoding='utf-8'
    )
    meta, _unused = _make_valid_repo(repo)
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
    assert [
      d.format() for d in check_vendor(repo, metadata_runner=meta)
    ] == [
      'vendor/alpha-1.0.0/ignored.o: ignored or untracked file in vendor/',
      'vendor/alpha-1.0.0/untracked.txt: '
      'ignored or untracked file in vendor/',
    ]


def test_layout_iterdir_and_hygiene_walk_errors_fail_closed(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='vendor-oserr-') as root:
    meta, untracked = _make_valid_repo(root)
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
      check_vendor(root, metadata_runner=meta, untracked_runner=untracked)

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
      check_vendor(root, metadata_runner=meta, untracked_runner=untracked)


def test_read_toml_parse_and_os_errors(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='vendor-toml-err-') as root:
    meta, untracked = _make_valid_repo(root)
    bad_meta = root / 'vendor' / 'alpha-1.0.0' / '.vendor.toml'
    bad_meta.write_text('url = [invalid\n', encoding='utf-8')
    assert [
      d.format()
      for d in check_vendor(
        root, metadata_runner=meta, untracked_runner=untracked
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
        root, metadata_runner=meta, untracked_runner=untracked
      )
    ] == [
      'vendor/alpha-1.0.0/.vendor.toml: '
      'failed to read TOML file: [Errno 13] denied'
    ]


def test_patch_symlink_escape_and_workspace_version_validation() -> None:
  with ram_tempdir(prefix='vendor-container-') as container:
    outside = container / 'outside'
    outside.mkdir()
    outside_manifest = outside / 'Cargo.toml'
    outside_manifest.write_text(
      '[package]\nname = "ext"\nversion = "1.0.0"\n', encoding='utf-8'
    )
    repo = container / 'repo'
    meta, untracked = _make_valid_repo(repo)
    sym_dir = repo / 'vendor' / 'sym-1.0.0'
    sym_dir.mkdir()
    (sym_dir / '.vendor.toml').write_text(
      f'url = "https://github.com/example/sym"\nref = "{SHA_B}"\n',
      encoding='utf-8',
    )
    (sym_dir / 'Cargo.toml').symlink_to(outside_manifest)

    _write_toml(
      repo / 'vendor' / 'alpha-ws-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/alpha"\nref = "{SHA_C}"\n',
    )
    _write_toml(
      repo / 'vendor' / 'alpha-ws-1.0.0' / 'Cargo.toml',
      '[package]\nname = "alpha"\nversion = { workspace = true }\n'
      'license = "MIT"\n',
    )
    _write_toml(
      repo / 'vendor' / 'badver-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/badver"\nref = "{SHA_B}"\n',
    )
    _write_toml(
      repo / 'vendor' / 'badver-1.0.0' / 'Cargo.toml',
      '[package]\nname = "badver"\nversion = 123\nlicense = "MIT"\n',
    )
    _write_toml(
      repo / 'Cargo.toml',
      '\n'.join(
        [
          '[workspace]',
          'members = ["crates/app"]',
          'exclude = ["vendor"]',
          'resolver = "2"',
          '',
          '[workspace.dependencies]',
          'alpha = "1.0.0"',
          'bad_path = { path = 42 }',
          'ext_path = { path = "../outside" }',
          '',
          '[patch.crates-io]',
          'alpha = { path = "vendor/alpha-1.0.0" }',
          'alpha_ws = { package = "alpha", '
          'path = "vendor/alpha-ws-1.0.0" }',
          'badver = { path = "vendor/badver-1.0.0" }',
          'sym = { path = "vendor/sym-1.0.0" }',
          '',
        ]
      ),
    )
    _write_toml(
      repo / 'Cargo.lock',
      '\n'.join(
        [
          '[[package]]\nname = "app"\nversion = "0.1.0"',
          '[[package]]\nname = "alpha"\nversion = "1.0.0"',
          '[[package]]\nname = "badver"\nversion = "1.0.0"',
          '',
        ]
      ),
    )

    def dup_ws_meta(r: Path) -> dict[str, object]:
      return {
        'packages': [
          {
            'name': 'app',
            'version': '0.1.0',
            'source': None,
            'license': 'MIT',
            'manifest_path': str(r / 'crates' / 'app' / 'Cargo.toml'),
          },
          {
            'name': 'alpha',
            'version': '1.0.0',
            'source': None,
            'license': 'MIT',
            'manifest_path': str(
              r / 'vendor' / 'alpha-ws-1.0.0' / 'Cargo.toml'
            ),
          },
          {
            'name': 'badver',
            'version': '1.0.0',
            'source': None,
            'license': 'MIT',
            'manifest_path': str(
              r / 'vendor' / 'badver-1.0.0' / 'Cargo.toml'
            ),
          },
        ]
      }

    diags = check_vendor(
      repo, metadata_runner=dup_ws_meta, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'Cargo.toml: workspace.dependencies.bad_path path must be a string',
      'Cargo.toml: workspace.dependencies.ext_path must not directly '
      'reference vendor/, an external path, or a missing crate',
      'Cargo.toml: patch.crates-io.badver target [package].version must '
      'be a string or { workspace = true }',
      'Cargo.toml: patch.crates-io.sym path must resolve to a Cargo crate '
      'inside vendor/',
      'Cargo.toml: patch.crates-io.alpha_ws duplicates '
      'package alpha 1.0.0',
      'Cargo.toml: [patch.crates-io] entry for alpha 1.0.0 does not match '
      'active manifest',
      "Cargo.toml: unused [patch.crates-io] entry 'alpha'",
      'vendor/alpha-1.0.0: unused vendor snapshot directory',
      'vendor/sym-1.0.0: unused vendor snapshot directory',
    ]

    _write_toml(
      repo / 'Cargo.toml',
      '\n'.join(
        [
          '[workspace]',
          'members = ["crates/app"]',
          'exclude = ["vendor"]',
          'resolver = "2"',
          '',
          '[workspace.dependencies]',
          'alpha = "1.0.0"',
          '',
          '[patch.crates-io]',
          'alpha = { path = "vendor/alpha-ws-1.0.0" }',
          '',
        ]
      ),
    )
    (repo / 'vendor' / 'alpha-1.0.0' / '.vendor.toml').unlink()
    for p in list((repo / 'vendor').iterdir()):
      if p.name in ('sym-1.0.0', 'badver-1.0.0'):
        for child in p.iterdir():
          child.unlink()
        p.rmdir()
    (repo / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml').unlink()
    (repo / 'vendor' / 'alpha-1.0.0').rmdir()
    _write_toml(
      repo / 'Cargo.lock',
      '[[package]]\nname = "app"\nversion = "0.1.0"\n'
      '[[package]]\nname = "alpha"\nversion = "1.0.0"\n',
    )

    def single_ws_meta(r: Path) -> dict[str, object]:
      return {
        'packages': [
          {
            'name': 'app',
            'version': '0.1.0',
            'source': None,
            'license': 'MIT',
            'manifest_path': str(r / 'crates' / 'app' / 'Cargo.toml'),
          },
          {
            'name': 'alpha',
            'version': '1.0.0',
            'source': None,
            'license': 'MIT',
            'manifest_path': str(
              r / 'vendor' / 'alpha-ws-1.0.0' / 'Cargo.toml'
            ),
          },
        ]
      }

    del meta
    assert (
      check_vendor(
        repo, metadata_runner=single_ws_meta, untracked_runner=untracked
      )
      == []
    )


def test_cargo_manifest_patch_orphan_lock_and_license_errors() -> None:
  with ram_tempdir(prefix='vendor-cargo-container-') as container:
    outside = container / 'outside'
    outside.mkdir()
    _write_toml(
      outside / 'Cargo.toml',
      '[package]\nname = "ext"\nversion = "1.0.0"\n',
    )
    root = container / 'repo'
    _meta, untracked = _make_valid_repo(root)
    _write_toml(
      root / 'vendor' / 'orphan-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/orphan"\nref = "{SHA_B}"\n',
    )
    _write_toml(
      root / 'vendor' / 'orphan-1.0.0' / 'Cargo.toml',
      '[package]\nname = "orphan"\nversion = "1.0.0"\nlicense = "MIT"\n',
    )
    _write_toml(
      root / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml',
      '\n'.join(
        [
          '[package]',
          'name = "alpha"',
          'version = "1.0.0"',
          'license = "MIT"',
          '',
          '[target."cfg(unix)".dependencies]',
          'remote_vend = { git = "https://example.com/r.git" }',
          'ext_vend = { path = "../../../outside" }',
          '',
        ]
      ),
    )
    _write_toml(
      root / 'Cargo.toml',
      '\n'.join(
        [
          '[workspace]',
          'members = ["crates/app"]',
          'resolver = "2"',
          '',
          '[workspace.dependencies]',
          'alpha = { git = "https://example.com/alpha.git" }',
          'direct_vendor = { path = "vendor/alpha-1.0.0" }',
          '',
          '[patch.crates-io]',
          'alpha_bad = { package = "wrong", path = "vendor/alpha-1.0.0" }',
          'alpha_dup = { path = "vendor/alpha-1.0.0" }',
          'escape = { path = "crates/app" }',
          'remote = { git = "https://example.com/remote.git" }',
          'orphan = { path = "vendor/orphan-1.0.0" }',
          '',
        ]
      ),
    )
    _write_toml(
      root / 'crates' / 'app' / 'Cargo.toml',
      '\n'.join(
        [
          '[package]',
          'name = "app"',
          'version = "0.1.0"',
          '',
          '[dependencies]',
          'unknown_ws = { workspace = true }',
          'reg_dep = "1.0"',
          '',
          '[target."cfg(linux)".build-dependencies]',
          'ext_dep = { path = "../../../outside" }',
          '',
        ]
      ),
    )
    _write_toml(
      root / 'Cargo.lock',
      '\n'.join(
        [
          '[[package]]',
          'name = "app"',
          'version = "0.1.0"',
          '',
          '[[package]]',
          'name = "ghost"',
          'version = "9.9.9"',
          'source = "registry+https://github.com/rust-lang/crates.io-index"',
          '',
        ]
      ),
    )

    def bad_meta(repo: Path) -> dict[str, object]:
      return {
        'packages': [
          {
            'name': 'app',
            'version': '0.1.0',
            'source': None,
            'license': 'MIT',
            'manifest_path': str(repo / 'crates' / 'app' / 'Cargo.toml'),
          },
          {
            'name': 'alpha',
            'version': '1.0.0',
            'source': 'registry+https://example.com',
            'license': 'GPL-3.0-only',
            'manifest_path': str(
              repo / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml'
            ),
          },
          {
            'name': 'no_lic',
            'version': '0.1.0',
            'source': None,
            'license': None,
            'manifest_path': str(
              repo / 'vendor' / 'no_lic-0.1.0' / 'Cargo.toml'
            ),
          },
        ]
      }

    _write_toml(
      root / 'vendor' / 'no_lic-0.1.0' / '.vendor.toml',
      f'url = "https://github.com/example/no_lic"\nref = "{SHA_C}"\n',
    )
    _write_toml(
      root / 'vendor' / 'no_lic-0.1.0' / 'Cargo.toml',
      '[package]\nname = "no_lic"\nversion = "0.1.0"\n',
    )

    diags = check_vendor(
      root, metadata_runner=bad_meta, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'Cargo.toml: [workspace].exclude must contain "vendor"',
      'Cargo.toml: workspace.dependencies.alpha has a non-local source',
      'Cargo.toml: workspace.dependencies.direct_vendor must not directly '
      'reference vendor/, an external path, or a missing crate',
      "Cargo.toml: patch.crates-io.alpha_bad package 'wrong' does not "
      "match target 'alpha'",
      'Cargo.toml: patch.crates-io.alpha_dup duplicates target manifest '
      'already patched by alpha_bad',
      'Cargo.toml: patch.crates-io.escape path must resolve to a Cargo '
      'crate inside vendor/',
      'Cargo.toml: patch.crates-io.remote has a non-local source',
      'crates/app/Cargo.toml: dependencies.reg_dep must use a local path '
      'dependency',
      'crates/app/Cargo.toml: dependencies.unknown_ws references an '
      'unknown workspace dependency',
      'crates/app/Cargo.toml: '
      'target.cfg(linux).build-dependencies.ext_dep '
      'points outside local Cargo closure',
      'Cargo.toml: cargo metadata package alpha 1.0.0 has non-local '
      "source 'registry+https://example.com'",
      'vendor/alpha-1.0.0/Cargo.toml: '
      'target.cfg(unix).dependencies.ext_vend points outside local Cargo '
      'closure',
      'vendor/alpha-1.0.0/Cargo.toml: '
      'target.cfg(unix).dependencies.remote_vend has a non-local '
      'dependency source',
      'vendor/alpha-1.0.0/Cargo.toml: vendored crate alpha 1.0.0 licence '
      "'GPL-3.0-only' is not in approved allowlist",
      'vendor/no_lic-0.1.0/Cargo.toml: vendored crate no_lic 0.1.0 lacks '
      'SPDX licence',
      'Cargo.toml: missing [patch.crates-io] entry for no_lic 0.1.0',
      'Cargo.toml: unused [patch.crates-io] entry for orphan 1.0.0',
      'vendor/orphan-1.0.0: unused vendor snapshot directory',
      'Cargo.lock: package ghost 9.9.9 has non-local source '
      "'registry+https://github.com/rust-lang/crates.io-index'",
      'Cargo.lock: missing package alpha 1.0.0 reported by cargo metadata',
      'Cargo.lock: missing package no_lic 0.1.0 '
      'reported by cargo metadata',
      'Cargo.lock: extra package ghost 9.9.9 not reported by cargo '
      'metadata',
    ]


def test_non_table_workspace_dependencies() -> None:
  with ram_tempdir(prefix='vendor-ws-deps-') as root:
    meta, untracked = _make_valid_repo(root)
    _write_toml(
      root / 'Cargo.toml',
      '\n'.join(
        [
          '[workspace]',
          'members = ["crates/app"]',
          'exclude = ["vendor"]',
          'resolver = "2"',
          'dependencies = ["alpha"]',
          '',
          '[patch.crates-io]',
          'alpha = { path = "vendor/alpha-1.0.0" }',
          '',
        ]
      ),
    )
    diags = check_vendor(
      root, metadata_runner=meta, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'Cargo.toml: [workspace.dependencies] must be a table',
      'crates/app/Cargo.toml: dependencies.alpha references an unknown '
      'workspace dependency',
    ]


def test_default_metadata_runner_raises_zero_error(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='vendor-meta-err-') as root:
    _meta, untracked = _make_valid_repo(root)

    def fail_run(
      *_args: object, **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
      return subprocess.CompletedProcess([], 1, stdout='', stderr='boom')

    monkeypatch.setattr('zero.vendor.subprocess.run', fail_run)
    with pytest.raises(
      ZeroError, match='Failed to run cargo metadata: boom'
    ):
      check_vendor(root, untracked_runner=untracked)

    def bad_json_run(
      *_args: object, **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
      return subprocess.CompletedProcess([], 0, stdout='{', stderr='')

    monkeypatch.setattr('zero.vendor.subprocess.run', bad_json_run)
    with pytest.raises(
      ZeroError, match='Cargo metadata produced invalid JSON:'
    ):
      check_vendor(root, untracked_runner=untracked)

    def non_obj_run(
      *_args: object, **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
      return subprocess.CompletedProcess([], 0, stdout='[]', stderr='')

    monkeypatch.setattr('zero.vendor.subprocess.run', non_obj_run)
    with pytest.raises(
      ZeroError, match=r'^Cargo metadata output must be a JSON object\.$'
    ):
      check_vendor(root, untracked_runner=untracked)

    with pytest.raises(
      ZeroError, match=r'^Cargo metadata packages must be a list\.$'
    ):
      check_vendor(
        root,
        metadata_runner=lambda _r: {'packages': {}},
        untracked_runner=untracked,
      )


def test_patch_target_name_and_external_metadata_package() -> None:
  with ram_tempdir(prefix='vendor-name-ext-') as container:
    outside = container / 'outside'
    outside.mkdir()
    outside_manifest = outside / 'Cargo.toml'
    _write_toml(
      outside_manifest,
      '[package]\nname = "ext"\nversion = "1.0.0"\n',
    )
    repo = container / 'repo'
    _meta, untracked = _make_valid_repo(repo)
    _write_toml(
      repo / 'vendor' / 'noname-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/noname"\nref = "{SHA_B}"\n',
    )
    _write_toml(
      repo / 'vendor' / 'noname-1.0.0' / 'Cargo.toml',
      '[package]\nversion = "1.0.0"\nlicense = "MIT"\n',
    )
    _write_toml(
      repo / 'vendor' / 'badname-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/badname"\nref = "{SHA_C}"\n',
    )
    _write_toml(
      repo / 'vendor' / 'badname-1.0.0' / 'Cargo.toml',
      '[package]\nname = 123\nversion = "1.0.0"\nlicense = "MIT"\n',
    )
    _write_toml(
      repo / 'vendor' / 'blankname-1.0.0' / '.vendor.toml',
      f'url = "https://github.com/example/blankname"\nref = "{SHA_A}"\n',
    )
    _write_toml(
      repo / 'vendor' / 'blankname-1.0.0' / 'Cargo.toml',
      '[package]\nname = "   "\nversion = "1.0.0"\nlicense = "MIT"\n',
    )
    _write_toml(
      repo / 'Cargo.toml',
      '\n'.join(
        [
          '[workspace]',
          'members = ["crates/app"]',
          'exclude = ["vendor"]',
          'resolver = "2"',
          '',
          '[workspace.dependencies]',
          'alpha = "1.0.0"',
          '',
          '[patch.crates-io]',
          'alpha = { path = "vendor/alpha-1.0.0" }',
          'badname = { package = "badname", '
          'path = "vendor/badname-1.0.0" }',
          'blankname = { package = "blankname", '
          'path = "vendor/blankname-1.0.0" }',
          'noname = { package = "noname", path = "vendor/noname-1.0.0" }',
          '',
        ]
      ),
    )

    def ext_meta(r: Path) -> dict[str, object]:
      return {
        'packages': [
          {
            'name': 'app',
            'version': '0.1.0',
            'source': None,
            'license': 'MIT OR Apache-2.0',
            'manifest_path': str(r / 'crates' / 'app' / 'Cargo.toml'),
          },
          {
            'name': 'alpha',
            'version': '1.0.0',
            'source': None,
            'license': 'MIT OR Apache-2.0',
            'manifest_path': str(
              r / 'vendor' / 'alpha-1.0.0' / 'Cargo.toml'
            ),
          },
          {
            'name': 'ext',
            'version': '1.0.0',
            'source': None,
            'license': 'MIT',
            'manifest_path': str(outside_manifest),
          },
        ]
      }

    diags = check_vendor(
      repo, metadata_runner=ext_meta, untracked_runner=untracked
    )
    assert [d.format() for d in diags] == [
      'Cargo.toml: patch.crates-io.badname target lacks a string '
      '[package].name',
      'Cargo.toml: patch.crates-io.blankname target lacks a string '
      '[package].name',
      'Cargo.toml: patch.crates-io.noname target lacks a string '
      '[package].name',
      f'{outside_manifest.resolve().as_posix()}: '
      'cargo package ext 1.0.0 is outside repository and vendor/',
      "Cargo.toml: unused [patch.crates-io] entry 'badname'",
      "Cargo.toml: unused [patch.crates-io] entry 'blankname'",
      "Cargo.toml: unused [patch.crates-io] entry 'noname'",
      'vendor/badname-1.0.0: unused vendor snapshot directory',
      'vendor/blankname-1.0.0: unused vendor snapshot directory',
      'vendor/noname-1.0.0: unused vendor snapshot directory',
      'Cargo.lock: missing package ext 1.0.0 reported by cargo metadata',
    ]
