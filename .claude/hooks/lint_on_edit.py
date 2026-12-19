#!/usr/bin/env python3
"""PostToolUse hook for Edit|Write: lint the file that was just written.

Runs the pre-commit hooks that apply to that one file, so problems show up
while editing instead of at commit time. Using pre-commit keeps the checks
identical to the commit hooks and to CI.

Exit codes: 0 when the file is clean or not handled; 2 with the findings on
stderr when a check fails, which Claude Code feeds back to Claude.
"""

from __future__ import annotations

import sys
from pathlib import Path

from hookio import get_str, project_dir, read_payload, run

MAX_REPORT_CHARS = 4000
HOOK_TIMEOUT = 80  # below the timeout set in settings.json
GENERATED = ("web/src/lib/api/schema.d.ts", "web/src/lib/api/openapi.json")

# Suffix -> pre-commit hook ids, in the order they run. The hooks decide by
# their own `files` patterns whether they apply (backend vs hooks, web/...).
HOOKS_BY_SUFFIX: dict[str, tuple[str, ...]] = {
    ".py": ("ruff-check", "ruff-format", "mypy-backend", "mypy-hooks"),
    ".ts": ("prettier", "eslint"),
    ".tsx": ("prettier", "eslint"),
    ".mts": ("prettier", "eslint"),
    ".mjs": ("prettier", "eslint"),
    ".css": ("prettier",),
    ".json": ("check-json", "prettier"),
    ".md": ("markdownlint-cli2",),
    ".yml": ("check-yaml", "yamllint"),
    ".yaml": ("check-yaml", "yamllint"),
    ".toml": ("check-toml",),
}


def pre_commit(root: Path, hook_id: str, rel: str) -> str | None:
    """Run one pre-commit hook on one file.

    Args:
        root: The repository root.
        hook_id: The id of the hook in ``.pre-commit-config.yaml``.
        rel: The file path, relative to ``root``.

    Returns:
        The hook output when it fails, or None when it passes, does not apply
        to the file, or cannot run (no virtualenv yet, timeout).
    """
    exe = root / "backend" / ".venv" / "bin" / "pre-commit"
    if not exe.exists() or not (root / ".pre-commit-config.yaml").is_file():
        return None
    result = run([str(exe), "run", hook_id, "--files", rel], root, HOOK_TIMEOUT)
    if result is None or result.returncode == 0:
        return None
    return result.stdout + result.stderr


def main() -> int:
    """Lint the edited file and report failures.

    Returns:
        0 when there is nothing to report, 2 when a check failed.
    """
    payload = read_payload()
    file_path = get_str(payload, "tool_input", "file_path") or get_str(payload, "tool_response", "filePath")
    if not file_path:
        return 0
    root = project_dir()
    path = Path(file_path).resolve()
    if not path.is_file() or not path.is_relative_to(root):
        return 0  # outside the repository: scratchpad, memory, other repositories
    rel = path.relative_to(root).as_posix()
    if rel in GENERATED or "/node_modules/" in rel or "/.venv/" in rel:
        return 0

    reports = [pre_commit(root, hook, rel) for hook in HOOKS_BY_SUFFIX.get(path.suffix, ())]
    failures = [report for report in reports if report is not None]
    if not failures:
        return 0
    details = "\n".join(failures).strip()[:MAX_REPORT_CHARS]
    print(f"Lint failed for {rel}; fix it before going on:\n{details}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
