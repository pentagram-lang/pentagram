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
def test_text_exact_power_of_two_bounds(limit: int) -> None:
  exact = 'a' * limit
  assert (
    normalize_required_text(
      f'  {exact}  ', field='details', limit=limit, multiline=True
    )
    == exact
  )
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

  with pytest.raises(ProjectError) as err:
    normalize_required_text(
      exact + 'b', field='details', limit=limit, multiline=True
    )
  assert str(err.value) == (
    f'Details exceeds limit of {limit} characters (got {limit + 1})'
  )


@pytest.mark.parametrize(
  ('raw', 'expected_msg'),
  [
    ('a\x00b', 'Name must not contain NUL bytes'),
    ('  ', 'Name must not be empty'),
    ('a\nb', 'Name must be single-line text'),
    ('a\rb', 'Name must be single-line text'),
  ],
)
def test_normalize_required_text_rejects_invalid(
  raw: str, expected_msg: str
) -> None:
  with pytest.raises(ProjectError) as err:
    normalize_required_text(raw, field='name', limit=10, multiline=False)
  assert str(err.value) == expected_msg


@pytest.mark.parametrize('value', [SQLITE_INT64_MIN, SQLITE_INT64_MAX])
def test_validate_int64_accepts_bounds(value: int) -> None:
  assert validate_int64(value, 'x') == value


@pytest.mark.parametrize(
  'bad_64', [SQLITE_INT64_MIN - 1, SQLITE_INT64_MAX + 1, 1 << 80]
)
def test_validate_int64_rejects_overflow(bad_64: int) -> None:
  with pytest.raises(ProjectError) as err:
    validate_int64(bad_64, 'record id')
  assert str(err.value) == (
    f'Record id exceeds SQLite 64-bit integer range (got {bad_64})'
  )


@pytest.mark.parametrize('bad_pos', [0, -1, -99])
def test_validate_positive_id_and_limit_reject_non_positive(
  bad_pos: int,
) -> None:
  with pytest.raises(ProjectError) as id_err:
    validate_positive_id(bad_pos, 'stage id')
  assert str(id_err.value) == (
    f'Stage id must be a positive integer (got {bad_pos})'
  )

  with pytest.raises(ProjectError) as limit_err:
    validate_page_limit(bad_pos)
  assert str(limit_err.value) == (
    f'Limit must be a positive integer (got {bad_pos})'
  )


def test_task_kind_deps_and_tags_exact_bounds() -> None:
  assert validate_task_kind(' build ', DEFAULT_KIND_NAMES) == 'build'
  with pytest.raises(ProjectError) as kind_err:
    validate_task_kind('custom', DEFAULT_KIND_NAMES)
  assert str(kind_err.value) == (
    "Unknown task kind 'custom'; valid kinds: "
    + ', '.join(sorted(DEFAULT_KIND_NAMES))
  )

  exact_deps = list(range(1, DEPS_MAX_ITEMS + 1))
  assert normalize_dep_ids(list(reversed(exact_deps))) == tuple(exact_deps)
  with pytest.raises(ProjectError) as dep_err:
    normalize_dep_ids([*exact_deps, DEPS_MAX_ITEMS + 1])
  assert str(dep_err.value) == (
    f'Depends on exceeds limit of {DEPS_MAX_ITEMS} items '
    f'(got {DEPS_MAX_ITEMS + 1})'
  )

  exact_tags = [f't{i}' for i in range(TAGS_MAX_ITEMS)]
  assert normalize_tags(list(reversed(exact_tags))) == tuple(
    sorted(exact_tags)
  )
  assert normalize_tags(['a' * TAG_MAX_LEN]) == ('a' * TAG_MAX_LEN,)
  with pytest.raises(ProjectError) as tags_err:
    normalize_tags([*exact_tags, 'extra'])
  assert str(tags_err.value) == (
    f'Tags exceeds limit of {TAGS_MAX_ITEMS} items '
    f'(got {TAGS_MAX_ITEMS + 1})'
  )
  with pytest.raises(ProjectError) as tag_len_err:
    normalize_tags(['x' * (TAG_MAX_LEN + 1)])
  assert str(tag_len_err.value) == (
    f'Tag exceeds limit of {TAG_MAX_LEN} characters '
    f'(got {TAG_MAX_LEN + 1})'
  )


def test_path_entries_normalization_and_exact_bounds() -> None:
  exact_path = 'a' * PATH_MAX_LEN
  exact_reason = 'r' * REASON_MAX_LEN
  assert (
    normalize_path_spec('./doc/README.md', field='reading')
    == 'doc/README.md'
  )
  assert (
    normalize_path_spec('doc/README.md#section-1', field='reading')
    == 'doc/README.md#section-1'
  )
  assert (
    normalize_path_spec(f'./{exact_path}', field='reading') == exact_path
  )

  assert normalize_path_entries(
    [(' .tmp/ctx/note.md#L1-L5 ', f' {exact_reason} ')],
    field='reading',
    max_items=READING_MAX_ITEMS,
  ) == (PathEntry(path='.tmp/ctx/note.md#L1-L5', reason=exact_reason),)

  reading_full = tuple(
    PathEntry(path=f'f{i}.md', reason='why')
    for i in range(READING_MAX_ITEMS)
  )
  assert (
    normalize_path_entries(
      [(entry.path, entry.reason) for entry in reading_full],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
    == reading_full
  )

  ref_full = tuple(
    PathEntry(path=f'f{i}.md', reason='why') for i in range(REF_MAX_ITEMS)
  )
  assert (
    normalize_path_entries(
      [(entry.path, entry.reason) for entry in ref_full],
      field='ref',
      max_items=REF_MAX_ITEMS,
    )
    == ref_full
  )


@pytest.mark.parametrize(
  ('bad', 'expected_msg'),
  [
    ('', 'Reading path must not be empty'),
    ('  ', 'Reading path must not be empty'),
    ('.', "Reading path must stay inside the repository (got '.')"),
    ('./', "Reading path must stay inside the repository (got './')"),
    ('a\x00b.md', 'Reading path must not contain NUL bytes'),
    ('a\nb.md', 'Reading path must be single-line text'),
    (
      '/abs/path.md',
      "Reading path must be relative (got '/abs/path.md')",
    ),
    (
      '../escape.md',
      "Reading path must stay inside the repository (got '../escape.md')",
    ),
    (
      'sub/../../escape.md',
      'Reading path must stay inside the repository '
      "(got 'sub/../../escape.md')",
    ),
    (
      'a\\b.md',
      "Reading path must use forward slashes (got 'a\\\\b.md')",
    ),
    (
      '#only-frag',
      'Reading path must include a file path before "#" '
      "(got '#only-frag')",
    ),
    (
      'a.md#',
      'Reading fragment after "#" must be non-empty '
      "without leading whitespace (got 'a.md#')",
    ),
    (
      'a.md #frag',
      'Reading path must not have whitespace around "#" '
      "(got 'a.md #frag')",
    ),
    (
      'a.md# frag',
      'Reading fragment after "#" must be non-empty '
      "without leading whitespace (got 'a.md# frag')",
    ),
    (
      'a.md#one#two',
      'Reading path must contain at most one "#" fragment '
      "(got 'a.md#one#two')",
    ),
    (
      'a' * (PATH_MAX_LEN + 1),
      f'Reading path exceeds limit of {PATH_MAX_LEN} characters '
      f'(got {PATH_MAX_LEN + 1})',
    ),
  ],
)
def test_normalize_path_spec_rejects_invalid(
  bad: str, expected_msg: str
) -> None:
  with pytest.raises(ProjectError) as err:
    normalize_path_spec(bad, field='reading')
  assert str(err.value) == expected_msg


def test_normalize_path_entries_rejects_reason_duplicate_and_count() -> (
  None
):
  with pytest.raises(ProjectError) as reason_err:
    normalize_path_entries(
      [('a.md', 'r' * (REASON_MAX_LEN + 1))],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
  assert str(reason_err.value) == (
    f'Reading reason exceeds limit of {REASON_MAX_LEN} characters '
    f'(got {REASON_MAX_LEN + 1})'
  )

  with pytest.raises(ProjectError) as dup_err:
    normalize_path_entries(
      [('a.md', 'one'), ('./a.md', 'two')],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
  assert str(dup_err.value) == 'Duplicate path in reading: a.md'

  with pytest.raises(ProjectError) as count_err:
    normalize_path_entries(
      [(f'f{i}.md', 'why') for i in range(READING_MAX_ITEMS + 1)],
      field='reading',
      max_items=READING_MAX_ITEMS,
    )
  assert str(count_err.value) == (
    f'Reading exceeds limit of {READING_MAX_ITEMS} items '
    f'(got {READING_MAX_ITEMS + 1})'
  )
