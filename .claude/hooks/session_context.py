#!/usr/bin/env python3
"""SessionStart hook: print a short status of the repository and dev services.

Claude Code adds this output to the session context, so work starts knowing
the branch and its story, the uncommitted changes, whether PostgreSQL and
Redis are running, and whether the local setup has known pitfalls. Every
probe has a short timeout, and a failed probe is reported as unknown, never
as an error.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from hookio import project_dir, run

PROBE_TIMEOUT = 5
MAX_CHANGES_LISTED = 10
BRANCH_STORY = re.compile(r"^[a-z]+/(\d+)-")
SERVICES = ("postgres", "redis")


def output_of(args: list[str], root: Path) -> str | None:
    """Run a read-only probe.

    Args:
        args: The program and its arguments.
        root: The repository root, used as the working directory.

    Returns:
        The stripped stdout when the probe succeeds, or None otherwise.
    """
    result = run(args, root, PROBE_TIMEOUT)
    if result is None or result.returncode != 0:
        return None
    return result.stdout.strip()


def story_line(root: Path, branch: str) -> str:
    """Describe the story a branch works on.

    Args:
        root: The repository root.
        branch: The current branch, named ``<type>/<issue>-<slug>``.

    Returns:
        A line with the issue number, title and state, or a note that the
        branch name carries no issue number.
    """
    match = BRANCH_STORY.match(branch)
    if match is None:
        return "Story: none (the branch name has no issue number)"
    number = match.group(1)
    title = output_of(
        ["gh", "issue", "view", number, "--json", "title,state", "--jq", '"\\(.title) [\\(.state)]"'], root
    )
    return f"Story: #{number} {title or '(could not fetch the title)'}"


def changes_lines(root: Path) -> list[str]:
    """Summarize the uncommitted changes.

    Args:
        root: The repository root.

    Returns:
        Lines listing up to ``MAX_CHANGES_LISTED`` changed files, or a single
        line saying the tree is clean.
    """
    status = output_of(["git", "status", "--short"], root)
    if not status:
        return ["Working tree clean."]
    changed = status.splitlines()
    lines = [f"Uncommitted changes ({len(changed)}):"]
    lines.extend(f"  {line}" for line in changed[:MAX_CHANGES_LISTED])
    if len(changed) > MAX_CHANGES_LISTED:
        lines.append("  ...")
    return lines


def services_line(root: Path) -> str:
    """Describe the state of the Docker Compose services.

    Args:
        root: The repository root, where ``docker-compose.yml`` lives.

    Returns:
        A line with the state of PostgreSQL and Redis, or a note that Docker
        could not be queried.
    """
    raw = output_of(["docker", "compose", "ps", "--all", "--format", "json"], root)
    if raw is None:
        return "Services: unknown (Docker unavailable)"
    states: dict[str, str] = {}
    for line in raw.splitlines():
        try:
            entry: object = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            service, state = entry.get("Service"), entry.get("State")
            if isinstance(service, str) and isinstance(state, str):
                states[service] = state
    summary = ", ".join(f"{name} {states.get(name, 'not created')}" for name in SERVICES)
    return f"Services: {summary} (start them with `make services`)"


def setup_warnings(root: Path) -> list[str]:
    """Detect local setup problems that make commands fail in confusing ways.

    Args:
        root: The repository root.

    Returns:
        One warning per problem found; empty when the setup looks complete.
    """
    warnings: list[str] = []
    venv = os.environ.get("VIRTUAL_ENV")
    if venv and Path(venv).resolve() != root / "backend" / ".venv":
        warnings.append(
            f"Warning: VIRTUAL_ENV={venv} is not backend/.venv. Run Poetry as "
            "`env -u VIRTUAL_ENV poetry --project backend ...`, or tools as backend/.venv/bin/<tool>."
        )
    if not (root / ".env").is_file():
        warnings.append("Warning: .env is missing. Run `make setup` (it copies .env.example).")
    if not (root / "backend" / ".venv").is_dir():
        warnings.append("Warning: backend/.venv is missing. Run `make setup`.")
    if not (root / "web" / "node_modules").is_dir():
        warnings.append("Warning: web/node_modules is missing. Run `make setup`.")
    return warnings


def main() -> int:
    """Print the session context.

    Returns:
        Always 0: a failed probe must never block a session from starting.
    """
    root = project_dir()
    branch = output_of(["git", "branch", "--show-current"], root) or "unknown"
    lines = [f"La planta de Shiva session context. Branch: {branch}", story_line(root, branch)]
    lines.extend(changes_lines(root))
    lines.append(services_line(root))
    lines.extend(setup_warnings(root))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
