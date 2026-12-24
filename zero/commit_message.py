from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from zero.lib import Diagnostic, ZeroError

MAX_SUBJECT = 64
MAX_LINE = 72
PR_SUFFIX_RE = re.compile(r' \(#[1-9][0-9]*\)$')
SUBJECT_RE = re.compile(
  r'^(feat|fix|doc|perf|refactor|style|test|chore|ci|revert)'
  r'(\([^()\r\n]+\))?!?: \S.*$'
)


@dataclass(frozen=True, slots=True)
class HeadCommit:
  short_sha: str
  subject: str
  message: str


def read_head_commit(repo: Path) -> HeadCommit:
  try:
    proc = subprocess.run(
      [
        'git',
        '-C',
        str(repo),
        'log',
        '-1',
        '--format=%h%x00%s%x00%B',
        'HEAD',
      ],
      capture_output=True,
      text=True,
      encoding='utf-8',
      check=True,
    )
  except (
    OSError,
    subprocess.CalledProcessError,
    UnicodeDecodeError,
  ) as err:
    raise ZeroError(f'Failed to read HEAD commit: {err}') from err
  parts = proc.stdout.split('\x00', 2)
  if len(parts) != 3 or not parts[0]:
    raise ZeroError('Failed to parse HEAD commit metadata')
  return HeadCommit(short_sha=parts[0], subject=parts[1], message=parts[2])


def is_exempt_literal_line(line: str) -> bool:
  if line.startswith('$ '):
    return True
  if bool(line) and not any(c.isspace() for c in line):
    return True
  if (
    len(line) >= 2
    and line.startswith('`')
    and line.endswith('`')
    and '`' not in line[1:-1]
  ):
    return True
  if len(line) >= 2 and line[0] in ('"', "'") and line[-1] == line[0]:
    quote = line[0]
    i = 1
    end = len(line) - 1
    while i < end:
      ch = line[i]
      if ch == '\\':
        if i + 1 == end:
          return False
        i += 2
      elif ch == quote:
        return False
      else:
        i += 1
    return True
  return False


def check_commit_message(message: str) -> list[Diagnostic]:
  lines = message.splitlines()
  while lines and lines[-1] == '':
    lines.pop()
  if not lines:
    return [Diagnostic('COMMIT_EDITMSG', 'commit message is empty', 1)]

  diags: list[Diagnostic] = []
  subject = lines[0]
  base_subject = PR_SUFFIX_RE.sub('', subject, count=1)
  if not SUBJECT_RE.match(base_subject) or base_subject.endswith('.'):
    diags.append(
      Diagnostic(
        'COMMIT_EDITMSG',
        'subject must match Conventional Commit format '
        'without trailing "."',
        1,
      )
    )
  if len(base_subject) > MAX_SUBJECT:
    diags.append(
      Diagnostic(
        'COMMIT_EDITMSG',
        f'subject exceeds {MAX_SUBJECT} characters ({len(base_subject)})',
        1,
      )
    )
  if base_subject != subject and len(subject) > MAX_LINE:
    diags.append(
      Diagnostic(
        'COMMIT_EDITMSG',
        f'subject with pull-request suffix exceeds {MAX_LINE} characters '
        f'({len(subject)})',
        1,
      )
    )
  if len(lines) > 1 and lines[1] != '':
    diags.append(
      Diagnostic(
        'COMMIT_EDITMSG',
        'line 2 after commit subject must be blank',
        2,
      )
    )
  for lineno, line in enumerate(lines[2:], start=3):
    if len(line) > MAX_LINE and not is_exempt_literal_line(line):
      diags.append(
        Diagnostic(
          'COMMIT_EDITMSG',
          f'body line exceeds {MAX_LINE} characters ({len(line)})',
          lineno,
        )
      )
  return diags
