from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

RecordName = Literal[
  'charter',
  'stage',
  'task',
  'goal',
  'log',
  'decision',
  'evidence',
]

StageStatus = Literal['queued', 'active', 'completed', 'cancelled']
WorkStatus = Literal[
  'queued', 'active', 'blocked', 'completed', 'cancelled'
]
LedgerStatus = Literal['active', 'cancelled']

STAGE_STATUSES: Final[tuple[StageStatus, ...]] = (
  'queued',
  'active',
  'completed',
  'cancelled',
)
WORK_STATUSES: Final[tuple[WorkStatus, ...]] = (
  'queued',
  'active',
  'blocked',
  'completed',
  'cancelled',
)
LEDGER_STATUSES: Final[tuple[LedgerStatus, ...]] = ('active', 'cancelled')


class _UnsetType:
  """Sentinel distinguishing omitted arguments from explicit None."""


UNSET: Final[_UnsetType] = _UnsetType()


@dataclass(frozen=True, slots=True)
class PathEntry:
  path: str
  reason: str


@dataclass(frozen=True, slots=True)
class Charter:
  id: int
  details: str | None
  reading: tuple[PathEntry, ...]
  ref: tuple[PathEntry, ...]
  created_at: int
  updated_at: int


@dataclass(frozen=True, slots=True)
class Stage:
  id: int
  name: str
  details: str | None
  status: StageStatus
  depends_on: tuple[int, ...]
  reading: tuple[PathEntry, ...]
  ref: tuple[PathEntry, ...]
  created_at: int
  updated_at: int


@dataclass(frozen=True, slots=True)
class Task:
  id: int
  stage_id: int
  kind: str
  name: str
  details: str | None
  status: WorkStatus
  block_reason: str | None
  depends_on: tuple[int, ...]
  tags: tuple[str, ...]
  reading: tuple[PathEntry, ...]
  ref: tuple[PathEntry, ...]
  created_at: int
  updated_at: int


@dataclass(frozen=True, slots=True)
class Goal:
  id: int
  text: str
  status: WorkStatus
  block_reason: str | None
  created_at: int
  updated_at: int


@dataclass(frozen=True, slots=True)
class Log:
  id: int
  task_id: int
  details: str
  status: LedgerStatus
  created_at: int
  updated_at: int


@dataclass(frozen=True, slots=True)
class Decision:
  id: int
  result: str
  rationale: str
  status: LedgerStatus
  created_at: int
  updated_at: int


@dataclass(frozen=True, slots=True)
class Evidence:
  id: int
  process: str
  result: str
  status: LedgerStatus
  created_at: int
  updated_at: int


@dataclass(frozen=True, slots=True)
class Effect:
  record: RecordName
  id: int
  from_status: str
  to_status: str


@dataclass(frozen=True, slots=True)
class MutationResult[T]:
  record: T
  changed: bool
  effects: tuple[Effect, ...] = ()


AuditValue = (
  str
  | int
  | None
  | tuple[int, ...]
  | tuple[str, ...]
  | tuple[PathEntry, ...]
)


@dataclass(frozen=True, slots=True)
class AuditEntry:
  audit_id: int
  updated_at: int
  previous: Mapping[str, AuditValue]


@dataclass(frozen=True, slots=True)
class HistoryPage:
  items: tuple[AuditEntry, ...]
  has_more: bool
