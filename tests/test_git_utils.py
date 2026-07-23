"""Tests for git helpers."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from smart_commit.git_utils import (
    GitError,
    commit,
    get_staged_diff,
    is_git_repo,
    require_git_repo,
    stage_all,
)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def git_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_is_git_repo_false_outside(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert is_git_repo() is False
    with pytest.raises(GitError, match="Not inside a git repository"):
        require_git_repo()


def test_is_git_repo_true_inside(git_repo: Path) -> None:
    assert is_git_repo() is True
    require_git_repo()  # does not raise


def test_empty_staged_diff(git_repo: Path) -> None:
    assert get_staged_diff().strip() == ""


def test_stage_and_commit(git_repo: Path) -> None:
    (git_repo / "hello.txt").write_text("hi\n", encoding="utf-8")
    stage_all()
    diff = get_staged_diff()
    assert "hello.txt" in diff
    assert "+hi" in diff

    sha = commit("Add hello.txt")
    assert sha
    assert get_staged_diff().strip() == ""


def test_commit_rejects_empty_message(git_repo: Path) -> None:
    (git_repo / "a.txt").write_text("x\n", encoding="utf-8")
    stage_all()
    with pytest.raises(GitError, match="empty"):
        commit("   ")
