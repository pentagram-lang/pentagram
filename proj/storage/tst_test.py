from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from proj.storage.tst import ram_temp_base, ram_tempdir


def test_ram_temp_base_uses_shm_when_writable() -> None:
  shm = Path('/dev/shm')
  expected = (
    shm
    if shm.is_dir() and os.access(shm, os.W_OK | os.X_OK)
    else Path(tempfile.gettempdir())
  )
  assert ram_temp_base() == expected


def test_ram_temp_base_falls_back_when_shm_missing(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  real_is_dir = Path.is_dir

  def fake_is_dir(self: Path) -> bool:
    return False if self == Path('/dev/shm') else real_is_dir(self)

  monkeypatch.setattr(Path, 'is_dir', fake_is_dir)
  assert ram_temp_base() == Path(tempfile.gettempdir())


def test_ram_temp_base_falls_back_when_shm_unwritable(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  real_access = os.access

  def fake_access(
    path: int | str | bytes | os.PathLike[str], mode: int
  ) -> bool:
    return False if path == Path('/dev/shm') else real_access(path, mode)

  monkeypatch.setattr(os, 'access', fake_access)
  assert ram_temp_base() == Path(tempfile.gettempdir())


def test_ram_tempdir_creates_and_cleans_up() -> None:
  with ram_tempdir(prefix='proj-tst-check-') as root:
    assert (root.is_dir(), root.parent) == (True, ram_temp_base())
    (root / 'item.txt').write_text('ok', encoding='utf-8')
  assert not root.exists()
