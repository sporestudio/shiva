#!/usr/bin/env python3
"""Stop hook: catch the mistakes that lint does not see before a turn ends.

Two checks, each only when its part of the tree has uncommitted changes:

- ``backend/``: ``manage.py makemigrations --check``, so a model change never
  ends a turn without its migration;
- ``web/``: ``tsc --noEmit``, since the per-file lint hook cannot see type
  errors that a change causes in other files.

If a check fails, the hook exits 2 with the error on stderr, so Claude keeps
working and fixes it. On a turn that this hook already continued
(``stop_hook_active``) it does nothing, which prevents loops.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from hookio import JsonObject, project_dir, read_payload, run

if TYPE_CHECKING:
    from pathlib import Path

CHECK_TIMEOUT = 40
GIT_TIMEOUT = 10
MAX_REPORT_CHARS = 3000


def already_continued(payload: JsonObject) -> bool:
    """Tell whether this stop was caused by a previous run of this hook.

    Args:
        payload: The decoded hook input.

    Returns:
        True when Claude Code reports ``stop_hook_active``.
    """
    return payload.get("stop_hook_active") is True


def has_changes(root: Path, folder: str) -> bool:
    """Tell whether a folder has uncommitted changes, untracked files included.

    Args:
        root: The repository root.
        folder: The folder to look at, relative to ``root``.

    Returns:
        True when ``git status`` lists anything under ``folder``.
    """
    status = run(["git", "status", "--porcelain", "--", f"{folder}/"], root, GIT_TIMEOUT)
    return status is not None and bool(status.stdout.strip())


def missing_migrations(root: Path) -> str | None:
    """Check that every model change has its migration.

    Args:
        root: The repository root.

    Returns:
        The command output when migrations are missing, or None when they are
        complete or the check cannot run (no virtualenv yet, timeout).
    """
    python = root / "backend" / ".venv" / "bin" / "python"
    if not python.exists():
        return None
    result = run([str(python), "manage.py", "makemigrations", "--check", "--dry-run"], root / "backend", CHECK_TIMEOUT)
    if result is None or result.returncode == 0:
        return None
    return "Models changed without a migration (run `make migrations`):\n" + result.stdout + result.stderr


def type_errors(root: Path) -> str | None:
    """Type-check the web app.

    Args:
        root: The repository root.

    Returns:
        The compiler output when there are type errors, or None when there
        are none or the check cannot run (no node_modules yet, timeout).
    """
    tsc = root / "web" / "node_modules" / ".bin" / "tsc"
    if not tsc.exists():
        return None
    result = run([str(tsc), "--noEmit"], root / "web", CHECK_TIMEOUT)
    if result is None or result.returncode == 0:
        return None
    return "The web app has type errors:\n" + result.stdout + result.stderr


def main() -> int:
    """Run the checks for the parts of the tree that changed.

    Returns:
        0 when there is nothing to check or every check passes, 2 otherwise.
    """
    if already_continued(read_payload()):
        return 0
    root = project_dir()
    reports: list[str] = []
    if has_changes(root, "backend") and (report := missing_migrations(root)) is not None:
        reports.append(report)
    if has_changes(root, "web") and (report := type_errors(root)) is not None:
        reports.append(report)
    if not reports:
        return 0
    print("\n\n".join(reports).strip()[-MAX_REPORT_CHARS:], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
