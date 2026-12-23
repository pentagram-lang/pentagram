from __future__ import annotations

import socket
import sys
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import pytest

from zero.lib import ZeroError
from zero.tst import init_git_repo, ram_tempdir, scrub_git_environ
from zero.watch import (
  _MAX_DRAIN_PDUS,
  PywatchmanSession,
  SubprocessShellWatcher,
  WatchEvent,
  WatchmanError,
  WatchPlan,
  plan_watch_iteration,
  run_watch,
)


class _FakeSession:
  def __init__(
    self,
    events: Sequence[WatchEvent | BaseException],
    *,
    on_next: Callable[[int], None] | None = None,
  ) -> None:
    self._events: Iterator[WatchEvent | BaseException] = iter(events)
    self._on_next = on_next
    self._step = 0
    self.closed = False

  def next_batch(self, timeout: float = 0.25) -> WatchEvent:
    del timeout
    if self._on_next is not None:
      self._on_next(self._step)
    self._step += 1
    try:
      event = next(self._events)
    except StopIteration as err:
      raise KeyboardInterrupt from err
    if isinstance(event, BaseException):
      raise event
    return event

  def close(self) -> None:
    self.closed = True


class _FakeShell:
  def __init__(self, polls: Sequence[int | None] = ()) -> None:
    self._polls: Iterator[int | None] = iter(polls)
    self.stopped = False
    self.stop_calls = 0

  def poll(self) -> int | None:
    return next(self._polls, None)

  def stop(self) -> None:
    self.stopped = True
    self.stop_calls += 1


@pytest.fixture
def shm_dir() -> Iterator[Path]:
  with ram_tempdir(prefix='zero-watch-dir-') as root:
    yield root


@pytest.fixture
def shm_git_repo(monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
  with ram_tempdir(prefix='zero-watch-test-') as root:
    home = root / 'home'
    home.mkdir()
    repo = root / 'repo'
    env = scrub_git_environ(monkeypatch, home)
    init_git_repo(repo, env=env)
    (repo / 'devenv.nix').write_text('{}\n', encoding='utf-8')
    yield repo


def test_plan_watch_iteration_ignored_and_empty() -> None:
  plan = plan_watch_iteration(
    [
      '',
      '.',
      './',
      '.devenv/state.nix',
      '.git/HEAD',
      '.jj/working_copy/tree_state',
      '.tmp/notes.md',
      '.nix-cache/a.nix',
      '.pytest_cache/x.py',
      '.ruff_cache/x.py',
      '__pycache__/x.py',
      'buck-out/v2/boot_shell.rs',
      '.buck-cache/cas/a.rs',
      '.buckconfig.local',
      '.buckd/state.bzl',
      'result/bin/x.py',
      'README.txt',
    ],
    nix_paths=['devenv.nix'],
    python_exe='py3',
  )
  assert plan == WatchPlan(
    steps=(), rust_changed=False, penta_changed=False
  )


_BUCK_FMT_CMD = ('buck2', 'bxl', '-m', 'debug', 'buck//format.bxl:check')
_BUCK_LINT_CMD = ('buck2', 'bxl', '-m', 'debug', 'buck//clippy.bxl:check')
_BTEST_CMD = ('buck2', 'test', '-m', 'debug', '//boot/...')
_BOOT_SHELL_BUILD_CMD = (
  'buck2',
  'build',
  '-m',
  'debug',
  '//boot/shell:boot_shell',
)


def test_plan_watch_iteration_python_scopes() -> None:
  plain = plan_watch_iteration(
    ['scripts/helper.py'],
    nix_paths=[],
    python_exe='py3',
    python_prefix='/py',
  )
  assert plain == WatchPlan(
    steps=(
      ('py-fmt', ('ruff', 'format', '--check')),
      ('py-lint', ('ruff', 'check')),
      ('type', ('ty', 'check', '--python', '/py', '--error-on-warning')),
    ),
    rust_changed=False,
    penta_changed=False,
  )

  zero_only = plan_watch_iteration(
    ['./zero/watch.py'],
    nix_paths=[],
    python_exe='py3',
    python_prefix='/py',
  )
  assert zero_only == WatchPlan(
    steps=(
      ('py-fmt', ('ruff', 'format', '--check')),
      ('py-lint', ('ruff', 'check')),
      ('type', ('ty', 'check', '--python', '/py', '--error-on-warning')),
      ('ztest', ('pytest', 'zero')),
    ),
    rust_changed=False,
    penta_changed=False,
  )

  both = plan_watch_iteration(
    ['proj/ops.py', 'zero/cli.py'],
    nix_paths=[],
    python_exe='py3',
    python_prefix='/py',
  )
  assert both == WatchPlan(
    steps=(
      ('py-fmt', ('ruff', 'format', '--check')),
      ('py-lint', ('ruff', 'check')),
      ('type', ('ty', 'check', '--python', '/py', '--error-on-warning')),
      ('ztest', ('pytest', 'zero')),
      ('ptest', ('pytest', 'proj')),
    ),
    rust_changed=False,
    penta_changed=False,
  )


def test_plan_watch_iteration_docs_nix_rust_and_penta() -> None:
  docs = plan_watch_iteration(
    ['a.json', 'pyproject.toml', 'README.md'],
    nix_paths=[],
    python_exe='py3',
  )
  assert docs == WatchPlan(
    steps=(
      ('dprint', ('dprint', 'check')),
      ('doc-lint', ('py3', '-m', 'zero', 'check', 'doc')),
    ),
    rust_changed=False,
    penta_changed=False,
  )

  nix_present = plan_watch_iteration(
    ['devenv.nix'],
    nix_paths=['devenv.nix', 'nix/zero.nix'],
    python_exe='py3',
  )
  assert nix_present == WatchPlan(
    steps=(
      (
        'nix-fmt',
        ('nixfmt', '--check', '--', 'devenv.nix', 'nix/zero.nix'),
      ),
    ),
    rust_changed=False,
    penta_changed=False,
  )

  nix_empty = plan_watch_iteration(
    ['deleted.nix'], nix_paths=[], python_exe='py3'
  )
  assert nix_empty == WatchPlan(
    steps=(), rust_changed=False, penta_changed=False
  )

  starlark_changed = plan_watch_iteration(
    ['boot/lex/BUCK', 'buck/format.bxl'],
    nix_paths=[],
    starlark_paths=(['boot/lex/BUCK'], ['buck/format.bxl']),
    python_exe='py3',
  )
  assert starlark_changed == WatchPlan(
    steps=(
      (
        'starlark-fmt',
        ('buildifier', '-mode=check', '--', 'boot/lex/BUCK'),
      ),
      (
        'starlark-bxl-fmt',
        (
          'buildifier',
          '-mode=check',
          '-type=bzl',
          '--',
          'buck/format.bxl',
        ),
      ),
      ('buck-fmt', _BUCK_FMT_CMD),
      ('buck-lint', _BUCK_LINT_CMD),
      ('btest', _BTEST_CMD),
    ),
    rust_changed=True,
    penta_changed=False,
  )

  config_and_rust = plan_watch_iteration(
    [
      '.buckconfig',
      'rustfmt.toml',
      'boot/src/main.rs',
      'core/prelude.penta',
    ],
    nix_paths=[],
    python_exe='py3',
  )
  assert config_and_rust == WatchPlan(
    steps=(
      ('dprint', ('dprint', 'check')),
      ('buck-fmt', _BUCK_FMT_CMD),
      ('buck-lint', _BUCK_LINT_CMD),
      ('btest', _BTEST_CMD),
    ),
    rust_changed=True,
    penta_changed=True,
  )


def test_run_watch_initial_build_failure_and_rust_recovery(
  shm_dir: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  session = _FakeSession(
    [
      None,
      ('.git/index',),
      ('core/unbuilt.penta',),
      ('boot/src/lib.rs',),
    ]
  )
  shells: list[_FakeShell] = []
  cmds: list[list[str]] = []
  build_calls = 0

  def fake_runner(cmd: Sequence[str], cwd: Path | None) -> int:
    nonlocal build_calls
    assert cwd == shm_dir
    cmds.append(list(cmd))
    if tuple(cmd) == _BOOT_SHELL_BUILD_CMD:
      build_calls += 1
      return 1 if build_calls == 1 else 0
    return 1 if tuple(cmd) == _BUCK_FMT_CMD else 0

  def spawn(_repo: Path) -> _FakeShell:
    s = _FakeShell()
    shells.append(s)
    return s

  rc = run_watch(
    shm_dir,
    session_factory=lambda _repo: session,
    runner=fake_runner,
    shell_spawner=spawn,
  )
  assert rc == 0
  assert session.closed is True
  assert len(shells) == 1
  assert shells[0].stopped is True
  assert cmds == [
    list(_BOOT_SHELL_BUILD_CMD),
    list(_BUCK_FMT_CMD),
    list(_BUCK_LINT_CMD),
    list(_BTEST_CMD),
    list(_BOOT_SHELL_BUILD_CMD),
  ]
  out = capsys.readouterr().out
  assert (
    '[test] boot_shell is not built; skipped .penta change '
    '(fix Rust build to restart)' in out
  )


def test_run_watch_stops_stale_shell_on_failed_rust_rebuild(
  shm_dir: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  shells: list[_FakeShell] = []
  stopped_by_step: list[bool] = []

  def observe_step(_step: int) -> None:
    stopped_by_step.append(shells[0].stopped)

  session = _FakeSession(
    [
      ('boot/src/broken.rs',),
      ('core/after_break.penta',),
      ('core/with_py.penta', 'scripts/helper.py'),
    ],
    on_next=observe_step,
  )
  cmds: list[list[str]] = []
  build_calls = 0

  def fake_runner(cmd: Sequence[str], cwd: Path | None) -> int:
    nonlocal build_calls
    assert cwd == shm_dir
    cmds.append(list(cmd))
    if tuple(cmd) == _BOOT_SHELL_BUILD_CMD:
      build_calls += 1
      return 0 if build_calls == 1 else 1
    return 0

  def spawn(_repo: Path) -> _FakeShell:
    s = _FakeShell()
    shells.append(s)
    return s

  rc = run_watch(
    shm_dir,
    session_factory=lambda _repo: session,
    runner=fake_runner,
    shell_spawner=spawn,
  )
  assert rc == 0
  assert session.closed is True
  assert len(shells) == 1
  assert stopped_by_step == [False, True, True, True]
  assert shells[0].stop_calls == 1
  assert cmds == [
    list(_BOOT_SHELL_BUILD_CMD),
    list(_BUCK_FMT_CMD),
    list(_BUCK_LINT_CMD),
    list(_BTEST_CMD),
    list(_BOOT_SHELL_BUILD_CMD),
    ['ruff', 'format', '--check'],
    ['ruff', 'check'],
    ['ty', 'check', '--python', sys.prefix, '--error-on-warning'],
  ]
  notice = (
    '[test] boot_shell is not built; skipped .penta change '
    '(fix Rust build to restart)'
  )
  assert capsys.readouterr().out.count(notice) == 2


def test_run_watch_penta_ignored_while_alive_and_restarts_without_build(
  shm_dir: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  session = _FakeSession(
    [
      ('core/ok.penta',),
      ('core/recover.penta',),
    ]
  )
  shells = [
    _FakeShell([None, None, 2]),
    _FakeShell(),
  ]
  spawn_idx = 0
  cmds: list[list[str]] = []

  def spawn(_repo: Path) -> _FakeShell:
    nonlocal spawn_idx
    s = shells[spawn_idx]
    spawn_idx += 1
    return s

  def fake_runner(cmd: Sequence[str], cwd: Path | None) -> int:
    assert cwd == shm_dir
    cmds.append(list(cmd))
    return 0

  rc = run_watch(
    shm_dir,
    session_factory=lambda _repo: session,
    runner=fake_runner,
    shell_spawner=spawn,
  )
  assert rc == 0
  assert spawn_idx == 2
  assert shells[0].stopped is False
  assert shells[1].stopped is True
  assert session.closed is True
  assert cmds == [list(_BOOT_SHELL_BUILD_CMD)]
  out = capsys.readouterr().out
  assert '[test] boot_shell watcher exited (code 2)' in out


def test_run_watch_nix_starlark_paths_and_error_containment(
  shm_git_repo: Path,
  capsys: pytest.CaptureFixture[str],
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  (shm_git_repo / 'boot' / 'lex').mkdir(parents=True)
  (shm_git_repo / 'boot' / 'lex' / 'BUCK').write_text(
    'load("@buck//:rules.bzl", "rust_library")\n', encoding='utf-8'
  )
  cmds: list[list[str]] = []

  def rec(cmd: Sequence[str], _cwd: Path | None) -> int:
    cmds.append(list(cmd))
    return 0

  session_ok = _FakeSession(
    [
      ('.tmp/ignored.nix',),
      ('devenv.nix ',),
      ('boot/lex/BUCK',),
    ]
  )
  rc_ok = run_watch(
    shm_git_repo,
    session_factory=lambda _repo: session_ok,
    runner=rec,
    shell_spawner=lambda _repo: _FakeShell(),
  )
  assert rc_ok == 0
  assert cmds == [
    list(_BOOT_SHELL_BUILD_CMD),
    ['nixfmt', '--check', '--', 'devenv.nix'],
    ['buildifier', '-mode=check', '--', 'boot/lex/BUCK'],
    list(_BUCK_FMT_CMD),
    list(_BUCK_LINT_CMD),
    list(_BTEST_CMD),
    list(_BOOT_SHELL_BUILD_CMD),
  ]

  capsys.readouterr()

  def fail_spawn(_repo: Path) -> _FakeShell:
    raise ZeroError('missing boot_shell')

  missing = shm_git_repo.parent / 'missing'
  session_err = _FakeSession([('bad.nix', 'boot/lex/BUCK')])
  rc_err = run_watch(
    missing,
    session_factory=lambda _repo: session_err,
    runner=lambda _cmd, _cwd: 0,
    shell_spawner=fail_spawn,
  )
  assert rc_err == 0
  captured = capsys.readouterr()
  assert 'Watch error: missing boot_shell' in captured.err
  assert 'Error: Failed to run fd:' in captured.err
  assert '[FAIL] nix-fmt' in captured.out
  assert '[FAIL] starlark-fmt' in captured.out
  assert '[FAIL] watch-iteration' in captured.out

  spawned: list[tuple[list[str], Path]] = []

  class _StubProc:
    def poll(self) -> int | None:
      return None

  def fake_popen(cmd: Sequence[str], *, cwd: Path) -> _StubProc:
    spawned.append((list(cmd), cwd))
    return _StubProc()

  resolved_bin = shm_git_repo / 'buck-out' / 'boot_shell'
  monkeypatch.setattr(
    'zero.watch.resolve_boot_shell_bin', lambda _repo: resolved_bin
  )
  monkeypatch.setattr('zero.watch.subprocess.Popen', fake_popen)
  watcher = SubprocessShellWatcher(shm_git_repo)
  assert watcher.poll() is None
  assert spawned == [
    ([str(resolved_bin), 'test', '--watch', 'core'], shm_git_repo)
  ]


def test_run_watch_watchman_errors(
  shm_dir: Path,
  capsys: pytest.CaptureFixture[str],
) -> None:
  def fail_connect(_repo: Path) -> _FakeSession:
    raise WatchmanError('daemon unavailable')

  rc_init = run_watch(shm_dir, session_factory=fail_connect)
  assert rc_init == 1
  assert capsys.readouterr().err == 'Watchman error: daemon unavailable\n'

  shell = _FakeShell()
  session = _FakeSession([WatchmanError('subscription cancelled')])
  rc_loop = run_watch(
    shm_dir,
    session_factory=lambda _repo: session,
    runner=lambda _cmd, _cwd: 0,
    shell_spawner=lambda _repo: shell,
  )
  assert rc_loop == 1
  assert shell.stopped is True
  assert session.closed is True
  assert (
    capsys.readouterr().err == 'Watchman error: subscription cancelled\n'
  )


class _FakeTport:
  def __init__(self, sock: socket.socket) -> None:
    self.sock = sock


class _FakeWatchClient:
  def __init__(self, sock: socket.socket, payloads: list[object]) -> None:
    self.tport = _FakeTport(sock)
    self._payloads = payloads
    self.receive_calls = 0
    self.sub_opts: dict[str, object] | None = None

  def query(self, *args: object) -> dict[str, object]:
    if args[0] == 'watch-project':
      return {'watch': '/repo'}
    if args[0] == 'clock':
      return {'clock': 'c:1:1'}
    if args[0] == 'subscribe' and isinstance(args[3], dict):
      self.sub_opts = args[3]
    return {}

  def getSubscription(self, _name: str) -> list[object]:
    batch = self._payloads
    self._payloads = []
    return batch

  def receive(self) -> None:
    self.receive_calls += 1

  def close(self) -> None:
    pass


def test_plan_watch_iteration_vendor_scoping() -> None:
  ignored = plan_watch_iteration(
    [
      'vendor/foo-1.0.0/src/lib.rs',
      'vendor/foo-1.0.0/Cargo.toml',
      'vendor/foo-1.0.0/Cargo.lock',
      'vendor/foo-1.0.0/README.md',
      'vendor/foo-1.0.0/flake.nix',
      'vendor/foo-1.0.0/tool.py',
      'vendor/foo-1.0.0/meta.json',
      './vendor/foo-1.0.0/a.md',
      'vendor\\foo-1.0.0\\b.toml',
    ],
    nix_paths=['devenv.nix'],
    python_exe='py3',
  )
  assert ignored == WatchPlan(
    steps=(), rust_changed=False, penta_changed=False
  )

  vendor_readme = plan_watch_iteration(
    ['vendor/README.md'],
    nix_paths=[],
    python_exe='py3',
  )
  assert vendor_readme == WatchPlan(
    steps=(
      ('dprint', ('dprint', 'check')),
      ('doc-lint', ('py3', '-m', 'zero', 'check', 'doc')),
    ),
    rust_changed=False,
    penta_changed=False,
  )

  vendor_dup = plan_watch_iteration(
    ['vendor/dup.toml'],
    nix_paths=[],
    python_exe='py3',
  )
  assert vendor_dup == WatchPlan(
    steps=(('dprint', ('dprint', 'check')),),
    rust_changed=False,
    penta_changed=False,
  )


def test_pywatchman_drain_bound_and_malformed_files(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  sock_a, sock_b = socket.socketpair()
  next_client: _FakeWatchClient

  def fake_client_factory(*, timeout: float) -> _FakeWatchClient:
    del timeout
    return next_client

  monkeypatch.setattr('zero.watch.pywatchman.client', fake_client_factory)
  try:
    next_client = _FakeWatchClient(sock_a, [{'files': ['a.py']}])
    session = PywatchmanSession(shm_dir)
    assert next_client.sub_opts is not None
    expr = next_client.sub_opts['expression']
    assert isinstance(expr, list)
    assert expr[0] == 'not'
    assert expr[1][0] == 'anyof'
    assert [
      'match',
      'vendor/*/**',
      'wholename',
      {'includedotfiles': True},
    ] in expr[1]
    monkeypatch.setattr(
      'zero.watch.select.select',
      lambda rlist, _w, _x, _t: (rlist, [], []),
    )
    assert session.next_batch(timeout=0.0) == ('a.py',)
    assert next_client.receive_calls == _MAX_DRAIN_PDUS

    next_client = _FakeWatchClient(sock_a, [{'files': None}, {}])
    session = PywatchmanSession(shm_dir)
    monkeypatch.setattr(
      'zero.watch.select.select',
      lambda _r, _w, _x, _t: ([], [], []),
    )
    assert session.next_batch(timeout=0.0) == ()

    next_client = _FakeWatchClient(sock_a, [{'files': 'bad'}])
    session = PywatchmanSession(shm_dir)
    with pytest.raises(
      WatchmanError,
      match=r'^Watchman subscription payload files was not a list\.$',
    ):
      session.next_batch(timeout=0.0)

    next_client = _FakeWatchClient(sock_a, [{'files': [{'name': 123}]}])
    session = PywatchmanSession(shm_dir)
    with pytest.raises(
      WatchmanError,
      match=r'^Watchman subscription payload files entry was invalid\.$',
    ):
      session.next_batch(timeout=0.0)
  finally:
    sock_a.close()
    sock_b.close()


def test_pywatchman_malformed_init_responses(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  class _StubClient:
    def __init__(
      self, watch_res: object, clock_res: object = None
    ) -> None:
      self._watch_res = watch_res
      self._clock_res: object = (
        {'clock': 'c:1:1'} if clock_res is None else clock_res
      )
      self.closed = False

    def query(self, *args: object) -> object:
      if args[0] == 'watch-project':
        return self._watch_res
      if args[0] == 'clock':
        return self._clock_res
      return {}

    def close(self) -> None:
      self.closed = True

  cases: list[tuple[_StubClient, str]] = [
    (
      _StubClient('not-a-dict'),
      r'^watch-project returned invalid response\.$',
    ),
    (
      _StubClient({'watch': '/repo'}, 'not-a-dict'),
      r'^clock returned invalid response\.$',
    ),
    (
      _StubClient({'watch': '/repo', 'relative_path': 123}),
      r'^watch-project returned invalid relative_path\.$',
    ),
  ]
  for client, pattern in cases:
    monkeypatch.setattr(
      'zero.watch.pywatchman.client',
      lambda *, timeout, _c=client: _c,
    )
    with pytest.raises(WatchmanError, match=pattern):
      PywatchmanSession(shm_dir)
    assert client.closed is True


def test_pywatchman_close_suppresses_errors(
  shm_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  import pywatchman

  class _FailCloseClient:
    def __init__(self, err: BaseException) -> None:
      self._err = err
      self.calls = 0

    def query(self, *args: object) -> dict[str, object]:
      if args[0] == 'watch-project':
        return {'watch': '/repo'}
      if args[0] == 'clock':
        return {'clock': 'c:1:1'}
      return {}

    def close(self) -> None:
      self.calls += 1
      raise self._err

  for err in (OSError('broken pipe'), pywatchman.WatchmanError('closed')):
    client = _FailCloseClient(err)
    monkeypatch.setattr(
      'zero.watch.pywatchman.client',
      lambda *, timeout, _c=client: _c,
    )
    session = PywatchmanSession(shm_dir)
    session.close()
    assert client.calls == 1
    assert session._client is None
    session.close()
    assert client.calls == 1
