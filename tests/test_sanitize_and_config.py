"""Tests for message sanitization and config."""

from __future__ import annotations

from pathlib import Path

import pytest

from smart_commit.config import ConfigError, Settings, load_settings
from smart_commit.llm import sanitize_message, split_diff_into_chunks


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('"Fix the bug"', "Fix the bug"),
        ("'Fix the bug'", "Fix the bug"),
        ("`Fix the bug`", "Fix the bug"),
        ("Fix the bug.", "Fix the bug"),
        ("  Fix   the\nbug  ", "Fix the bug"),
        ("", ""),
    ],
)
def test_sanitize_message(raw: str, expected: str) -> None:
    assert sanitize_message(raw) == expected


def test_split_diff_into_chunks_by_file() -> None:
    diff = """diff --git a/a.py b/a.py
--- a/a.py
+++ b/a.py
@@ -1 +1 @@
-old
+new
diff --git a/b.py b/b.py
--- a/b.py
+++ b/b.py
@@ -1 +1 @@
-foo
+bar
"""
    chunks = split_diff_into_chunks(diff, max_chars=80)
    assert len(chunks) >= 2


def test_load_settings_env_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SMART_COMMIT_MODEL", "claude-haiku-4-5-20251001")
    monkeypatch.setenv("SMART_COMMIT_STYLE", "conventional")
    monkeypatch.setenv("SMART_COMMIT_MAX_SENTENCES", "2")
    monkeypatch.setenv("SMART_COMMIT_CHUNK_CHARS", "2000")
    monkeypatch.setenv("SMART_COMMIT_MAX_CHUNKS", "3")
    monkeypatch.setenv("SMART_COMMIT_API_KEY", "test-key")
    # Avoid picking up a real user config
    monkeypatch.setattr(
        "smart_commit.config.USER_CONFIG", tmp_path / "missing-user.toml"
    )

    settings = load_settings()
    assert settings == Settings(
        model="claude-haiku-4-5-20251001",
        style="conventional",
        max_sentences=2,
        chunk_chars=2000,
        max_chunks=3,
        api_key="test-key",
    )


def test_load_settings_from_project_toml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SMART_COMMIT_MODEL", raising=False)
    monkeypatch.delenv("SMART_COMMIT_STYLE", raising=False)
    monkeypatch.delenv("SMART_COMMIT_MAX_SENTENCES", raising=False)
    monkeypatch.delenv("SMART_COMMIT_CHUNK_CHARS", raising=False)
    monkeypatch.delenv("SMART_COMMIT_MAX_CHUNKS", raising=False)
    monkeypatch.delenv("SMART_COMMIT_API_KEY", raising=False)
    monkeypatch.setattr(
        "smart_commit.config.USER_CONFIG", tmp_path / "missing-user.toml"
    )
    (tmp_path / ".smart-commit.toml").write_text(
        'style = "emoji"\nmax_sentences = 2\n',
        encoding="utf-8",
    )
    settings = load_settings()
    assert settings.style == "emoji"
    assert settings.max_sentences == 2


def test_invalid_style_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "smart_commit.config.USER_CONFIG", tmp_path / "missing-user.toml"
    )
    monkeypatch.setenv("SMART_COMMIT_STYLE", "nope")
    with pytest.raises(ConfigError, match="Unknown style"):
        load_settings()
