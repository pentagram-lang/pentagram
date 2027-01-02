from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from proj.records.types import (
  LEDGER_STATUSES,
  STAGE_STATUSES,
  WORK_STATUSES,
  RecordName,
)
from proj.storage import (
  DEFAULT_PAGE_LIMIT,
  DEPS_MAX_ITEMS,
  DETAILS_MAX_LEN,
  GOAL_TEXT_MAX_LEN,
  LEDGER_MAX_LEN,
  NAME_MAX_LEN,
  READING_MAX_ITEMS,
  REF_MAX_ITEMS,
  TAG_MAX_LEN,
  TAGS_MAX_ITEMS,
)

FieldKind = Literal['str', 'int', 'pair', 'kind']
FilterKind = Literal['str', 'int', 'bool', 'choice', 'kind']

RECORDS_DOC = 'proj/records/README.md'
VIEWS_DOC = 'proj/views/README.md'


@dataclass(frozen=True, slots=True)
class FieldSpec:
  name: str
  flag: str
  help: str
  kind: FieldKind = 'str'
  limit: int | None = None
  max_items: int | None = None
  required_on_create: bool = False
  multiple: bool = False
  clearable: bool = False
  clear_flag: str | None = None
  metavar: str | None = None


@dataclass(frozen=True, slots=True)
class FilterSpec:
  name: str
  flag: str
  help: str
  kind: FilterKind
  choices: tuple[str, ...] = ()
  default: int | None = None
  metavar: str | None = None


@dataclass(frozen=True, slots=True)
class VerbSpec:
  name: str
  summary: str
  takes_id: bool = True
  gate: str | None = None
  effect: str | None = None
  doc: str | None = None
  reason_limit: int | None = None
  filters: tuple[FilterSpec, ...] = ()
  supports_json: bool = True


@dataclass(frozen=True, slots=True)
class RecordSpec:
  name: RecordName
  id_metavar: str
  summary: str
  statuses: tuple[str, ...]
  invariants: str | None
  doc: str
  fields: tuple[FieldSpec, ...]
  verbs: tuple[VerbSpec, ...]
  singleton: bool = False
  create_effect: str | None = None
  update_effect: str | None = None


def _details_field() -> FieldSpec:
  return FieldSpec(
    name='details',
    flag='--details',
    help='Optional multiline prose details.',
    limit=DETAILS_MAX_LEN,
    clearable=True,
  )


def _reading_ref_fields() -> tuple[FieldSpec, ...]:
  return (
    FieldSpec(
      name='reading',
      flag='--reading',
      help='Attach required reading path and reason (repeatable).',
      kind='pair',
      max_items=READING_MAX_ITEMS,
      multiple=True,
      clear_flag='--clear-reading',
      metavar='PATH REASON',
    ),
    FieldSpec(
      name='ref',
      flag='--ref',
      help='Attach reference path and reason (repeatable).',
      kind='pair',
      max_items=REF_MAX_ITEMS,
      multiple=True,
      clear_flag='--clear-ref',
      metavar='PATH REASON',
    ),
  )


def _ledger_list_filters() -> tuple[FilterSpec, ...]:
  return (
    FilterSpec(
      name='status',
      flag='--status',
      help='Filter by status.',
      kind='choice',
      choices=LEDGER_STATUSES,
    ),
    FilterSpec(
      name='limit',
      flag='--limit',
      help='Maximum rows to show.',
      kind='int',
      default=DEFAULT_PAGE_LIMIT,
      metavar='N',
    ),
  )


RECORD_SPECS: Mapping[RecordName, RecordSpec] = {
  'charter': RecordSpec(
    name='charter',
    id_metavar='',
    summary='Inspect and update the project charter.',
    statuses=(),
    invariants='Statusless singleton record.',
    doc=RECORDS_DOC,
    singleton=True,
    fields=(_details_field(), *_reading_ref_fields()),
    verbs=(),
  ),
  'stage': RecordSpec(
    name='stage',
    id_metavar='STAGE_ID',
    summary='Manage project stages.',
    statuses=('queued', 'active (max 1)', 'completed', 'cancelled'),
    invariants=(
      'Completed or cancelled stage requires zero open tasks; active or '
      'completed stage requires completed transitive dependencies.'
    ),
    doc=RECORDS_DOC,
    fields=(
      FieldSpec(
        name='name',
        flag='--name',
        help='Short single-line stage name.',
        limit=NAME_MAX_LEN,
        required_on_create=True,
      ),
      _details_field(),
      FieldSpec(
        name='depends_on',
        flag='--depends-on',
        help='Prerequisite stage ID (repeatable).',
        kind='int',
        max_items=DEPS_MAX_ITEMS,
        multiple=True,
        clear_flag='--clear-depends-on',
        metavar='STAGE_ID',
      ),
      *_reading_ref_fields(),
    ),
    verbs=(
      VerbSpec(
        name='list',
        summary='List stages in topological order.',
        takes_id=False,
        doc=VIEWS_DOC,
        filters=(
          FilterSpec(
            name='status',
            flag='--status',
            help='Filter by status.',
            kind='choice',
            choices=STAGE_STATUSES,
          ),
          FilterSpec(
            name='ready',
            flag='--ready',
            help=(
              'Show only ready stages (active and gate-satisfied queued).'
            ),
            kind='bool',
          ),
        ),
      ),
      VerbSpec(
        name='queue',
        summary='Move a stage to queued.',
        gate='No active or completed downstream stage may depend on it.',
        effect='Displaces any active task in this stage to queued.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='activate',
        summary='Make a stage active.',
        gate=(
          'All transitive stage dependencies must be completed; no active '
          'or completed downstream stage may depend on a completed stage.'
        ),
        effect=(
          'Displaces any other active stage and its active task to queued.'
        ),
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='complete',
        summary='Mark a stage completed.',
        gate=(
          'Zero queued, active, or blocked tasks in the stage; all '
          'transitive stage dependencies must be completed.'
        ),
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='cancel',
        summary='Mark a stage cancelled.',
        gate=(
          'Zero queued, active, or blocked tasks in the stage; no active '
          'or completed downstream stage may depend on a completed stage.'
        ),
        doc=RECORDS_DOC,
      ),
    ),
  ),
  'task': RecordSpec(
    name='task',
    id_metavar='TASK_ID',
    summary='Manage project tasks.',
    statuses=(
      'queued',
      'active (max 1)',
      'blocked',
      'completed',
      'cancelled',
    ),
    invariants=(
      'Active task requires active stage; active or completed task '
      'requires completed transitive dependencies.'
    ),
    doc=RECORDS_DOC,
    create_effect=(
      'Reverts a completed or cancelled owning stage to queued.'
    ),
    update_effect=(
      'Moving an open task into a completed or cancelled stage reverts '
      'that stage to queued; moving an active task activates its new '
      'stage and displaces the previous active stage.'
    ),
    fields=(
      FieldSpec(
        name='stage',
        flag='--stage',
        help='Owning stage ID.',
        kind='int',
        required_on_create=True,
        metavar='STAGE_ID',
      ),
      FieldSpec(
        name='kind',
        flag='--kind',
        help='Task kind from .tmp/.proj.sqlite3.',
        kind='kind',
        required_on_create=True,
      ),
      FieldSpec(
        name='name',
        flag='--name',
        help='Short single-line task name.',
        limit=NAME_MAX_LEN,
        required_on_create=True,
      ),
      _details_field(),
      FieldSpec(
        name='depends_on',
        flag='--depends-on',
        help='Prerequisite task ID (repeatable).',
        kind='int',
        max_items=DEPS_MAX_ITEMS,
        multiple=True,
        clear_flag='--clear-depends-on',
        metavar='TASK_ID',
      ),
      FieldSpec(
        name='tags',
        flag='--tag',
        help='Single-line tag on the task (repeatable).',
        limit=TAG_MAX_LEN,
        max_items=TAGS_MAX_ITEMS,
        multiple=True,
        clear_flag='--clear-tags',
      ),
      *_reading_ref_fields(),
    ),
    verbs=(
      VerbSpec(
        name='list',
        summary='List tasks in topological order.',
        takes_id=False,
        doc=VIEWS_DOC,
        filters=(
          FilterSpec(
            name='stage',
            flag='--stage',
            help='Filter by stage ID.',
            kind='int',
            metavar='STAGE_ID',
          ),
          FilterSpec(
            name='status',
            flag='--status',
            help='Filter by status.',
            kind='choice',
            choices=WORK_STATUSES,
          ),
          FilterSpec(
            name='kind',
            flag='--kind',
            help='Filter by task kind.',
            kind='kind',
          ),
          FilterSpec(
            name='tag',
            flag='--tag',
            help='Filter by tag.',
            kind='str',
          ),
          FilterSpec(
            name='ready',
            flag='--ready',
            help=(
              'Show only ready tasks (active and gate-satisfied queued).'
            ),
            kind='bool',
          ),
        ),
      ),
      VerbSpec(
        name='queue',
        summary='Move a task to queued.',
        gate='No active or completed downstream task may depend on it.',
        effect='Reverts a completed or cancelled owning stage to queued.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='activate',
        summary='Make a task active.',
        gate=(
          'All transitive task and stage dependencies must be completed.'
        ),
        effect=(
          'Forces the owning stage active; displaces any other active '
          'stage and active task to queued.'
        ),
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='block',
        summary='Mark a task blocked (repeatable to edit reason).',
        gate='No active or completed downstream task may depend on it.',
        effect='Reverts a completed or cancelled owning stage to queued.',
        doc=RECORDS_DOC,
        reason_limit=LEDGER_MAX_LEN,
      ),
      VerbSpec(
        name='complete',
        summary='Mark a task completed.',
        gate='All transitive task dependencies must be completed.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='cancel',
        summary='Mark a task cancelled.',
        gate='No active or completed downstream task may depend on it.',
        doc=RECORDS_DOC,
      ),
    ),
  ),
  'goal': RecordSpec(
    name='goal',
    id_metavar='GOAL_ID',
    summary='Manage harness goals.',
    statuses=(
      'queued',
      'active (max 1)',
      'blocked',
      'completed',
      'cancelled',
    ),
    invariants=(
      'Decoupled from stages and tasks; goal create starts queued and '
      'every single-goal command requires an explicit ID.'
    ),
    doc=RECORDS_DOC,
    fields=(
      FieldSpec(
        name='text',
        flag='--text',
        help='Verbatim self-contained goal text.',
        limit=GOAL_TEXT_MAX_LEN,
        required_on_create=True,
      ),
    ),
    verbs=(
      VerbSpec(
        name='list',
        summary='List goals ordered by ID.',
        takes_id=False,
        doc=VIEWS_DOC,
        filters=(
          FilterSpec(
            name='status',
            flag='--status',
            help='Filter by status.',
            kind='choice',
            choices=WORK_STATUSES,
          ),
        ),
      ),
      VerbSpec(
        name='queue',
        summary='Move a goal to queued.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='activate',
        summary='Make a goal active.',
        effect='Displaces any other active goal to queued.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='block',
        summary='Mark a goal blocked (repeatable to edit reason).',
        doc=RECORDS_DOC,
        reason_limit=LEDGER_MAX_LEN,
      ),
      VerbSpec(
        name='complete',
        summary='Mark a goal completed.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='cancel',
        summary='Mark a goal cancelled.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='text',
        summary='Print verbatim goal text to stdout.',
        doc=VIEWS_DOC,
        supports_json=False,
      ),
      VerbSpec(
        name='copy',
        summary='Write verbatim goal text via OSC 52 to stdout.',
        doc=VIEWS_DOC,
        supports_json=False,
      ),
    ),
  ),
  'log': RecordSpec(
    name='log',
    id_metavar='LOG_ID',
    summary='Record and inspect task work logs.',
    statuses=LEDGER_STATUSES,
    invariants='Every log belongs to an existing task ID.',
    doc=RECORDS_DOC,
    fields=(
      FieldSpec(
        name='task',
        flag='--task',
        help='Explicit task ID.',
        kind='int',
        required_on_create=True,
        metavar='TASK_ID',
      ),
      FieldSpec(
        name='details',
        flag='--details',
        help='Work log entry text.',
        limit=LEDGER_MAX_LEN,
        required_on_create=True,
      ),
    ),
    verbs=(
      VerbSpec(
        name='list',
        summary='List work logs newest first.',
        takes_id=False,
        doc=VIEWS_DOC,
        filters=(
          FilterSpec(
            name='task',
            flag='--task',
            help='Filter by task ID.',
            kind='int',
            metavar='TASK_ID',
          ),
          *_ledger_list_filters(),
        ),
      ),
      VerbSpec(
        name='activate',
        summary='Mark a cancelled log active.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='cancel',
        summary='Mark a log cancelled.',
        doc=RECORDS_DOC,
      ),
    ),
  ),
  'decision': RecordSpec(
    name='decision',
    id_metavar='DECISION_ID',
    summary='Record and inspect project decisions.',
    statuses=LEDGER_STATUSES,
    invariants=None,
    doc=RECORDS_DOC,
    fields=(
      FieldSpec(
        name='result',
        flag='--result',
        help='What was decided.',
        limit=LEDGER_MAX_LEN,
        required_on_create=True,
      ),
      FieldSpec(
        name='rationale',
        flag='--rationale',
        help='Why it was decided.',
        limit=LEDGER_MAX_LEN,
        required_on_create=True,
      ),
    ),
    verbs=(
      VerbSpec(
        name='list',
        summary='List decisions newest first.',
        takes_id=False,
        doc=VIEWS_DOC,
        filters=_ledger_list_filters(),
      ),
      VerbSpec(
        name='activate',
        summary='Mark a cancelled decision active.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='cancel',
        summary='Mark a decision cancelled.',
        doc=RECORDS_DOC,
      ),
    ),
  ),
  'evidence': RecordSpec(
    name='evidence',
    id_metavar='EVIDENCE_ID',
    summary='Record and inspect project evidence.',
    statuses=LEDGER_STATUSES,
    invariants=None,
    doc=RECORDS_DOC,
    fields=(
      FieldSpec(
        name='process',
        flag='--process',
        help='How the result was checked or observed.',
        limit=LEDGER_MAX_LEN,
        required_on_create=True,
      ),
      FieldSpec(
        name='result',
        flag='--result',
        help='What the check established.',
        limit=LEDGER_MAX_LEN,
        required_on_create=True,
      ),
    ),
    verbs=(
      VerbSpec(
        name='list',
        summary='List evidence newest first.',
        takes_id=False,
        doc=VIEWS_DOC,
        filters=_ledger_list_filters(),
      ),
      VerbSpec(
        name='activate',
        summary='Mark cancelled evidence active.',
        doc=RECORDS_DOC,
      ),
      VerbSpec(
        name='cancel',
        summary='Mark evidence cancelled.',
        doc=RECORDS_DOC,
      ),
    ),
  ),
}
