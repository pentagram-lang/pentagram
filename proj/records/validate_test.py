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
  validate_page_limit,
  validate_positive_id,
  validate_task_kind,
)
from proj.storage import (
  DEFAULT_KIND_NAMES,
  DEPS_MAX_ITEMS,
  DETAILS_MAX_LEN,
  GOAL_TEXT_MAX_LEN,
  KIND_MAX_LEN,
  LEDGER_MAX_LEN,
  NAME_MAX_LEN,
  PATH_MAX_LEN,
  READING_MAX_ITEMS,
  REASON_MAX_LEN,
  REF_MAX_ITEMS,
  SQLITE_INT64_MAX,
  SQLITE_INT64_MIN,
  TAG_MAX_LEN,
  TAGS_MAX_ITEMS,
  ProjectError,
)


def _assert_sentence_case(err: ProjectError) -> None:
  msg = str(err)
  assert msg and msg[0].isupper(), f'Expected sentence case: {msg!r}'


@pytest.mark.parametrize(
  'limit',
  [
    KIND_MAX_LEN,
    NAME_MAX_LEN,
    LEDGER_MAX_LEN,
    DETAILS_MAX_LEN,
    GOAL_TEXT_MAX_LEN,
  ],
)
def test_text_exact_power_of_two_bounds_and_normalization(
  limit: int,
) -> None:
  exact = 'a' * limit
  assert (
    normalize_required_text(
      f'  {exact}  ', field='details', limit=limit, multiline=True
    )
    == exact
  )
  with pytest.raises(
    ProjectError, match=f'exceeds limit of {limit}'
  ) as ei:
    normalize_required_text(
      exact + 'b', field='details', limit=limit, multiline=True
    )
  _assert_sentence_case(ei.value)

  assert (
    normalize_optional_text(
      '   \n\t ', field='details', limit=limit, multiline=True
    )
    is None
  )
  assert (
    normalize_optional_text(
      f' {exact} ', field='details', limit=limit, multiline=True
    )
    == exact
  )

  for bad in ('a\x00b', '  ', 'a\nb', 'a\rb'):
    with pytest.raises(ProjectError) as err_info:
      normalize_required_text(bad, field='name', limit=10, multiline=False)
    _assert_sentence_case(err_info.value)


def test_int64_positive_id_and_limit_validation() -> None:
  assert validate_int64(SQLITE_INT64_MIN, 'x') == SQLITE_INT64_MIN
  assert validate_int64(SQLITE_INT64_MAX, 'x') == SQLITE_INT64_MAX
  for bad_64 in (SQLITE_INT64_MIN - 1, SQLITE_INT64_MAX + 1, 1 << 80):
    with pytest.raises(ProjectError, match='64-bit') as ei:
      validate_int64(bad_64, 'record id')
    _assert_sentence_case(ei.value)
  for bad_pos in (0, -1, -99):
    with pytest.raises(ProjectError, match='positive') as ei:
      validate_positive_id(bad_pos, 'stage id')
    _assert_sentence_case(ei.value)
    with pytest.raises(ProjectError, match='positive') as ei2:
      validate_page_limit(bad_pos)
    _assert_sentence_case(ei2.value)


def test_task_kind_deps_and_tags_exact_bounds() -> None:
  assert validate_task_kind(' build ', DEFAULT_KIND_NAMES) == 'build'
  with pytest.raises(ProjectError, match='Unknown task kind') as ei:
    validate_task_kind('custom', DEFAULT_KIND_NAMES)
  _assert_sentence_case(ei.value)

  exact_deps = list(range(1, DEPS_MAX_ITEMS + 1))
  assert normalize_dep_ids(list(reversed(exact_deps))) == tuple(exact_deps)
  with pytest.raises(ProjectError, match='exceeds limit') as ei:
    normalize_dep_ids([*exact_deps, DEPS_MAX_ITEMS + 1])
  _assert_sentence_case(ei.value)

  exact_tags = [f't{i}' for i in range(TAGS_MAX_ITEMS)]
  assert normalize_tags(list(reversed(exact_tags))) == tuple(
    sorted(exact_tags)
  )
  assert normalize_tags(['a' * TAG_MAX_LEN]) == ('a' * TAG_MAX_LEN,)
  with pytest.raises(ProjectError, match='exceeds limit') as ei:
    normalize_tags([*exact_tags, 'extra'])
  _assert_sentence_case(ei.value)
  with pytest.raises(ProjectError, match='exceeds limit') as ei:
    normalize_tags(['x' * (TAG_MAX_LEN + 1)])
  _assert_sentence_case(ei.value)


def test_path_entries_normalization_edges_and_exact_bounds() -> None:
  assert (
    normalize_path_spec('./doc/README.md', field='reading')
    == 'doc/README.md'
  )
  assert (
    normalize_path_spec('doc/README.md#section-1', field='reading')
    == 'doc/README.md#section-1'
  )
  # ./ strips before length check, so exact 256 normalized passes.
  exact_path = 'a' * PATH_MAX_LEN
  assert (
    normalize_path_spec(f'./{exact_path}', field='reading') == exact_path
  )
  exact_reason = 'r' * REASON_MAX_LEN
  entries = normalize_path_entries(
    [(' .tmp/ctx/note.md#L1-L5 ', f' {exact_reason} ')],
    field='reading',
    max_items=READING_MAX_ITEMS,
  )
  assert entries == (
    PathEntry(path='.tmp/ctx/note.md#L1-L5', reason=exact_reason),
  )

  # Exact max_items pass for both reading (8) and ref (16).
  assert (
    len(
      normalize_path_entries(
        [(f'f{i}.md', 'why') for i in range(READING_MAX_ITEMS)],
        field='reading',
        max_items=READING_MAX_ITEMS,
      )
    )
    == READING_MAX_ITEMS
  )
  assert (
    len(
      normalize_path_entries(
        [(f'f{i}.md', 'why') for i in range(REF_MAX_ITEMS)],
        field='ref',
        max_items=REF_MAX_ITEMS,
      )
    )
    == REF_MAX_ITEMS
  )

  for bad in (
    '',
    '  ',
    '.',
    './',
    'a\x00b.md',
    'a\nb.md',
    '/abs/path.md',
    '../escape.md',
    'sub/../../escape.md',
    'a\\b.md',
    '#only-frag',
    'a.md#',
    'a.md #frag',
    'a.md# frag',
    'a.md#one#two',
    'a' * (PATH_MAX_LEN + 1),
  ):
    with pytest.raises(ProjectError) as ei:
      normalize_path_spec(bad, field='reading')
    _assert_sentence_case(ei.value)

  with pytest.raises(ProjectError, match='exceeds limit') as ei:
    normalize_path_entries(
      [('a.md', 'r' * (REASON_MAX_LEN + 1))],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
  _assert_sentence_case(ei.value)

  with pytest.raises(ProjectError, match='Duplicate path') as ei:
    normalize_path_entries(
      [('a.md', 'one'), ('./a.md', 'two')],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
  _assert_sentence_case(ei.value)

  with pytest.raises(ProjectError, match='exceeds limit') as ei:
    normalize_path_entries(
      [(f'f{i}.md', 'why') for i in range(READING_MAX_ITEMS + 1)],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
  _assert_sentence_case(ei.value)
