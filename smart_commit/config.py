"""Configuration for smart-commit.

Load order (later wins):
1. Built-in defaults
2. User config: ~/.config/smart-commit/config.toml
3. Project config: .smart-commit.toml (git root, then cwd)
4. Environment variables
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]

DEFAULT_MODEL = "claude-haiku-4-5-20251001"
DEFAULT_STYLE = "imperative"
DEFAULT_MAX_SENTENCES = 2
DEFAULT_CHUNK_CHARS = 12_000
DEFAULT_MAX_CHUNKS = 8

VALID_STYLES = frozenset({"imperative", "conventional", "emoji"})

USER_CONFIG = Path.home() / ".config" / "smart-commit" / "config.toml"
PROJECT_CONFIG_NAME = ".smart-commit.toml"

ENV_API_KEY = "SMART_COMMIT_API_KEY"
ENV_MODEL = "SMART_COMMIT_MODEL"
ENV_STYLE = "SMART_COMMIT_STYLE"
ENV_MAX_SENTENCES = "SMART_COMMIT_MAX_SENTENCES"
ENV_CHUNK_CHARS = "SMART_COMMIT_CHUNK_CHARS"
ENV_MAX_CHUNKS = "SMART_COMMIT_MAX_CHUNKS"


class ConfigError(RuntimeError):
    """Raised when configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    model: str = DEFAULT_MODEL
    style: str = DEFAULT_STYLE
    max_sentences: int = DEFAULT_MAX_SENTENCES
    chunk_chars: int = DEFAULT_CHUNK_CHARS
    max_chunks: int = DEFAULT_MAX_CHUNKS
    api_key: str = ""


def _git_root() -> Path | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    root = result.stdout.strip()
    return Path(root) if root else None


def _read_toml(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        with path.open("rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Failed to read config {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"Config {path} must be a TOML table")
    return data


def _parse_int(raw: str, name: str, minimum: int) -> int:
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ConfigError(f"Invalid {name}: {raw!r}") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be at least {minimum}")
    return value


def _merge_mapping(base: Settings, data: dict) -> Settings:
    model = str(data["model"]).strip() if "model" in data else base.model
    style = str(data["style"]).strip() if "style" in data else base.style
    max_sentences = (
        _parse_int(str(data["max_sentences"]), "max_sentences", 1)
        if "max_sentences" in data
        else base.max_sentences
    )
    chunk_chars = (
        _parse_int(str(data["chunk_chars"]), "chunk_chars", 500)
        if "chunk_chars" in data
        else base.chunk_chars
    )
    max_chunks = (
        _parse_int(str(data["max_chunks"]), "max_chunks", 1)
        if "max_chunks" in data
        else base.max_chunks
    )
    if style not in VALID_STYLES:
        raise ConfigError(
            f"Unknown style {style!r}. Choose from: {', '.join(sorted(VALID_STYLES))}"
        )
    return Settings(
        model=model or base.model,
        style=style,
        max_sentences=max_sentences,
        chunk_chars=chunk_chars,
        max_chunks=max_chunks,
        api_key=base.api_key,
    )


def _apply_env(base: Settings) -> Settings:
    model = os.getenv(ENV_MODEL, "").strip() or base.model
    style = os.getenv(ENV_STYLE, "").strip() or base.style
    max_sentences = base.max_sentences
    chunk_chars = base.chunk_chars
    max_chunks = base.max_chunks

    if raw := os.getenv(ENV_MAX_SENTENCES, "").strip():
        max_sentences = _parse_int(raw, ENV_MAX_SENTENCES, 1)
    if raw := os.getenv(ENV_CHUNK_CHARS, "").strip():
        chunk_chars = _parse_int(raw, ENV_CHUNK_CHARS, 500)
    if raw := os.getenv(ENV_MAX_CHUNKS, "").strip():
        max_chunks = _parse_int(raw, ENV_MAX_CHUNKS, 1)

    if style not in VALID_STYLES:
        raise ConfigError(
            f"Unknown style {style!r}. Choose from: {', '.join(sorted(VALID_STYLES))}"
        )

    api_key = os.getenv(ENV_API_KEY, "").strip() or base.api_key
    return Settings(
        model=model,
        style=style,
        max_sentences=max_sentences,
        chunk_chars=chunk_chars,
        max_chunks=max_chunks,
        api_key=api_key,
    )


def load_settings() -> Settings:
    """Resolve settings from defaults, config files, and environment."""
    settings = Settings()
    settings = _merge_mapping(settings, _read_toml(USER_CONFIG))

    cwd_config = Path.cwd() / PROJECT_CONFIG_NAME
    root = _git_root()
    if root is not None:
        root_config = root / PROJECT_CONFIG_NAME
        if root_config.resolve() != cwd_config.resolve():
            settings = _merge_mapping(settings, _read_toml(root_config))

    # CWD project file wins over git-root config when both exist.
    settings = _merge_mapping(settings, _read_toml(cwd_config))
    return _apply_env(settings)
