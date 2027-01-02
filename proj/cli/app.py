from __future__ import annotations

import base64
import json
import sqlite3
import sys
from collections.abc import Callable, Generator, MutableMapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import cast

import click

from proj.records import (
  RECORD_SPECS,
  UNSET,
  FieldSpec,
  FilterSpec,
  LedgerStatus,
  RecordName,
  RecordSpec,
  StageStatus,
  VerbSpec,
  WorkStatus,
  create_decision,
  create_evidence,
  create_goal,
  create_log,
  create_stage,
  create_task,
  encode_path_entries,
  get_decision,
  get_evidence,
  get_goal,
  get_log,
  normalize_optional_text,
  normalize_path_entries,
  read_history,
  set_decision_status,
  set_evidence_status,
  set_goal_status,
  set_log_status,
  set_stage_status,
  set_task_status,
  update_charter,
  update_decision,
  update_evidence,
  update_goal,
  update_log,
  update_stage,
  update_task,
)
from proj.storage import (
  DEFAULT_PAGE_LIMIT,
  DETAILS_MAX_LEN,
  READING_MAX_ITEMS,
  REF_MAX_ITEMS,
  ProjectError,
  archive_project_db,
  create_project_db,
  load_task_kinds,
  open_project,
  read_task_kinds_readonly,
)
from proj.views import (
  JsonValue,
  charter_show_to_json,
  charter_to_json,
  decision_to_json,
  evidence_to_json,
  format_charter_show,
  format_decision_list,
  format_decision_show,
  format_evidence_list,
  format_evidence_show,
  format_goal_list,
  format_goal_show,
  format_handoff,
  format_history_text,
  format_log_list,
  format_log_show,
  format_mutation_text,
  format_project_list,
  format_stage_list,
  format_stage_show,
  format_task_list,
  format_task_show,
  goal_to_json,
  handoff_to_json,
  history_to_json,
  list_decisions,
  list_evidence,
  list_goals,
  list_logs,
  list_projects,
  list_stages,
  list_tasks,
  log_to_json,
  mutation_to_json,
  project_list_to_json,
  read_charter_show,
  read_handoff,
  read_stage_show,
  read_task_show,
  stage_show_to_json,
  stage_to_json,
  task_show_to_json,
  task_to_json,
)


def _root(ctx: click.Context) -> Path:
  if isinstance(ctx.obj, Path):
    return ctx.obj
  return Path(__file__).resolve().parent.parent.parent


@contextmanager
def _guard() -> Generator[None]:
  try:
    yield
  except (ProjectError, OSError, sqlite3.Error, OverflowError) as err:
    raise click.ClickException(str(err)) from err


def _emit(
  payload: Callable[[], JsonValue],
  text: Callable[[], str],
  as_json: bool,
) -> None:
  if as_json:
    click.echo(json.dumps(payload(), ensure_ascii=False))
  else:
    click.echo(text())


class DynamicKindOption(click.Option):
  """Click option displaying live task kinds from .tmp/.proj.sqlite3."""

  def get_help_record(self, ctx: click.Context) -> tuple[str, str] | None:
    record = super().get_help_record(ctx)
    if record is None:
      return None
    opts, help_text = record
    kinds = ', '.join(read_task_kinds_readonly(_root(ctx)))
    suffix = f' [{kinds}]'
    return opts, f'{help_text}{suffix}'


class SectionedGroup(click.Group):
  """Click Group organizing subcommands into named sections."""

  def __init__(
    self,
    name: str | None = None,
    commands: (
      MutableMapping[str, click.Command] | Sequence[click.Command] | None
    ) = None,
    sections: tuple[tuple[str, tuple[str, ...]], ...] = (),
    *,
    params: list[click.Parameter] | None = None,
    callback: Callable[..., object] | None = None,
    help: str | None = None,
    short_help: str | None = None,
    epilog: str | None = None,
  ) -> None:
    super().__init__(
      name=name,
      commands=commands,
      params=params,
      callback=callback,
      help=help,
      short_help=short_help,
      epilog=epilog,
    )
    self._sections = sections

  def format_commands(
    self, ctx: click.Context, formatter: click.HelpFormatter
  ) -> None:
    if not self._sections:
      super().format_commands(ctx, formatter)
      return
    seen: set[str] = set()
    for heading, names in self._sections:
      rows: list[tuple[str, str]] = []
      for name in names:
        cmd = self.get_command(ctx, name)
        if cmd is None or cmd.hidden:
          continue
        seen.add(name)
        rows.append((name, cmd.get_short_help_str(limit=formatter.width)))
      if rows:
        with formatter.section(heading):
          formatter.write_dl(rows)
    leftover = [
      (n, cmd.get_short_help_str(limit=formatter.width))
      for n in self.list_commands(ctx)
      if n not in seen
      and (cmd := self.get_command(ctx, n)) is not None
      and not cmd.hidden
    ]
    if leftover:
      with formatter.section('Other commands'):
        formatter.write_dl(leftover)


def _field_options(
  field: FieldSpec, *, for_create: bool
) -> list[click.Parameter]:
  hints: list[str] = []
  if field.limit is not None:
    hints.append(f'<={field.limit} chars')
  if field.max_items is not None:
    hints.append(f'<={field.max_items} items')
  if field.clearable and not for_create:
    hints.append('"" clears')
  suffix = f' [{", ".join(hints)}]' if hints else ''
  help_text = f'{field.help}{suffix}'
  required = field.required_on_create if for_create else False

  params: list[click.Parameter] = []
  if field.kind == 'kind':
    params.append(
      DynamicKindOption(
        [field.flag, field.name],
        required=required,
        metavar=field.metavar or 'KIND',
        help=help_text,
      )
    )
  elif field.kind == 'pair':
    params.append(
      click.Option(
        [field.flag, field.name],
        required=required,
        multiple=field.multiple,
        nargs=2,
        type=(str, str),
        metavar=field.metavar,
        help=help_text,
      )
    )
  elif field.kind == 'int':
    params.append(
      click.Option(
        [field.flag, field.name],
        required=required,
        multiple=field.multiple,
        type=int,
        metavar=field.metavar,
        help=help_text,
      )
    )
  else:
    params.append(
      click.Option(
        [field.flag, field.name],
        required=required,
        multiple=field.multiple,
        type=str,
        metavar=field.metavar,
        help=help_text,
      )
    )

  if not for_create and field.clear_flag is not None:
    params.append(
      click.Option(
        [field.clear_flag, f'clear_{field.name}'],
        is_flag=True,
        help=f'Clear all {field.name} entries.',
      )
    )
  return params


def _filter_option(flt: FilterSpec) -> click.Parameter:
  if flt.kind == 'kind':
    return DynamicKindOption(
      [flt.flag, flt.name],
      metavar=flt.metavar or 'KIND',
      help=flt.help,
    )
  if flt.kind == 'bool':
    return click.Option([flt.flag, flt.name], is_flag=True, help=flt.help)
  if flt.kind == 'choice':
    return click.Option(
      [flt.flag, flt.name],
      type=click.Choice(flt.choices),
      help=flt.help,
    )
  if flt.kind == 'int':
    return click.Option(
      [flt.flag, flt.name],
      type=int,
      default=flt.default,
      show_default=flt.default is not None,
      metavar=flt.metavar,
      help=flt.help,
    )
  return click.Option(
    [flt.flag, flt.name], type=str, metavar=flt.metavar, help=flt.help
  )


def _resolve_list_update[T](
  values: tuple[T, ...], clear: bool, flag: str, clear_flag: str
) -> tuple[T, ...] | object:
  if clear and values:
    raise ProjectError(f'Cannot pass both {flag} and {clear_flag}')
  if clear:
    return ()
  if values:
    return values
  return UNSET


def _opt_str(value: object) -> str | None:
  return value if isinstance(value, str) else None


def _opt_int(value: object) -> int | None:
  return (
    value
    if isinstance(value, int) and not isinstance(value, bool)
    else None
  )


def _req_str(value: object, name: str) -> str:
  if not isinstance(value, str):
    raise ProjectError(f'Missing required {name}')
  return value


def _req_int(value: object, name: str) -> int:
  if not isinstance(value, int) or isinstance(value, bool):
    raise ProjectError(f'Missing required {name}')
  return value


def _pair_tuple(value: object) -> tuple[tuple[str, str], ...]:
  if not isinstance(value, tuple):
    return ()
  out: list[tuple[str, str]] = []
  for item in value:
    if (
      isinstance(item, tuple)
      and len(item) == 2
      and isinstance(item[0], str)
      and isinstance(item[1], str)
    ):
      out.append((item[0], item[1]))
  return tuple(out)


def _int_tuple(value: object) -> tuple[int, ...]:
  if not isinstance(value, tuple):
    return ()
  return tuple(
    item
    for item in value
    if isinstance(item, int) and not isinstance(item, bool)
  )


def _str_tuple(value: object) -> tuple[str, ...]:
  if not isinstance(value, tuple):
    return ()
  return tuple(item for item in value if isinstance(item, str))


# --- Record verb dispatchers ---


def _dispatch_create(
  record: RecordName,
  root: Path,
  project: str,
  as_json: bool,
  kw: dict[str, object],
) -> None:
  with _guard(), open_project(root, project) as conn:
    if record == 'stage':
      res = create_stage(
        conn,
        name=_req_str(kw.get('name'), 'name'),
        details=_opt_str(kw.get('details')),
        depends_on=_int_tuple(kw.get('depends_on')),
        reading=_pair_tuple(kw.get('reading')),
        ref=_pair_tuple(kw.get('ref')),
      )
      _emit(
        lambda: mutation_to_json(
          stage_to_json(res.record),
          changed=res.changed,
          effects=res.effects,
        ),
        lambda: format_mutation_text(
          'stage',
          res.record.id,
          res.record.status,
          changed=res.changed,
          effects=res.effects,
        ),
        as_json,
      )
      return
    if record == 'task':
      kinds = load_task_kinds(root)
      res_t = create_task(
        conn,
        stage_id=_req_int(kw.get('stage'), 'stage'),
        kind=_req_str(kw.get('kind'), 'kind'),
        name=_req_str(kw.get('name'), 'name'),
        allowed_kinds=kinds,
        details=_opt_str(kw.get('details')),
        depends_on=_int_tuple(kw.get('depends_on')),
        tags=_str_tuple(kw.get('tags')),
        reading=_pair_tuple(kw.get('reading')),
        ref=_pair_tuple(kw.get('ref')),
      )
      _emit(
        lambda: mutation_to_json(
          task_to_json(res_t.record),
          changed=res_t.changed,
          effects=res_t.effects,
        ),
        lambda: format_mutation_text(
          'task',
          res_t.record.id,
          res_t.record.status,
          changed=res_t.changed,
          effects=res_t.effects,
        ),
        as_json,
      )
      return
    if record == 'goal':
      res_g = create_goal(conn, text=_req_str(kw.get('text'), 'text'))
      _emit(
        lambda: mutation_to_json(
          goal_to_json(res_g.record),
          changed=res_g.changed,
          effects=res_g.effects,
        ),
        lambda: format_mutation_text(
          'goal',
          res_g.record.id,
          res_g.record.status,
          changed=res_g.changed,
          effects=res_g.effects,
          harness_sync_project=project,
        ),
        as_json,
      )
      return
    if record == 'log':
      res_l = create_log(
        conn,
        task_id=_req_int(kw.get('task'), 'task'),
        details=_req_str(kw.get('details'), 'details'),
      )
      _emit(
        lambda: mutation_to_json(
          log_to_json(res_l.record),
          changed=res_l.changed,
          effects=res_l.effects,
        ),
        lambda: format_mutation_text(
          'log',
          res_l.record.id,
          res_l.record.status,
          changed=res_l.changed,
          effects=res_l.effects,
        ),
        as_json,
      )
      return
    if record == 'decision':
      res_d = create_decision(
        conn,
        result=_req_str(kw.get('result'), 'result'),
        rationale=_req_str(kw.get('rationale'), 'rationale'),
      )
      _emit(
        lambda: mutation_to_json(
          decision_to_json(res_d.record),
          changed=res_d.changed,
          effects=res_d.effects,
        ),
        lambda: format_mutation_text(
          'decision',
          res_d.record.id,
          res_d.record.status,
          changed=res_d.changed,
          effects=res_d.effects,
        ),
        as_json,
      )
      return
    if record == 'evidence':
      res_e = create_evidence(
        conn,
        process=_req_str(kw.get('process'), 'process'),
        result=_req_str(kw.get('result'), 'result'),
      )
      _emit(
        lambda: mutation_to_json(
          evidence_to_json(res_e.record),
          changed=res_e.changed,
          effects=res_e.effects,
        ),
        lambda: format_mutation_text(
          'evidence',
          res_e.record.id,
          res_e.record.status,
          changed=res_e.changed,
          effects=res_e.effects,
        ),
        as_json,
      )
      return


def _dispatch_show(
  record: RecordName,
  root: Path,
  project: str,
  record_id: int | None,
  as_json: bool,
) -> None:
  with _guard(), open_project(root, project, readonly=True) as conn:
    if record == 'charter':
      c_view = read_charter_show(conn, root)
      _emit(
        lambda: charter_show_to_json(c_view),
        lambda: format_charter_show(c_view),
        as_json,
      )
      return
    rid = _req_int(record_id, f'{record} id')
    if record == 'stage':
      s_view = read_stage_show(conn, root, rid)
      _emit(
        lambda: stage_show_to_json(s_view),
        lambda: format_stage_show(s_view, project),
        as_json,
      )
      return
    if record == 'task':
      t_view = read_task_show(conn, root, rid)
      _emit(
        lambda: task_show_to_json(t_view),
        lambda: format_task_show(t_view, project),
        as_json,
      )
      return
    if record == 'goal':
      goal = get_goal(conn, rid)
      _emit(
        lambda: goal_to_json(goal),
        lambda: format_goal_show(goal),
        as_json,
      )
      return
    if record == 'log':
      log = get_log(conn, rid)
      _emit(
        lambda: log_to_json(log),
        lambda: format_log_show(log),
        as_json,
      )
      return
    if record == 'decision':
      dec = get_decision(conn, rid)
      _emit(
        lambda: decision_to_json(dec),
        lambda: format_decision_show(dec),
        as_json,
      )
      return
    ev = get_evidence(conn, rid)
    _emit(
      lambda: evidence_to_json(ev),
      lambda: format_evidence_show(ev),
      as_json,
    )


def _dispatch_update(
  record: RecordName,
  root: Path,
  project: str,
  record_id: int | None,
  as_json: bool,
  kw: dict[str, object],
) -> None:
  with _guard(), open_project(root, project) as conn:
    if record == 'charter':
      details_val = kw.get('details')
      reading_u = _resolve_list_update(
        _pair_tuple(kw.get('reading')),
        bool(kw.get('clear_reading')),
        '--reading',
        '--clear-reading',
      )
      ref_u = _resolve_list_update(
        _pair_tuple(kw.get('ref')),
        bool(kw.get('clear_ref')),
        '--ref',
        '--clear-ref',
      )
      res_c = update_charter(
        conn,
        details=(
          UNSET
          if details_val is None
          else _req_str(details_val, 'details')
        ),
        reading=cast(tuple[tuple[str, str], ...], reading_u)
        if reading_u is not UNSET
        else UNSET,
        ref=cast(tuple[tuple[str, str], ...], ref_u)
        if ref_u is not UNSET
        else UNSET,
      )
      _emit(
        lambda: mutation_to_json(
          charter_to_json(res_c.record),
          changed=res_c.changed,
          effects=res_c.effects,
        ),
        lambda: format_mutation_text(
          'charter',
          1,
          None,
          changed=res_c.changed,
          effects=res_c.effects,
        ),
        as_json,
      )
      return

    rid = _req_int(record_id, f'{record} id')
    if record == 'stage':
      name_v = kw.get('name')
      details_v = kw.get('details')
      deps_u = _resolve_list_update(
        _int_tuple(kw.get('depends_on')),
        bool(kw.get('clear_depends_on')),
        '--depends-on',
        '--clear-depends-on',
      )
      reading_u = _resolve_list_update(
        _pair_tuple(kw.get('reading')),
        bool(kw.get('clear_reading')),
        '--reading',
        '--clear-reading',
      )
      ref_u = _resolve_list_update(
        _pair_tuple(kw.get('ref')),
        bool(kw.get('clear_ref')),
        '--ref',
        '--clear-ref',
      )
      res_s = update_stage(
        conn,
        rid,
        name=UNSET if name_v is None else _req_str(name_v, 'name'),
        details=(
          UNSET if details_v is None else _req_str(details_v, 'details')
        ),
        depends_on=cast(tuple[int, ...], deps_u)
        if deps_u is not UNSET
        else UNSET,
        reading=cast(tuple[tuple[str, str], ...], reading_u)
        if reading_u is not UNSET
        else UNSET,
        ref=cast(tuple[tuple[str, str], ...], ref_u)
        if ref_u is not UNSET
        else UNSET,
      )
      _emit(
        lambda: mutation_to_json(
          stage_to_json(res_s.record),
          changed=res_s.changed,
          effects=res_s.effects,
        ),
        lambda: format_mutation_text(
          'stage',
          res_s.record.id,
          res_s.record.status,
          changed=res_s.changed,
          effects=res_s.effects,
        ),
        as_json,
      )
      return

    if record == 'task':
      kinds = load_task_kinds(root)
      stage_v = kw.get('stage')
      kind_v = kw.get('kind')
      name_v = kw.get('name')
      details_v = kw.get('details')
      deps_u = _resolve_list_update(
        _int_tuple(kw.get('depends_on')),
        bool(kw.get('clear_depends_on')),
        '--depends-on',
        '--clear-depends-on',
      )
      tags_u = _resolve_list_update(
        _str_tuple(kw.get('tags')),
        bool(kw.get('clear_tags')),
        '--tag',
        '--clear-tags',
      )
      reading_u = _resolve_list_update(
        _pair_tuple(kw.get('reading')),
        bool(kw.get('clear_reading')),
        '--reading',
        '--clear-reading',
      )
      ref_u = _resolve_list_update(
        _pair_tuple(kw.get('ref')),
        bool(kw.get('clear_ref')),
        '--ref',
        '--clear-ref',
      )
      res_t = update_task(
        conn,
        rid,
        allowed_kinds=kinds,
        stage_id=UNSET if stage_v is None else _req_int(stage_v, 'stage'),
        kind=UNSET if kind_v is None else _req_str(kind_v, 'kind'),
        name=UNSET if name_v is None else _req_str(name_v, 'name'),
        details=(
          UNSET if details_v is None else _req_str(details_v, 'details')
        ),
        depends_on=cast(tuple[int, ...], deps_u)
        if deps_u is not UNSET
        else UNSET,
        tags=cast(tuple[str, ...], tags_u)
        if tags_u is not UNSET
        else UNSET,
        reading=cast(tuple[tuple[str, str], ...], reading_u)
        if reading_u is not UNSET
        else UNSET,
        ref=cast(tuple[tuple[str, str], ...], ref_u)
        if ref_u is not UNSET
        else UNSET,
      )
      _emit(
        lambda: mutation_to_json(
          task_to_json(res_t.record),
          changed=res_t.changed,
          effects=res_t.effects,
        ),
        lambda: format_mutation_text(
          'task',
          res_t.record.id,
          res_t.record.status,
          changed=res_t.changed,
          effects=res_t.effects,
        ),
        as_json,
      )
      return

    if record == 'goal':
      text_v = kw.get('text')
      res_g = update_goal(
        conn,
        rid,
        text=UNSET if text_v is None else _req_str(text_v, 'text'),
      )
      _emit(
        lambda: mutation_to_json(
          goal_to_json(res_g.record),
          changed=res_g.changed,
          effects=res_g.effects,
        ),
        lambda: format_mutation_text(
          'goal',
          res_g.record.id,
          res_g.record.status,
          changed=res_g.changed,
          effects=res_g.effects,
          harness_sync_project=project,
        ),
        as_json,
      )
      return

    if record == 'log':
      task_v = kw.get('task')
      details_v = kw.get('details')
      res_l = update_log(
        conn,
        rid,
        task_id=UNSET if task_v is None else _req_int(task_v, 'task'),
        details=(
          UNSET if details_v is None else _req_str(details_v, 'details')
        ),
      )
      _emit(
        lambda: mutation_to_json(
          log_to_json(res_l.record),
          changed=res_l.changed,
          effects=res_l.effects,
        ),
        lambda: format_mutation_text(
          'log',
          res_l.record.id,
          res_l.record.status,
          changed=res_l.changed,
          effects=res_l.effects,
        ),
        as_json,
      )
      return

    if record == 'decision':
      result_v = kw.get('result')
      rat_v = kw.get('rationale')
      res_d = update_decision(
        conn,
        rid,
        result=UNSET if result_v is None else _req_str(result_v, 'result'),
        rationale=(
          UNSET if rat_v is None else _req_str(rat_v, 'rationale')
        ),
      )
      _emit(
        lambda: mutation_to_json(
          decision_to_json(res_d.record),
          changed=res_d.changed,
          effects=res_d.effects,
        ),
        lambda: format_mutation_text(
          'decision',
          res_d.record.id,
          res_d.record.status,
          changed=res_d.changed,
          effects=res_d.effects,
        ),
        as_json,
      )
      return

    proc_v = kw.get('process')
    result_v = kw.get('result')
    res_e = update_evidence(
      conn,
      rid,
      process=UNSET if proc_v is None else _req_str(proc_v, 'process'),
      result=UNSET if result_v is None else _req_str(result_v, 'result'),
    )
    _emit(
      lambda: mutation_to_json(
        evidence_to_json(res_e.record),
        changed=res_e.changed,
        effects=res_e.effects,
      ),
      lambda: format_mutation_text(
        'evidence',
        res_e.record.id,
        res_e.record.status,
        changed=res_e.changed,
        effects=res_e.effects,
      ),
      as_json,
    )


def _dispatch_history(
  record: RecordName,
  root: Path,
  project: str,
  record_id: int | None,
  limit: int,
  as_json: bool,
) -> None:
  rid = 1 if record == 'charter' else _req_int(record_id, f'{record} id')
  with _guard(), open_project(root, project, readonly=True) as conn:
    page = read_history(conn, record, rid, limit=limit)
    _emit(
      lambda: history_to_json(page),
      lambda: format_history_text(page),
      as_json,
    )


def _dispatch_list(
  record: RecordName,
  root: Path,
  project: str,
  as_json: bool,
  kw: dict[str, object],
) -> None:
  with _guard(), open_project(root, project, readonly=True) as conn:
    if record == 'stage':
      status_s = cast(StageStatus | None, _opt_str(kw.get('status')))
      rows_s = list_stages(
        conn, status=status_s, ready_only=bool(kw.get('ready'))
      )
      _emit(
        lambda: [stage_to_json(r.stage, ready=r.ready) for r in rows_s],
        lambda: format_stage_list(rows_s),
        as_json,
      )
      return
    if record == 'task':
      status_t = cast(WorkStatus | None, _opt_str(kw.get('status')))
      rows_t = list_tasks(
        conn,
        stage_id=_opt_int(kw.get('stage')),
        status=status_t,
        kind=_opt_str(kw.get('kind')),
        tag=_opt_str(kw.get('tag')),
        ready_only=bool(kw.get('ready')),
      )
      _emit(
        lambda: [task_to_json(r.task, ready=r.ready) for r in rows_t],
        lambda: format_task_list(rows_t),
        as_json,
      )
      return
    if record == 'goal':
      status_g = cast(WorkStatus | None, _opt_str(kw.get('status')))
      goals = list_goals(conn, status=status_g)
      _emit(
        lambda: [goal_to_json(g) for g in goals],
        lambda: format_goal_list(goals),
        as_json,
      )
      return
    limit = _opt_int(kw.get('limit')) or DEFAULT_PAGE_LIMIT
    status_l = cast(LedgerStatus | None, _opt_str(kw.get('status')))
    if record == 'log':
      logs = list_logs(
        conn,
        task_id=_opt_int(kw.get('task')),
        status=status_l,
        limit=limit,
      )
      _emit(
        lambda: [log_to_json(log) for log in logs],
        lambda: format_log_list(logs),
        as_json,
      )
      return
    if record == 'decision':
      decs = list_decisions(conn, status=status_l, limit=limit)
      _emit(
        lambda: [decision_to_json(d) for d in decs],
        lambda: format_decision_list(decs),
        as_json,
      )
      return
    evs = list_evidence(conn, status=status_l, limit=limit)
    _emit(
      lambda: [evidence_to_json(e) for e in evs],
      lambda: format_evidence_list(evs),
      as_json,
    )


_VERB_TO_STATUS: dict[str, str] = {
  'queue': 'queued',
  'activate': 'active',
  'block': 'blocked',
  'complete': 'completed',
  'cancel': 'cancelled',
}


def _dispatch_verb(
  record: RecordName,
  verb: str,
  root: Path,
  project: str,
  record_id: int | None,
  as_json: bool,
  kw: dict[str, object],
) -> None:
  if verb == 'list':
    _dispatch_list(record, root, project, as_json, kw)
    return
  rid = _req_int(record_id, f'{record} id')
  if record == 'goal' and verb in ('text', 'copy'):
    with _guard(), open_project(root, project, readonly=True) as conn:
      goal = get_goal(conn, rid)
      if verb == 'text':
        click.echo(goal.text)
      else:
        encoded = base64.b64encode(goal.text.encode('utf-8')).decode(
          'ascii'
        )
        sys.stdout.write(f'\x1b]52;c;{encoded}\x07')
        sys.stdout.flush()
    return

  target = _VERB_TO_STATUS[verb]
  reason = _opt_str(kw.get('reason'))
  with _guard(), open_project(root, project) as conn:
    if record == 'stage':
      res_s = set_stage_status(conn, rid, cast(StageStatus, target))
      _emit(
        lambda: mutation_to_json(
          stage_to_json(res_s.record),
          changed=res_s.changed,
          effects=res_s.effects,
        ),
        lambda: format_mutation_text(
          'stage',
          res_s.record.id,
          res_s.record.status,
          changed=res_s.changed,
          effects=res_s.effects,
        ),
        as_json,
      )
      return
    if record == 'task':
      res_t = set_task_status(
        conn, rid, cast(WorkStatus, target), reason=reason
      )
      _emit(
        lambda: mutation_to_json(
          task_to_json(res_t.record),
          changed=res_t.changed,
          effects=res_t.effects,
        ),
        lambda: format_mutation_text(
          'task',
          res_t.record.id,
          res_t.record.status,
          changed=res_t.changed,
          effects=res_t.effects,
        ),
        as_json,
      )
      return
    if record == 'goal':
      res_g = set_goal_status(
        conn, rid, cast(WorkStatus, target), reason=reason
      )
      _emit(
        lambda: mutation_to_json(
          goal_to_json(res_g.record),
          changed=res_g.changed,
          effects=res_g.effects,
        ),
        lambda: format_mutation_text(
          'goal',
          res_g.record.id,
          res_g.record.status,
          changed=res_g.changed,
          effects=res_g.effects,
          harness_sync_project=project,
        ),
        as_json,
      )
      return
    if record == 'log':
      res_l = set_log_status(conn, rid, cast(LedgerStatus, target))
      _emit(
        lambda: mutation_to_json(
          log_to_json(res_l.record),
          changed=res_l.changed,
          effects=res_l.effects,
        ),
        lambda: format_mutation_text(
          'log',
          res_l.record.id,
          res_l.record.status,
          changed=res_l.changed,
          effects=res_l.effects,
        ),
        as_json,
      )
      return
    if record == 'decision':
      res_d = set_decision_status(conn, rid, cast(LedgerStatus, target))
      _emit(
        lambda: mutation_to_json(
          decision_to_json(res_d.record),
          changed=res_d.changed,
          effects=res_d.effects,
        ),
        lambda: format_mutation_text(
          'decision',
          res_d.record.id,
          res_d.record.status,
          changed=res_d.changed,
          effects=res_d.effects,
        ),
        as_json,
      )
      return
    res_e = set_evidence_status(conn, rid, cast(LedgerStatus, target))
    _emit(
      lambda: mutation_to_json(
        evidence_to_json(res_e.record),
        changed=res_e.changed,
        effects=res_e.effects,
      ),
      lambda: format_mutation_text(
        'evidence',
        res_e.record.id,
        res_e.record.status,
        changed=res_e.changed,
        effects=res_e.effects,
      ),
      as_json,
    )


# --- Programmatic Click command builder ---


def _build_help(
  summary: str,
  *,
  gate: str | None = None,
  effect: str | None = None,
) -> str:
  parts = [summary]
  if gate:
    parts.append(f'Requires: {gate}')
  if effect:
    parts.append(f'Side effects: {effect}')
  return '\n\n'.join(parts)


def _json_option() -> click.Option:
  return click.Option(
    ['--json', 'as_json'], is_flag=True, help='Emit JSON output.'
  )


def _build_verb_cmd(spec: RecordSpec, verb: VerbSpec) -> click.Command:
  params: list[click.Parameter] = [
    click.Argument(['project'], metavar='PROJECT')
  ]
  if verb.takes_id:
    params.append(
      click.Argument(['record_id'], metavar=spec.id_metavar, type=int)
    )
  if verb.reason_limit is not None:
    params.append(
      click.Option(
        ['--reason'],
        required=True,
        help=(
          f'Why the {spec.name} is blocked. [<={verb.reason_limit} chars]'
        ),
      )
    )
  for flt in verb.filters:
    params.append(_filter_option(flt))
  if verb.supports_json:
    params.append(_json_option())

  @click.pass_context
  def _cb(
    ctx: click.Context,
    project: str,
    record_id: int | None = None,
    as_json: bool = False,
    **kw: object,
  ) -> None:
    _dispatch_verb(
      spec.name, verb.name, _root(ctx), project, record_id, as_json, kw
    )

  return click.Command(
    name=verb.name,
    params=params,
    callback=_cb,
    help=_build_help(verb.summary, gate=verb.gate, effect=verb.effect),
    short_help=verb.summary,
    epilog=f'Docs: {verb.doc}' if verb.doc else None,
  )


def _build_record_group(spec: RecordSpec) -> click.Group:
  cmds: dict[str, click.Command] = {}

  if not spec.singleton:
    create_params: list[click.Parameter] = [
      click.Argument(['project'], metavar='PROJECT')
    ]
    for field in spec.fields:
      create_params.extend(_field_options(field, for_create=True))
    create_params.append(_json_option())

    @click.pass_context
    def _create_cb(
      ctx: click.Context,
      project: str,
      as_json: bool = False,
      **kw: object,
    ) -> None:
      _dispatch_create(spec.name, _root(ctx), project, as_json, kw)

    cmds['create'] = click.Command(
      name='create',
      params=create_params,
      callback=_create_cb,
      help=_build_help(
        f'Create a {spec.name}.', effect=spec.create_effect
      ),
      short_help=f'Create a {spec.name}.',
      epilog=f'Docs: {spec.doc}',
    )

  show_params: list[click.Parameter] = [
    click.Argument(['project'], metavar='PROJECT')
  ]
  if not spec.singleton:
    show_params.append(
      click.Argument(['record_id'], metavar=spec.id_metavar, type=int)
    )
  show_params.append(_json_option())

  @click.pass_context
  def _show_cb(
    ctx: click.Context,
    project: str,
    record_id: int | None = None,
    as_json: bool = False,
  ) -> None:
    _dispatch_show(spec.name, _root(ctx), project, record_id, as_json)

  cmds['show'] = click.Command(
    name='show',
    params=show_params,
    callback=_show_cb,
    help=f'Show a {spec.name} in full.',
    short_help=f'Show a {spec.name} in full.',
    epilog='Docs: proj/views/README.md',
  )

  update_params: list[click.Parameter] = [
    click.Argument(['project'], metavar='PROJECT')
  ]
  if not spec.singleton:
    update_params.append(
      click.Argument(['record_id'], metavar=spec.id_metavar, type=int)
    )
  for field in spec.fields:
    update_params.extend(_field_options(field, for_create=False))
  update_params.append(_json_option())

  @click.pass_context
  def _update_cb(
    ctx: click.Context,
    project: str,
    record_id: int | None = None,
    as_json: bool = False,
    **kw: object,
  ) -> None:
    _dispatch_update(
      spec.name, _root(ctx), project, record_id, as_json, kw
    )

  cmds['update'] = click.Command(
    name='update',
    params=update_params,
    callback=_update_cb,
    help=_build_help(
      f'Update fields on a {spec.name} (no-op if unchanged).',
      effect=spec.update_effect,
    ),
    short_help=f'Update fields on a {spec.name}.',
    epilog=f'Docs: {spec.doc}',
  )

  hist_params: list[click.Parameter] = [
    click.Argument(['project'], metavar='PROJECT')
  ]
  if not spec.singleton:
    hist_params.append(
      click.Argument(['record_id'], metavar=spec.id_metavar, type=int)
    )
  hist_params.extend(
    [
      click.Option(
        ['--limit'],
        type=int,
        default=DEFAULT_PAGE_LIMIT,
        show_default=True,
        metavar='N',
        help='Maximum audit rows to show.',
      ),
      _json_option(),
    ]
  )

  @click.pass_context
  def _history_cb(
    ctx: click.Context,
    project: str,
    record_id: int | None = None,
    limit: int = DEFAULT_PAGE_LIMIT,
    as_json: bool = False,
  ) -> None:
    _dispatch_history(
      spec.name, _root(ctx), project, record_id, limit, as_json
    )

  cmds['history'] = click.Command(
    name='history',
    params=hist_params,
    callback=_history_cb,
    help=f'Show backward-delta audit history for a {spec.name}.',
    short_help=f'Show audit history for a {spec.name}.',
    epilog='Docs: proj/storage/README.md',
  )

  for verb in spec.verbs:
    cmds[verb.name] = _build_verb_cmd(spec, verb)

  help_parts = [spec.summary]
  if spec.statuses:
    help_parts.append(f'Statuses: {", ".join(spec.statuses)}.')
  if spec.invariants:
    help_parts.append(spec.invariants)
  return click.Group(
    name=spec.name,
    commands=cmds,
    help='\n\n'.join(help_parts),
    short_help=spec.summary,
    epilog=f'Docs: {spec.doc}',
  )


# --- Project-level commands ---


@click.pass_context
def _list_cmd(ctx: click.Context, as_json: bool = False) -> None:
  with _guard():
    items = list_projects(_root(ctx))
    _emit(
      lambda: project_list_to_json(items),
      lambda: format_project_list(items),
      as_json,
    )


@click.pass_context
def _create_cmd(
  ctx: click.Context,
  name: str,
  details: str | None = None,
  reading: tuple[tuple[str, str], ...] = (),
  ref: tuple[tuple[str, str], ...] = (),
  replace: bool = False,
  as_json: bool = False,
) -> None:
  with _guard():
    clean_details = normalize_optional_text(
      details, field='details', limit=DETAILS_MAX_LEN, multiline=True
    )
    clean_reading = normalize_path_entries(
      reading, field='reading', max_items=READING_MAX_ITEMS
    )
    clean_ref = normalize_path_entries(
      ref, field='ref', max_items=REF_MAX_ITEMS
    )
    res = create_project_db(
      _root(ctx),
      name=name,
      details=clean_details,
      reading_json=encode_path_entries(clean_reading),
      ref_json=encode_path_entries(clean_ref),
      replace=replace,
    )

    def _text() -> str:
      lines = [f'Created {name}: {res.path}']
      if res.archive_path is not None:
        extra = f' (+ {res.archive_dir})' if res.archive_dir else ''
        lines.append(
          f'Archived previous {name}: {res.archive_path}{extra}'
        )
      return '\n'.join(lines)

    _emit(
      lambda: {
        'name': name,
        'path': str(res.path),
        'archive_path': (
          str(res.archive_path) if res.archive_path is not None else None
        ),
        'archive_dir': (
          str(res.archive_dir) if res.archive_dir is not None else None
        ),
      },
      _text,
      as_json,
    )


@click.pass_context
def _handoff_cmd(
  ctx: click.Context, project: str, as_json: bool = False
) -> None:
  root = _root(ctx)
  with _guard(), open_project(root, project, readonly=True) as conn:
    view = read_handoff(conn, root, project)
    _emit(
      lambda: handoff_to_json(view),
      lambda: format_handoff(view),
      as_json,
    )


@click.pass_context
def _archive_cmd(
  ctx: click.Context, project: str, as_json: bool = False
) -> None:
  with _guard():
    res = archive_project_db(_root(ctx), project)

    def _text() -> str:
      extra = f' (+ {res.archive_dir})' if res.archive_dir else ''
      return f'Archived {project}: {res.archive_path}{extra}'

    _emit(
      lambda: {
        'name': project,
        'archive_path': str(res.archive_path),
        'archive_dir': (
          str(res.archive_dir) if res.archive_dir is not None else None
        ),
      },
      _text,
      as_json,
    )


@click.pass_context
def _root_callback(ctx: click.Context, root: Path | None = None) -> None:
  if root is not None:
    ctx.obj = root


def build_project_group() -> SectionedGroup:
  commands: dict[str, click.Command] = {
    'list': click.Command(
      name='list',
      params=[_json_option()],
      callback=_list_cmd,
      help='List unarchived projects under .tmp/.',
      short_help='List unarchived projects.',
      epilog='Docs: proj/storage/README.md',
    ),
    'create': click.Command(
      name='create',
      params=[
        click.Argument(['name'], metavar='NAME'),
        click.Option(
          ['--details'],
          help=f'Optional charter details. [<={DETAILS_MAX_LEN} chars]',
        ),
        click.Option(
          ['--reading'],
          multiple=True,
          nargs=2,
          type=(str, str),
          metavar='PATH REASON',
          help=(
            'Attach charter required reading (repeatable). '
            f'[<={READING_MAX_ITEMS} items]'
          ),
        ),
        click.Option(
          ['--ref'],
          multiple=True,
          nargs=2,
          type=(str, str),
          metavar='PATH REASON',
          help=(
            'Attach charter reference file (repeatable). '
            f'[<={REF_MAX_ITEMS} items]'
          ),
        ),
        click.Option(
          ['--replace'],
          is_flag=True,
          help='Archive any existing project with the same name first.',
        ),
        _json_option(),
      ],
      callback=_create_cmd,
      help=_build_help(
        'Create a project database under .tmp/.',
        effect='--replace archives any existing project first.',
      ),
      short_help='Create a project database.',
      epilog='Docs: proj/storage/README.md',
    ),
    'handoff': click.Command(
      name='handoff',
      params=[
        click.Argument(['project'], metavar='PROJECT'),
        _json_option(),
      ],
      callback=_handoff_cmd,
      help='Show lossless session handoff for resuming work.',
      short_help='Show lossless session handoff.',
      epilog='Docs: proj/views/README.md',
    ),
    'archive': click.Command(
      name='archive',
      params=[
        click.Argument(['project'], metavar='PROJECT'),
        _json_option(),
      ],
      callback=_archive_cmd,
      help='Archive a project database and working directory.',
      short_help='Archive a project database and directory.',
      epilog='Docs: proj/storage/README.md',
    ),
  }
  for name, spec in RECORD_SPECS.items():
    commands[name] = _build_record_group(spec)

  return SectionedGroup(
    name='proj',
    commands=commands,
    sections=(
      ('Project commands', ('list', 'create', 'handoff', 'archive')),
      ('Work records', ('charter', 'stage', 'task', 'goal')),
      ('Ledger records', ('log', 'decision', 'evidence')),
    ),
    params=[
      click.Option(
        ['--root'],
        type=click.Path(path_type=Path),
        help='Repository root directory.',
      )
    ],
    callback=_root_callback,
    help=(
      'Manage Pentagram project databases under .tmp/.\n\n'
      'All targeted commands take explicit positive integer IDs. '
      'Mutations print (unchanged) on no-op; pass --json for scripts.'
    ),
    short_help='Manage project databases under .tmp/.',
    epilog=(
      'Start with proj/workflow.md; CLI details in proj/cli/README.md.'
    ),
  )


project_group = build_project_group()
