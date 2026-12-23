from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from zero.doc_lint import check_docs
from zero.lib import Diagnostic, ZeroError
from zero.tst import (
  init_git_repo,
  ram_tempdir,
  run_git,
  scrub_git_environ,
)


@pytest.fixture
def shm_repo(monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
  with ram_tempdir(prefix='zero-doc-test-') as root:
    home = root / 'home'
    home.mkdir()
    repo = root / 'repo'
    env = scrub_git_environ(monkeypatch, home)
    init_git_repo(repo, env=env)
    yield repo


def _write(repo: Path, rel: str, text: str) -> None:
  p = repo / rel
  p.parent.mkdir(parents=True, exist_ok=True)
  p.write_text(text, encoding='utf-8')


def test_valid_surface_and_fenced_fixtures(shm_repo: Path) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n'
    '## Guide\n\n[Guide](guide.md)\n\n'
    '## Hidden\n\n[Hidden](.hidden/README.md)\n',
  )
  _write(
    shm_repo,
    'guide.md',
    '# Guide\n\n'
    'See [Root](README.md#guide) and [root](README.md#guide).\n'
    'External [web](https://example.com) and [proto](//cdn.test/a).\n'
    'Code [src](mod.rs) and [self](#section-0-a).\n\n'
    '## Section `0` a\n\nText.\n',
  )
  _write(
    shm_repo,
    'guide.test.md',
    '# Tests\n\n'
    '## Use guide\n\n'
    '**Task**\n\n'
    'Read:\n\n'
    '```md\n'
    '# Not an H1\n'
    '### Not an H3\n'
    '```\n\n'
    '**Assert**\n\n'
    '- Cites [guide](guide.md).\n',
  )
  _write(shm_repo, '.hidden/README.md', '# Hidden\n\nLeaf.\n')
  _write(shm_repo, 'mod.rs', 'fn main() {}\n')
  _write(
    shm_repo,
    'only_code/item.test.md',
    '# Tests\n\n## Run\n\n**Task**\n\nDo.\n\n**Assert**\n\n- Pass.\n',
  )
  _write(shm_repo, 'only_code/item.rs', 'fn item() {}\n')
  assert check_docs(shm_repo) == []


def test_companion_naming_and_pairing(shm_repo: Path) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n## Dup\n\n[Dup](dup.md)\n',
  )
  _write(shm_repo, 'dup.md', '# Dup\n')
  _write(shm_repo, 'dup.rs', '')
  _write(
    shm_repo,
    'dup.test.md',
    '# Tests\n\n## A\n\n**Task**\n\nDo.\n\n**Assert**\n\n- Ok.\n',
  )
  _write(
    shm_repo,
    'orphan.test.md',
    '# Tests\n\n## A\n\n**Task**\n\nDo.\n\n**Assert**\n\n- Ok.\n',
  )
  _write(shm_repo, 'a.b.test.md', '# Tests\n')
  _write(shm_repo, 'bad_test.md', '# Tests\n')

  assert check_docs(shm_repo) == [
    Diagnostic(
      'a.b.test.md',
      "invalid test companion name 'a.b.test.md'; "
      'expected <stem>.test.md without "." or "test" in stem',
    ),
    Diagnostic(
      'bad_test.md',
      "invalid test companion name 'bad_test.md'; "
      'expected <stem>.test.md without "." or "test" in stem',
    ),
    Diagnostic(
      'dup.test.md',
      "test companion 'dup.test.md' matches multiple siblings: "
      'dup.md, dup.rs',
    ),
    Diagnostic(
      'orphan.test.md',
      "test companion 'orphan.test.md' lacks "
      'non-test sibling orphan.<ext>',
    ),
  ]


def test_companion_structure_failures(shm_repo: Path) -> None:
  _write(shm_repo, 'README.md', '# Root\n\n## A\n\n[A](a.md)\n')
  _write(shm_repo, 'a.md', '# A\n')
  _write(
    shm_repo,
    'a.test.md',
    '# Wrong\n\n'
    'Prose before H2.\n\n'
    '## Dup\n\n'
    'No task.\n\n'
    '**Assert**\n\n'
    '- Ok.\n\n'
    '## Dup\n\n'
    '**Task**\n\n'
    '**Assert**\n\n'
    '- \n\n'
    'Extra paragraph.\n\n'
    '### Bad H3\n',
  )
  assert check_docs(shm_repo) == [
    Diagnostic('a.test.md', 'test companion must start with "# Tests"', 1),
    Diagnostic(
      'a.test.md', 'expected "## <name>" immediately after "# Tests"', 3
    ),
    Diagnostic('a.test.md', "duplicate test heading 'Dup'", 13),
    Diagnostic('a.test.md', 'unexpected H3 heading in test companion', 23),
    Diagnostic('a.test.md', "test 'Dup' must start with **Task**", 5),
    Diagnostic(
      'a.test.md', "test 'Dup' requires Task content before **Assert**", 17
    ),
    Diagnostic(
      'a.test.md',
      "test 'Dup' must have one bullet list after **Assert**",
      17,
    ),
    Diagnostic(
      'a.test.md',
      'duplicate heading identifier #dup (first on line 5)',
      13,
    ),
  ]


def test_headings_links_and_empty_assert_item(shm_repo: Path) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n## Target\n\n[Target](target.md)\n',
  )
  _write(
    shm_repo,
    'target.md',
    '# Title\n\n## title\n\n'
    '[q](README.md?a=1)\n\n'
    '[esc](../out.md)\n\n'
    '[abs](/README.md)\n\n'
    '[dir](sub/)\n\n'
    '[case](Readme.md)\n\n'
    '[miss](none.md)\n\n'
    '[nonmd](x.rs#frag)\n\n'
    '[badfrag](README.md#missing)\n\n'
    '[one](README.md#target)\n\n'
    '[two](README.md#target)\n',
  )
  _write(shm_repo, 'sub/README.md', '# Sub\n')
  _write(shm_repo, 'x.rs', '')
  _write(
    shm_repo,
    'target.test.md',
    '# Tests\n\n## Empty item\n\n**Task**\n\nDo.\n\n**Assert**\n\n- \n',
  )

  assert check_docs(shm_repo) == [
    Diagnostic(
      'target.test.md',
      "test 'Empty item' has an empty Assert bullet item",
      11,
    ),
    Diagnostic(
      'target.md',
      'duplicate heading identifier #title (first on line 1)',
      3,
    ),
    Diagnostic(
      'target.md',
      "query string is not allowed in local link 'README.md?a=1'",
      5,
    ),
    Diagnostic('target.md', "link '../out.md' escapes repository root", 7),
    Diagnostic(
      'target.md',
      "link '/README.md' must be relative, not root-anchored",
      9,
    ),
    Diagnostic('target.md', "link 'sub/' targets a directory", 11),
    Diagnostic(
      'target.md',
      "link 'Readme.md' target 'Readme.md' not found in inventory",
      13,
    ),
    Diagnostic(
      'target.md',
      "link 'none.md' target 'none.md' not found in inventory",
      15,
    ),
    Diagnostic(
      'target.md',
      "fragment link 'x.rs#frag' targets non-Markdown file 'x.rs'",
      17,
    ),
    Diagnostic('target.md', 'missing heading #missing in README.md', 19),
    Diagnostic(
      'target.md',
      "inconsistent link text 'two' for 'README.md#target' "
      "(was 'one' on line 21)",
      23,
    ),
    Diagnostic(
      'README.md', 'missing H2 index section linking to sub/README.md'
    ),
  ]


def test_readme_index_and_inventory_filtering(shm_repo: Path) -> None:
  _write(shm_repo, '.gitignore', 'ignored.md\n')
  _write(shm_repo, 'ignored.md', '# Ignored\n')
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n'
    '## Both\n\n[A](a.md) [B](b.md)\n\n'
    '## Empty\n\nNo child link.\n\n'
    '## Again\n\n[A](a.md)\n',
  )
  _write(shm_repo, 'a.md', '# A\n')
  _write(shm_repo, 'b.md', '# B\n')
  _write(shm_repo, 'c.md', '# C\n')
  _write(shm_repo, 'orphan_dir/leaf.md', '# Leaf\n')
  _write(shm_repo, 'deleted.md', '# Deleted\n')
  run_git(['add', 'deleted.md'], repo=shm_repo)
  (shm_repo / 'deleted.md').unlink()

  outside = shm_repo.parent / 'outside_escape_test.md'
  outside.write_text('# Outside\n', encoding='utf-8')
  (shm_repo / 'escape.md').symlink_to(outside)
  diags = check_docs(shm_repo)

  assert diags == [
    Diagnostic(
      'orphan_dir/README.md', "directory 'orphan_dir' is missing README.md"
    ),
    Diagnostic(
      'README.md',
      'index H2 section must link to exactly one direct child (found 2)',
      3,
    ),
    Diagnostic(
      'README.md',
      'index H2 section must link to exactly one direct child (found 0)',
      7,
    ),
    Diagnostic(
      'README.md', 'direct child a.md linked from multiple H2 sections', 11
    ),
    Diagnostic('README.md', 'missing H2 index section linking to c.md'),
  ]


def test_heading_hierarchy_and_index_headings(shm_repo: Path) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n'
    '## A\n\n[A](a.md)\n\n### Bad index H3\n\n'
    '## B\n\n[B](b.md)\n\n'
    '## C\n\n[C](c.md)\n\n'
    '## License\n\n[License](LICENSE.md)\n\n'
    '## Sub\n\n[Sub](sub/README.md)\n\n'
    '## Empty index\n\n[Empty index](empty_idx/README.md)\n',
  )
  _write(shm_repo, 'LICENSE.md', 'Plain license text without headings.\n')
  _write(shm_repo, 'sub/README.md', '# Sub\n\n## Leaf\n\n### Allowed H3\n')
  _write(shm_repo, 'empty_idx/README.md', 'Prose without headings.\n')
  _write(shm_repo, 'empty_idx/item.md', '# Item\n')
  _write(shm_repo, 'a.md', '## Starts at H2\n\n### Child\n')
  _write(shm_repo, 'b.md', '# First\n\n# Second\n')
  _write(
    shm_repo,
    'c.md',
    '# Top\n\n### Skip to H3\n\n## Ok\n\n#### Skip to H4\n',
  )

  assert check_docs(shm_repo) == [
    Diagnostic('a.md', 'first heading must be H1, found H2', 1),
    Diagnostic(
      'b.md', 'unexpected H1 heading; only the first heading may be H1', 3
    ),
    Diagnostic('c.md', 'heading level H3 skips from H1', 3),
    Diagnostic('c.md', 'heading level H4 skips from H2', 7),
    Diagnostic('README.md', 'unexpected H3 heading in index README', 7),
    Diagnostic(
      'empty_idx/README.md', 'index README is missing H1 title', 1
    ),
    Diagnostic(
      'empty_idx/README.md',
      'missing H2 index section linking to empty_idx/item.md',
    ),
  ]


def test_read_errors_and_explicit_inventory(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  _write(shm_repo, 'README.md', '# Root\n')
  assert check_docs(shm_repo, inventory=['README.md']) == []

  (shm_repo / 'README.md').write_bytes(b'\xff\xfe')
  with pytest.raises(ZeroError, match=r'Failed to read README\.md:'):
    check_docs(shm_repo, inventory=['README.md'])

  _write(shm_repo, 'README.md', '# Root\n')

  def fail_read(self: Path, encoding: str = 'utf-8') -> str:
    del self, encoding
    raise PermissionError('denied')

  monkeypatch.setattr(Path, 'read_text', fail_read)
  with pytest.raises(
    ZeroError, match=r'Failed to read README\.md: denied'
  ):
    check_docs(shm_repo, inventory=['README.md'])


def test_nested_readme_reachability_missing_ancestors(
  shm_repo: Path,
) -> None:
  _write(shm_repo, 'README.md', '# Root\n\n## Ok\n\n[Ok](ok/README.md)\n')
  _write(
    shm_repo, 'ok/README.md', '# Ok\n\n## Sub\n\n[Sub](sub/README.md)\n'
  )
  _write(
    shm_repo, 'ok/sub/README.md', '# Sub\n\n## Leaf\n\n[Leaf](leaf.md)\n'
  )
  _write(shm_repo, 'ok/sub/leaf.md', '# Leaf\n')
  _write(shm_repo, 'a/code.rs', 'fn a() {}\n')
  _write(shm_repo, 'a/b/README.md', '# Orphan\n')
  _write(shm_repo, 'x/y/z/README.md', '# Deep orphan\n')

  assert check_docs(shm_repo) == [
    Diagnostic('a/README.md', "directory 'a' is missing README.md"),
    Diagnostic('x/README.md', "directory 'x' is missing README.md"),
    Diagnostic('x/y/README.md', "directory 'x/y' is missing README.md"),
  ]


def test_nested_readme_missing_root_readme(shm_repo: Path) -> None:
  _write(shm_repo, 'sub/README.md', '# Sub\n')
  assert check_docs(shm_repo) == [
    Diagnostic('README.md', "directory '.' is missing README.md"),
  ]


def test_nested_heading_bans_in_companions_and_indexes(
  shm_repo: Path,
) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n'
    '> # Quoted H1\n\n'
    '## A\n\n'
    '[A](a.md)\n\n'
    '> ## Quoted H2\n'
    '>\n'
    '> ### Quoted H3\n\n'
    '- Item\n'
    '  ## List H2\n'
    '  ### List H3\n\n'
    '```md\n'
    '# Fenced H1\n'
    '## Fenced H2\n'
    '### Fenced H3\n'
    '```\n',
  )
  _write(shm_repo, 'a.md', '# A\n')
  _write(
    shm_repo,
    'a.test.md',
    '# Tests\n\n'
    '## Check\n\n'
    '**Task**\n\n'
    '> # Quoted H1\n'
    '>\n'
    '> ## Quoted H2\n'
    '>\n'
    '> ### Quoted H3\n\n'
    '- Item\n'
    '  ## List H2\n'
    '  ### List H3\n\n'
    '```md\n'
    '# Fenced H1\n'
    '### Fenced H3\n'
    '```\n\n'
    '**Assert**\n\n'
    '- Passes\n'
    '  ### Assert H3\n',
  )

  assert check_docs(shm_repo) == [
    Diagnostic(
      'a.test.md', 'unexpected nested H1 heading in test companion', 7
    ),
    Diagnostic(
      'a.test.md', 'unexpected nested H2 heading in test companion', 9
    ),
    Diagnostic(
      'a.test.md', 'unexpected nested H3 heading in test companion', 11
    ),
    Diagnostic(
      'a.test.md', 'unexpected nested H2 heading in test companion', 14
    ),
    Diagnostic(
      'a.test.md', 'unexpected nested H3 heading in test companion', 15
    ),
    Diagnostic(
      'a.test.md', 'unexpected nested H3 heading in test companion', 25
    ),
    Diagnostic(
      'README.md',
      'unexpected H1 heading; only the first heading may be H1',
      3,
    ),
    Diagnostic(
      'README.md', 'unexpected nested H1 heading in index README', 3
    ),
    Diagnostic(
      'README.md', 'unexpected nested H2 heading in index README', 9
    ),
    Diagnostic(
      'README.md', 'unexpected nested H3 heading in index README', 11
    ),
    Diagnostic(
      'README.md', 'unexpected nested H2 heading in index README', 14
    ),
    Diagnostic(
      'README.md', 'unexpected nested H3 heading in index README', 15
    ),
  ]


def test_index_whole_file_child_link_and_sibling_exclusivity(
  shm_repo: Path,
) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n'
    'Intro mentions [D](d.md).\n\n'
    '## A\n\n'
    '[A](a.md) covers [details](a.md#details).\n\n'
    '## B\n\n'
    '[B section](b.md#sec) only.\n\n'
    '## C\n\n'
    '[C](c.md) references [B section](b.md#sec).\n\n'
    '## [D](d.md)\n\n'
    'Heading link only.\n',
  )
  _write(shm_repo, 'a.md', '# A\n\n## Details\n')
  _write(shm_repo, 'b.md', '# B\n\n## Sec\n')
  _write(shm_repo, 'c.md', '# C\n')
  _write(shm_repo, 'd.md', '# D\n')

  assert check_docs(shm_repo) == [
    Diagnostic(
      'README.md',
      'index H2 section must include a whole-file link to b.md',
      9,
    ),
    Diagnostic(
      'README.md',
      'index H2 section must link to exactly one direct child (found 2)',
      13,
    ),
    Diagnostic(
      'README.md',
      'index H2 section must link to exactly one direct child (found 0)',
      17,
    ),
    Diagnostic(
      'README.md', 'direct child b.md linked from multiple H2 sections', 13
    ),
    Diagnostic('README.md', 'missing H2 index section linking to d.md'),
  ]


def test_directory_grouping_multi_level_indexes(shm_repo: Path) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n'
    '## Top\n\n[Top](top.md)\n\n'
    '## A\n\n[A](a/README.md)\n\n'
    '## B\n\n[B](b/README.md)\n',
  )
  _write(shm_repo, 'top.md', '# Top\n')
  _write(
    shm_repo,
    'a/README.md',
    '# A\n\n'
    '## Leaf\n\n[Leaf](leaf.md)\n\n'
    '## Sub\n\n[Sub](sub/README.md)\n',
  )
  _write(shm_repo, 'a/leaf.md', '# A leaf\n')
  _write(
    shm_repo,
    'a/sub/README.md',
    '# Sub\n\n## Deep\n\n[Deep](deep.md)\n',
  )
  _write(shm_repo, 'a/sub/deep.md', '# Deep\n')
  _write(shm_repo, 'b/README.md', '# B\n\n## Leaf\n\n[Leaf](leaf.md)\n')
  _write(shm_repo, 'b/leaf.md', '# B leaf\n')

  assert check_docs(shm_repo) == []


def test_inventoried_files_dedup_and_stat_errors(
  shm_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  _write(shm_repo, 'README.md', '# Root\n\n## A\n\n[A](a.md)\n')
  _write(shm_repo, 'a.md', '# A\n')
  _write(
    shm_repo,
    'a.test.md',
    '# Tests\n\n## Check\n\n**Task**\n\nDo.\n\n**Assert**\n\n- Ok.\n',
  )
  _write(shm_repo, 'plain.txt', 'file')
  assert (
    check_docs(
      shm_repo,
      inventory=[
        'README.md',
        'README.md',
        'a.md',
        'a.md',
        'a.test.md',
        'a.test.md',
        'plain.txt/missing.md',
      ],
    )
    == []
  )

  target = shm_repo / 'a.md'
  real_stat = Path.stat

  def deny_stat(
    self: Path, *, follow_symlinks: bool = True
  ) -> os.stat_result:
    if self == target:
      raise PermissionError(13, 'denied')
    return real_stat(self, follow_symlinks=follow_symlinks)

  monkeypatch.setattr(Path, 'stat', deny_stat)
  with pytest.raises(ZeroError, match=r'Failed to stat a\.md: .*denied'):
    check_docs(shm_repo, inventory=['README.md', 'a.md'])


def test_nested_empty_assert_bullet_and_image_alt_text(
  shm_repo: Path,
) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n## Guide\n\n[Guide](guide.md)\n',
  )
  _write(
    shm_repo,
    'guide.md',
    '# ![Logo](logo.png) Guide\n\n'
    'See [logo](#logo-guide).\n'
    'First [![Alt](logo.png) item](README.md#guide) and '
    'second [Other](README.md#guide).\n',
  )
  _write(
    shm_repo,
    'guide.test.md',
    '# Tests\n\n'
    '## Nested empty\n\n'
    '**Task**\n\n'
    'Do.\n\n'
    '**Assert**\n\n'
    '- Outer item\n\n'
    '  - \n',
  )
  _write(shm_repo, 'logo.png', '')

  assert check_docs(shm_repo) == [
    Diagnostic(
      'guide.test.md',
      "test 'Nested empty' has an empty Assert bullet item",
      11,
    ),
    Diagnostic(
      'guide.md',
      "inconsistent link text 'Other' for 'README.md#guide' "
      "(was 'Alt item' on line 3)",
      3,
    ),
  ]


def test_vendor_snapshot_scoping(shm_repo: Path) -> None:
  _write(
    shm_repo,
    'README.md',
    '# Root\n\n## Vendor\n\n[Vendor](vendor/README.md)\n',
  )
  _write(shm_repo, 'vendor/README.md', '# Vendor\n')
  _write(shm_repo, 'vendor/dup.toml', 'version = 1\n')
  _write(
    shm_repo,
    'vendor/foo-1.0.0/README.md',
    '## Bad heading\n\n[broken](missing.md)\n',
  )
  _write(shm_repo, 'vendor/foo-1.0.0/notes.md', '### Skipped H3\n')
  _write(shm_repo, 'vendor/foo-1.0.0/bad_test.md', 'not a companion\n')
  _write(shm_repo, 'vendor/foo-1.0.0/nested/deep.md', 'orphan\n')
  assert check_docs(shm_repo) == []

  _write(shm_repo, 'vendor/README.md', '## Not H1\n')
  assert check_docs(shm_repo) == [
    Diagnostic('vendor/README.md', 'first heading must be H1, found H2', 1)
  ]

  _write(shm_repo, 'vendor/README.md', '# Vendor\n')
  _write(shm_repo, 'vendor/extra.md', '# Extra\n')
  assert check_docs(shm_repo) == [
    Diagnostic(
      'vendor/README.md',
      'missing H2 index section linking to vendor/extra.md',
    )
  ]
