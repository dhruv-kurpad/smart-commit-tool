"""CLI entry point for smart-commit."""

from __future__ import annotations

import argparse
import sys

from smart_commit.config import ConfigError, VALID_STYLES, load_settings
from smart_commit.git_utils import (
    GitError,
    commit,
    get_staged_diff,
    get_working_diff,
    require_git_repo,
    stage_all,
)
from smart_commit.llm import LLMError, summarize_diff


def build_parser(default_style: str = "imperative") -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smart-commit",
        description=(
            "Summarize git changes with an LLM and commit with the generated message."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Generate and print the commit message without staging or committing. "
            "Uses current staged + unstaged diffs (tracked files)."
        ),
    )
    parser.add_argument(
        "--staged-only",
        action="store_true",
        help="Do not auto-stage; only use already-staged changes (git diff --cached).",
    )
    parser.add_argument(
        "--style",
        choices=sorted(VALID_STYLES),
        default=None,
        help=f"Commit message style (default from config: {default_style}).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    parser = build_parser(default_style=settings.style)
    args = parser.parse_args(argv)
    style = args.style or settings.style

    try:
        require_git_repo()

        if args.dry_run:
            diff = get_staged_diff() if args.staged_only else get_working_diff()
            if not diff.strip():
                print("Nothing to commit.")
                return 0
            message = summarize_diff(diff, style=style, settings=settings)
            print(f"[dry-run] {message}")
            return 0

        if not args.staged_only:
            stage_all()

        diff = get_staged_diff()
        if not diff.strip():
            print("Nothing to commit.")
            return 0

        message = summarize_diff(diff, style=style, settings=settings)
        sha = commit(message)
        if sha:
            print(f"Committed {sha}: {message}")
        else:
            print(f"Committed: {message}")
        return 0
    except (GitError, LLMError, ConfigError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
