from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import PurePosixPath

from proj.records.types import PathEntry
from proj.storage import (
  DEPS_MAX_ITEMS,
  KIND_MAX_LEN,
  PATH_MAX_LEN,
  REASON_MAX_LEN,
  SQLITE_INT64_MAX,
  SQLITE_INT64_MIN,
  TAG_MAX_LEN,
  TAGS_MAX_ITEMS,
  ProjectError,
)


def _field_label(field: str) -> str:
  text = field.replace('_', ' ').strip()
  if not text:
    return 'Field'
  return f'{text[0].upper()}{text[1:]}'


def validate_int64(value: int, field: str) -> int:
  if value < SQLITE_INT64_MIN or value > SQLITE_INT64_MAX:
    raise ProjectError(
      f'{_field_label(field)} exceeds SQLite 64-bit integer range '
      f'(got {value})'
    )
  return value


def validate_positive_id(value: int, field: str = 'id') -> int:
  validate_int64(value, field)
  if value <= 0:
    raise ProjectError(
      f'{_field_label(field)} must be a positive integer (got {value})'
    )
  return value


def validate_page_limit(value: int) -> int:
  return validate_positive_id(value, 'limit')


def normalize_required_text(
  raw: str, *, field: str, limit: int, multiline: bool
) -> str:
  label = _field_label(field)
  if '\x00' in raw:
    raise ProjectError(f'{label} must not contain NUL bytes')
  text = raw.strip()
  if not text:
    raise ProjectError(f'{label} must not be empty')
  if not multiline and ('\n' in text or '\r' in text):
    raise ProjectError(f'{label} must be single-line text')
  if len(text) > limit:
    raise ProjectError(
      f'{label} exceeds limit of {limit} characters (got {len(text)})'
    )
  return text


def normalize_optional_text(
  raw: str | None, *, field: str, limit: int, multiline: bool
) -> str | None:
  if raw is None:
    return None
  label = _field_label(field)
  if '\x00' in raw:
    raise ProjectError(f'{label} must not contain NUL bytes')
  text = raw.strip()
  if not text:
    return None
  if not multiline and ('\n' in text or '\r' in text):
    raise ProjectError(f'{label} must be single-line text')
  if len(text) > limit:
    raise ProjectError(
      f'{label} exceeds limit of {limit} characters (got {len(text)})'
    )
  return text


def validate_task_kind(raw: str, allowed_kinds: Sequence[str]) -> str:
  kind = normalize_required_text(
    raw, field='kind', limit=KIND_MAX_LEN, multiline=False
  )
  allowed = tuple(sorted(set(allowed_kinds)))
  if kind not in allowed:
    joined = ', '.join(allowed)
    raise ProjectError(
      f'Unknown task kind {kind!r}; valid kinds: {joined}'
    )
  return kind


def normalize_dep_ids(
  raw_ids: Sequence[int], *, field: str = 'depends_on'
) -> tuple[int, ...]:
  ids = tuple(
    sorted({validate_positive_id(item, field) for item in raw_ids})
  )
  if len(ids) > DEPS_MAX_ITEMS:
    raise ProjectError(
      f'{_field_label(field)} exceeds limit of {DEPS_MAX_ITEMS} items '
      f'(got {len(ids)})'
    )
  return ids


def normalize_tags(raw_tags: Sequence[str]) -> tuple[str, ...]:
  tags = tuple(
    sorted(
      {
        normalize_required_text(
          tag, field='tag', limit=TAG_MAX_LEN, multiline=False
        )
        for tag in raw_tags
      }
    )
  )
  if len(tags) > TAGS_MAX_ITEMS:
    raise ProjectError(
      f'Tags exceeds limit of {TAGS_MAX_ITEMS} items (got {len(tags)})'
    )
  return tags


def normalize_path_spec(raw_path: str, *, field: str) -> str:
  label = _field_label(f'{field} path')
  if '\x00' in raw_path:
    raise ProjectError(f'{label} must not contain NUL bytes')
  text = raw_path.strip()
  if not text:
    raise ProjectError(f'{label} must not be empty')
  if '\n' in text or '\r' in text:
    raise ProjectError(f'{label} must be single-line text')
  base, sep, fragment = text.partition('#')
  if '\\' in base:
    raise ProjectError(f'{label} must use forward slashes (got {text!r})')
  if base != base.strip():
    raise ProjectError(
      f'{label} must not have whitespace around "#" (got {text!r})'
    )
  if not base:
    raise ProjectError(
      f'{label} must include a file path before "#" (got {text!r})'
    )
  if base.startswith('/'):
    raise ProjectError(f'{label} must be relative (got {text!r})')
  parts = PurePosixPath(base).parts
  if not parts or any(part == '..' for part in parts):
    raise ProjectError(
      f'{label} must stay inside the repository (got {text!r})'
    )
  clean_base = PurePosixPath(*parts).as_posix()
  if clean_base in ('', '.'):
    raise ProjectError(f'{label} is empty after normalization')
  if sep:
    if '#' in fragment:
      raise ProjectError(
        f'{label} must contain at most one "#" fragment (got {text!r})'
      )
    clean_frag = fragment.strip()
    if not clean_frag or clean_frag != fragment:
      raise ProjectError(
        f'{_field_label(field)} fragment after "#" must be non-empty '
        f'without leading whitespace (got {text!r})'
      )
    normalized = f'{clean_base}#{clean_frag}'
  else:
    normalized = clean_base
  if len(normalized) > PATH_MAX_LEN:
    raise ProjectError(
      f'{label} exceeds limit of {PATH_MAX_LEN} characters '
      f'(got {len(normalized)})'
    )
  return normalized


def normalize_path_entries(
  raw_entries: Sequence[tuple[str, str]], *, field: str, max_items: int
) -> tuple[PathEntry, ...]:
  entries: list[PathEntry] = []
  seen_paths: set[str] = set()
  for raw_path, raw_reason in raw_entries:
    path = normalize_path_spec(raw_path, field=field)
    reason = normalize_required_text(
      raw_reason,
      field=f'{field} reason',
      limit=REASON_MAX_LEN,
      multiline=False,
    )
    if path in seen_paths:
      raise ProjectError(f'Duplicate path in {field}: {path}')
    seen_paths.add(path)
    entries.append(PathEntry(path=path, reason=reason))
  if len(entries) > max_items:
    raise ProjectError(
      f'{_field_label(field)} exceeds limit of {max_items} items '
      f'(got {len(entries)})'
    )
  return tuple(entries)


def dumps_canonical_json(value: object) -> str:
  return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def encode_int_list(values: Sequence[int]) -> str:
  return dumps_canonical_json(list(values))


def decode_int_list(raw: str) -> tuple[int, ...]:
  parsed: object = json.loads(raw)
  if not isinstance(parsed, list):
    raise ProjectError(f'Expected JSON array of integers, got {raw!r}')
  out: list[int] = []
  for item in parsed:
    if not isinstance(item, int) or isinstance(item, bool):
      raise ProjectError(f'Expected integer in JSON array, got {item!r}')
    out.append(item)
  return tuple(out)


def encode_str_list(values: Sequence[str]) -> str:
  return dumps_canonical_json(list(values))


def decode_str_list(raw: str) -> tuple[str, ...]:
  parsed: object = json.loads(raw)
  if not isinstance(parsed, list):
    raise ProjectError(f'Expected JSON array of strings, got {raw!r}')
  out: list[str] = []
  for item in parsed:
    if not isinstance(item, str):
      raise ProjectError(f'Expected string in JSON array, got {item!r}')
    out.append(item)
  return tuple(out)


def encode_path_entries(entries: Sequence[PathEntry]) -> str:
  return dumps_canonical_json(
    [[entry.path, entry.reason] for entry in entries]
  )


def decode_path_entries(raw: str) -> tuple[PathEntry, ...]:
  parsed: object = json.loads(raw)
  if not isinstance(parsed, list):
    raise ProjectError(f'Expected JSON array of path entries, got {raw!r}')
  out: list[PathEntry] = []
  for item in parsed:
    if (
      not isinstance(item, list)
      or len(item) != 2
      or not isinstance(item[0], str)
      or not isinstance(item[1], str)
    ):
      raise ProjectError(
        f'Expected [path, reason] entry in JSON array, got {item!r}'
      )
    out.append(PathEntry(path=item[0], reason=item[1]))
  return tuple(out)
