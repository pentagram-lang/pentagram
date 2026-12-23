from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from zero.buck import check_buck, extract_vendor_buck_targets
from zero.lib import ZeroError
from zero.tst import ram_tempdir

VALID_JUSTIFICATION = (
  'Upstream major versions are required by separate workspace crates.'
)


def _write(path: Path, text: str) -> None:
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(text, encoding='utf-8')


def _make_valid_repo(
  root: Path,
  *,
  with_duplicates: bool = False,
) -> None:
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
  _write(vendor / 'BUCK', '\n'.join(alias_blocks) + '\n')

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

  if with_duplicates:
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
  else:
    _write(vendor / 'dup.toml', 'version = 1\n')


def test_valid_repo_passes_with_and_without_duplicates() -> None:
  for with_dups in (False, True):
    with ram_tempdir(prefix='buck-valid-') as root:
      _make_valid_repo(root, with_duplicates=with_dups)
      assert check_buck(root) == []


def test_active_vendor_buck_ast_and_select_validation() -> None:
  with ram_tempdir(prefix='buck-ast-') as container:
    outside = container / 'outside.bzl'
    outside.write_text('load("//:rules.bzl", "rust_library")\n', 'utf-8')
    root = container / 'repo'
    _make_valid_repo(root)
    snap = root / 'vendor' / 'alpha-1.0.0'
    (snap / 'nested').mkdir()
    (snap / 'nested' / 'BUCK').symlink_to(outside)
    (snap / 'internal_link').mkdir()
    (snap / 'internal_link' / 'BUCK').symlink_to(snap / 'BUCK')
    # Untouched upstream BUCK file must be skipped.
    _write(
      snap / 'upstream' / 'BUCK',
      '# meta buck\nload("@fbcode//defs.bzl", "cpp_library")\n',
    )
    _write(
      snap / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          'load("@prelude//rules.bzl", "genrule")',
          'x = 1',
          'genrule(name = "g")',
          'rust_library(',
          '    "pos",',
          '    name = "alpha",',
          '    version = " ",',
          '    visibility = ["PUBLIC"],',
          '    deps = ["//:zzz", "//:missing", "//other-1.0.0:other", '
          '"bad"] + select({',
          '        "DEFAULT": ["//:zzz", "//:aaa"],',
          '        1: ["//:bad_branch", "//:aaa"],',
          '    }),',
          '    named_deps = {"k": "//:nope", 1: "vendor//:alpha"},',
          '    features = ["b", "a"],',
          '    extra_srcs = [123],',
          '    rustc_flags = select("not-a-dict"),',
          ')',
          '',
        ]
      ),
    )

    formatted = [d.format() for d in check_buck(root)]
    assert (
      'vendor/alpha-1.0.0/nested/BUCK: '
      'BUCK file must not be a symlink' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/internal_link/BUCK: '
      'BUCK file must not be a symlink' in formatted
    )
    assert (
      "vendor/alpha-1.0.0/BUCK:2: load() must reference '//:rules.bzl', "
      "got '@prelude//rules.bzl'" in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:3: only load() and rust_library() '
      'statements are allowed' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:4: unexpected rule genrule() in vendor BUCK'
      in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:5: rust_library() must not use positional '
      'arguments' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:5: rust_library() must not specify '
      'visibility' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:5: rust_library() version must be a '
      'non-empty stripped string' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:10: deps list must be sorted' in formatted
    )
    assert (
      "vendor/alpha-1.0.0/BUCK:10: dependency '//:missing' references "
      'unknown alias in vendor/BUCK' in formatted
    )
    assert (
      "vendor/alpha-1.0.0/BUCK:10: dependency '//other-1.0.0:other' must "
      "use canonical unversioned '//:<alias>' form" in formatted
    )
    assert (
      "vendor/alpha-1.0.0/BUCK:10: dependency 'bad' must use canonical "
      "unversioned '//:<alias>' form" in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:10: deps select() keys must be string '
      'literals' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:11: deps select branch list must be sorted'
      in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:12: deps select branch list must be sorted'
      in formatted
    )
    assert (
      "vendor/alpha-1.0.0/BUCK:10: dependency '//:bad_branch' references "
      'unknown alias in vendor/BUCK' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:14: named_deps keys must be string literals'
      in formatted
    )
    assert (
      "vendor/alpha-1.0.0/BUCK:14: dependency '//:nope' references "
      'unknown alias in vendor/BUCK' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:15: features list must be sorted'
      in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:16: extra_srcs entries must be string '
      'literals' in formatted
    )
    assert (
      'vendor/alpha-1.0.0/BUCK:17: rustc_flags select() must take a '
      'single dict literal' in formatted
    )


def test_vendor_buck_syntax_kwargs_and_alias_collision() -> None:
  with ram_tempdir(prefix='buck-collision-') as root:
    _make_valid_repo(root)
    _write(
      root / 'vendor' / 'alpha-1.0.0' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          'rust_library(name = "alpha", version = "1.0.0", **extra)',
          '',
        ]
      ),
    )
    _write(
      root / 'vendor' / 'other-1.0.0' / 'BUCK',
      'load("//:rules.bzl", "rust_library"\n',
    )
    _write(
      root / 'vendor' / 'foo-bar-1.0.0' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          'rust_library(name = "foo-bar", version = "1.0.0")',
          '',
        ]
      ),
    )
    _write(
      root / 'vendor' / 'foo_bar-1.0.0' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          'rust_library(name = "foo_bar", version = "1.0.0")',
          '',
        ]
      ),
    )
    formatted = [d.format() for d in check_buck(root)]
    assert (
      'vendor/alpha-1.0.0/BUCK:2: rust_library() must not use **kwargs '
      'unpacking' in formatted
    )
    assert any(
      d.startswith('vendor/other-1.0.0/BUCK:1: failed to parse BUCK file:')
      for d in formatted
    )
    assert (
      "vendor/foo_bar-1.0.0/BUCK:2: alias 'foo_bar' collides between "
      '//foo-bar-1.0.0:foo-bar and //foo_bar-1.0.0:foo_bar' in formatted
    )


def test_vendor_buck_root_and_alias_parity_errors() -> None:
  with ram_tempdir(prefix='buck-aliases-') as root:
    _make_valid_repo(root)
    (root / 'vendor' / 'BUCK').unlink()
    assert [d.format() for d in check_buck(root)] == [
      'vendor/BUCK: missing vendor/BUCK alias file'
    ]

    _write(
      root / 'vendor' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "alias", "rust_library")',
          'alias(name = "zebra", actual = "//alpha-1.0.0:zebra")',
          'alias(name = "alpha", actual = "//wrong:alpha")',
          'alias(name = "alpha", actual = "//alpha-1.0.0:alpha")',
          'alias(name = "bad")',
          'alias(name = " ", actual = " ")',
          'rust_library(name = "x", version = "1.0.0")',
          'y = 1',
          '',
        ]
      ),
    )
    assert [d.format() for d in check_buck(root)] == [
      "vendor/BUCK:1: load() must import strictly ('alias') from "
      "'//:rules.bzl'",
      "vendor/BUCK:4: duplicate alias 'alpha'",
      'vendor/BUCK:5: alias() must specify strictly name and actual',
      'vendor/BUCK:6: alias() name and actual must be non-empty stripped '
      'strings',
      'vendor/BUCK:7: unexpected call rust_library() in vendor/BUCK',
      'vendor/BUCK:8: only load() and alias() statements are allowed in '
      'vendor/BUCK',
      'vendor/BUCK: alias entries must be sorted by name',
      "vendor/BUCK: extra alias 'zebra' -> //alpha-1.0.0:zebra",
      "vendor/BUCK: alias 'alpha' points to //wrong:alpha, expected "
      '//alpha-1.0.0:alpha',
    ]


def test_boot_packages_and_workspace_bzl_parity() -> None:
  with ram_tempdir(prefix='buck-boot-') as root:
    _make_valid_repo(root)
    _write(
      root / 'workspace.bzl',
      'rust_members = [\n'
      '    "boot/missing",\n'
      '    "boot/app",\n'
      '    "boot/app",\n'
      ']\n',
    )
    _write(
      root / 'boot' / 'extra' / 'BUCK',
      '\n'.join(
        [
          'load("@buck//:rules.bzl", "rust_binary", "genrule")',
          'rust_binary(',
          '    name = " ",',
          '    deps = ["vendor//:zzz", "//boot/app:boot_app", '
          '"vendor//alpha-1.0.0:alpha", "vendor//:missing"],',
          '    test_deps = ["//boot/", '
          '"//boot/../vendor/alpha-1.0.0:alpha", '
          '"//boot/app:", "vendor//:"],',
          ')',
          'other()',
          '',
        ]
      ),
    )
    assert [d.format() for d in check_buck(root)] == [
      'workspace.bzl: rust_members must be sorted',
      'workspace.bzl: rust_members must not contain duplicates',
      "workspace.bzl: rust_members missing boot package 'boot/extra'",
      "workspace.bzl: rust_members entry 'boot/missing' has no matching "
      'boot/*/BUCK',
      "boot/extra/BUCK:1: load() imports disallowed symbol(s) 'genrule' "
      "from '@buck//:rules.bzl'",
      'boot/extra/BUCK:2: rust_binary() name must be a non-empty stripped '
      'string',
      'boot/extra/BUCK:4: deps list must be sorted',
      "boot/extra/BUCK:4: deps dependency 'vendor//:zzz' references "
      'unknown alias in vendor/BUCK',
      "boot/extra/BUCK:4: deps dependency 'vendor//alpha-1.0.0:alpha' "
      'must reference //boot/... or unversioned vendor//:<alias>',
      "boot/extra/BUCK:4: deps dependency 'vendor//:missing' references "
      'unknown alias in vendor/BUCK',
      "boot/extra/BUCK:5: test_deps dependency '//boot/' must reference a "
      'valid //boot/<member>:<target>',
      'boot/extra/BUCK:5: test_deps dependency '
      "'//boot/../vendor/alpha-1.0.0:alpha' must reference a valid "
      '//boot/<member>:<target>',
      "boot/extra/BUCK:5: test_deps dependency '//boot/app:' must "
      'reference a valid //boot/<member>:<target>',
      "boot/extra/BUCK:5: test_deps has empty vendor alias 'vendor//:'",
      'boot/extra/BUCK:7: unexpected rule other() in boot BUCK',
    ]


def test_dup_dep_traversal_and_malformed_targets() -> None:
  with ram_tempdir(prefix='buck-dup-traversal-') as root:
    _make_valid_repo(root, with_duplicates=True)
    _write(
      root / 'vendor' / 'alpha-1.0.0' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          '',
          'rust_library(',
          '    name = "alpha",',
          '    version = "1.0.0",',
          '    deps = [',
          '        "//beta-1.0.0",',
          '        "//beta-1.0.0/./sub:beta",',
          '        "//beta-1.0.0/../alpha-1.0.0:alpha",',
          '        "//beta-1.0.0/:beta",',
          '        "//beta-1.0.0:",',
          '    ],',
          ')',
          '',
        ]
      ),
    )
    assert [d.format() for d in check_buck(root)] == [
      'vendor/alpha-1.0.0/BUCK:6: deps list must be sorted',
      "vendor/alpha-1.0.0/BUCK:6: dependency '//beta-1.0.0' must use "
      "canonical unversioned '//:<alias>' form",
      "vendor/alpha-1.0.0/BUCK:6: dependency '//beta-1.0.0/./sub:beta' "
      "must use canonical unversioned '//:<alias>' form",
      'vendor/alpha-1.0.0/BUCK:6: dependency '
      "'//beta-1.0.0/../alpha-1.0.0:alpha' must use canonical unversioned "
      "'//:<alias>' form",
      "vendor/alpha-1.0.0/BUCK:6: dependency '//beta-1.0.0/:beta' must "
      "use canonical unversioned '//:<alias>' form",
      "vendor/alpha-1.0.0/BUCK:6: dependency '//beta-1.0.0:' must use "
      "canonical unversioned '//:<alias>' form",
    ]

    _write(
      root / 'vendor' / 'alpha-1.0.0' / 'BUCK',
      '\n'.join(
        [
          'load("//:rules.bzl", "rust_library")',
          'rust_library(',
          '    name = "alpha",',
          '    version = "1.0.0",',
          '    deps = ["//beta-1.0.0:beta"],',
          ')',
          '',
        ]
      ),
    )
    _write(root / 'vendor' / 'dup.toml', 'version = 1\n')
    assert [d.format() for d in check_buck(root)] == [
      "vendor/alpha-1.0.0/BUCK:5: dependency '//beta-1.0.0:beta' must use "
      "canonical unversioned '//:<alias>' form",
    ]
    _write(
      root / 'vendor' / 'dup.toml',
      'version = 1\n[[duplicate]]\n'
      'snapshots = ["beta-1.0.0", "beta-1.0.0"]\n',
    )
    assert [d.format() for d in check_buck(root)] == [
      "vendor/alpha-1.0.0/BUCK:5: dependency '//beta-1.0.0:beta' must use "
      "canonical unversioned '//:<alias>' form",
    ]


def test_buck_iterdir_and_walk_errors_fail_closed(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='buck-io-err-') as root:
    _make_valid_repo(root)
    real_iterdir = Path.iterdir

    def fail_vendor_iterdir(self: Path) -> Iterator[Path]:
      if self == root / 'vendor':
        raise PermissionError(13, 'denied', str(self))
      return real_iterdir(self)

    monkeypatch.setattr(Path, 'iterdir', fail_vendor_iterdir)
    with pytest.raises(ZeroError, match=r'Failed to read .*vendor'):
      check_buck(root)
    monkeypatch.undo()

    def fail_walk(
      top: object,
      topdown: bool = True,
      onerror: object = None,
      followlinks: bool = False,
    ) -> Iterator[tuple[str, list[str], list[str]]]:
      del top, topdown, followlinks
      assert callable(onerror)
      onerror(PermissionError(13, 'denied', str(root / 'vendor' / 'x')))
      return iter(())

    monkeypatch.setattr(os, 'walk', fail_walk)
    with pytest.raises(ZeroError, match=r'Failed to read .*vendor/x'):
      check_buck(root)
    monkeypatch.undo()

    def fail_boot_iterdir(self: Path) -> Iterator[Path]:
      if self == root / 'boot':
        raise PermissionError(13, 'denied', str(self))
      return real_iterdir(self)

    monkeypatch.setattr(Path, 'iterdir', fail_boot_iterdir)
    with pytest.raises(ZeroError, match=r'Failed to read .*boot'):
      check_buck(root)


def test_extract_vendor_buck_targets(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  with ram_tempdir(prefix='buck-extract-') as root:
    _make_valid_repo(root)
    vendor = root / 'vendor'
    _write(
      vendor / 'bad-1.0.0' / 'BUCK',
      'load("//:rules.bzl", "rust_library"\n',
    )
    _write(
      vendor / 'unpack-1.0.0' / 'BUCK',
      'load("//:rules.bzl", "rust_library")\n'
      'rust_library(name = "u", version = "1.0.0", **extra)\n',
    )
    results = extract_vendor_buck_targets(
      root, vendor, {'alpha-1.0.0', 'bad-1.0.0', 'unpack-1.0.0'}
    )
    assert results == [
      (
        vendor / 'alpha-1.0.0' / 'BUCK',
        vendor / 'alpha-1.0.0',
        [('alpha', '1.0.0')],
      )
    ]

    real_read_text = Path.read_text

    def fail_read(
      self: Path,
      encoding: str | None = None,
      errors: str | None = None,
      newline: str | None = None,
    ) -> str:
      if self == vendor / 'alpha-1.0.0' / 'BUCK':
        raise PermissionError(13, 'denied', str(self))
      return real_read_text(
        self, encoding=encoding, errors=errors, newline=newline
      )

    monkeypatch.setattr(
      'zero.buck.is_pentagram_vendor_buck', lambda _p, _r: True
    )
    monkeypatch.setattr(Path, 'read_text', fail_read)
    with pytest.raises(
      ZeroError, match=r'Failed to read vendor/alpha-1\.0\.0/BUCK'
    ):
      extract_vendor_buck_targets(root, vendor, {'alpha-1.0.0'})
