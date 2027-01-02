from __future__ import annotations

import pytest

from proj.records import (
  PathEntry,
  normalize_dep_ids,
  normalize_optional_text,
  normalize_path_entries,
  normalize_path_spec,
  normalize_required_text,
  normalize_tags,
  validate_int64,
  validate_positive_id,
  validate_task_kind,
)
from proj.storage import (
  DEFAULT_KIND_NAMES,
  DEPS_MAX_ITEMS,
  PATH_MAX_LEN,
  READING_MAX_ITEMS,
  SQLITE_INT64_MAX,
  SQLITE_INT64_MIN,
  TAG_MAX_LEN,
  TAGS_MAX_ITEMS,
  ProjectError,
)


def test_text_normalization_and_limits() -> None:
  assert (
    normalize_required_text(
      '  hello  ', field='name', limit=10, multiline=False
    )
    == 'hello'
  )
  assert (
    normalize_optional_text(
      '   ', field='details', limit=10, multiline=True
    )
    is None
  )
  assert (
    normalize_optional_text(
      ' a\nb ', field='details', limit=10, multiline=True
    )
    == 'a\nb'
  )
  with pytest.raises(ProjectError, match='NUL'):
    normalize_required_text(
      'a\x00b', field='name', limit=10, multiline=False
    )
  with pytest.raises(ProjectError, match='empty'):
    normalize_required_text('  ', field='name', limit=10, multiline=False)
  with pytest.raises(ProjectError, match='single-line'):
    normalize_required_text(
      'a\nb', field='name', limit=10, multiline=False
    )
  with pytest.raises(ProjectError, match='exceeds limit of 4'):
    normalize_required_text(
      '12345', field='name', limit=4, multiline=False
    )


def test_int64_and_positive_id_validation() -> None:
  assert validate_int64(SQLITE_INT64_MIN, 'x') == SQLITE_INT64_MIN
  assert validate_int64(SQLITE_INT64_MAX, 'x') == SQLITE_INT64_MAX
  with pytest.raises(ProjectError, match='64-bit'):
    validate_int64(SQLITE_INT64_MAX + 1, 'x')
  with pytest.raises(ProjectError, match='positive'):
    validate_positive_id(0, 'stage id')
  with pytest.raises(ProjectError, match='positive'):
    validate_positive_id(-5, 'stage id')


def test_task_kind_deps_and_tags_validation() -> None:
  assert validate_task_kind(' build ', DEFAULT_KIND_NAMES) == 'build'
  with pytest.raises(ProjectError, match='Unknown task kind'):
    validate_task_kind('custom', DEFAULT_KIND_NAMES)

  assert normalize_dep_ids([3, 1, 3, 2]) == (1, 2, 3)
  with pytest.raises(ProjectError, match='exceeds limit'):
    normalize_dep_ids(list(range(1, DEPS_MAX_ITEMS + 2)))

  assert normalize_tags([' b ', 'a', 'b']) == ('a', 'b')
  with pytest.raises(ProjectError, match='exceeds limit'):
    normalize_tags([f't{i}' for i in range(TAGS_MAX_ITEMS + 1)])
  with pytest.raises(ProjectError, match='exceeds limit'):
    normalize_tags(['x' * (TAG_MAX_LEN + 1)])


def test_path_entries_normalization_and_validation() -> None:
  assert normalize_path_spec('./doc/README.md', field='reading') == (
    'doc/README.md'
  )
  assert (
    normalize_path_spec('doc/README.md#section-1', field='reading')
    == 'doc/README.md#section-1'
  )
  entries = normalize_path_entries(
    [(' .tmp/ctx/note.md#L1-L5 ', ' Key note ')],
    field='reading',
    max_items=READING_MAX_ITEMS,
  )
  assert entries == (
    PathEntry(path='.tmp/ctx/note.md#L1-L5', reason='Key note'),
  )

  for bad in (
    '/abs/path.md',
    '../escape.md',
    'a\\b.md',
    '#only-frag',
    'a.md#',
  ):
    with pytest.raises(ProjectError):
      normalize_path_spec(bad, field='reading')

  with pytest.raises(ProjectError, match='exceeds limit'):
    normalize_path_spec('a' * (PATH_MAX_LEN + 1), field='reading')

  with pytest.raises(ProjectError, match='Duplicate path'):
    normalize_path_entries(
      [('a.md', 'one'), ('./a.md', 'two')],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )

  with pytest.raises(ProjectError, match='exceeds limit'):
    normalize_path_entries(
      [(f'f{i}.md', 'why') for i in range(READING_MAX_ITEMS + 1)],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
