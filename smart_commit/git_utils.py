"""Git helpers for smart-commit."""

from __future__ import annotations

import subprocess
from typing import Optional


class GitError(RuntimeError):
    """Raised when a git command fails or the cwd is not a repo."""


def _run_git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", *args],
            capture_output=True,
            text=True,
            check=check,
        )
    except FileNotFoundError as exc:
        raise GitError("git is not installed or not on PATH") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise GitError(detail or f"git {' '.join(args)} failed") from exc


def is_git_repo() -> bool:
    result = _run_git("rev-parse", "--is-inside-work-tree", check=False)
    return result.returncode == 0 and result.stdout.strip() == "true"


def require_git_repo() -> None:
    if not is_git_repo():
        raise GitError("Not inside a git repository")


def stage_all() -> None:
    require_git_repo()
    _run_git("add", "-A")


def get_staged_diff() -> str:
    require_git_repo()
    result = _run_git("diff", "--cached")
    return result.stdout


def get_working_diff() -> str:
    """Staged + unstaged diffs for tracked files (no index mutation).

    Untracked files are not included; they only appear after auto-stage on commit.
    """
    require_git_repo()
    staged = _run_git("diff", "--cached").stdout
    unstaged = _run_git("diff").stdout
    parts = [p for p in (staged, unstaged) if p.strip()]
    return "\n".join(parts)


def commit(message: str) -> Optional[str]:
    """Create a commit with the given message. Returns the short hash if available."""
    require_git_repo()
    if not message.strip():
        raise GitError("Commit message is empty")
    _run_git("commit", "-m", message)
    result = _run_git("rev-parse", "--short", "HEAD", check=False)
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None
