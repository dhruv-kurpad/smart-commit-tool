"""LLM summarization for commit messages (Anthropic Claude)."""

from __future__ import annotations

import re
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

from smart_commit.config import (
    ENV_API_KEY,
    Settings,
    VALID_STYLES,
    load_settings,
)

# Load .env from CWD first, then project root (package parent).
load_dotenv()
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _style_prompts(max_sentences: int) -> dict[str, str]:
    sentence_rule = (
        f"Max {max_sentences} sentence{'s' if max_sentences != 1 else ''}."
    )
    return {
        "imperative": (
            "Summarize the following diff into a short, accurate commit message.\n"
            f"Use imperative tone. {sentence_rule} "
            "Reply with only the commit message."
        ),
        "conventional": (
            "Summarize the following diff into a Conventional Commits message.\n"
            "Format: <type>(optional scope): <description>\n"
            "Types: feat, fix, docs, style, refactor, perf, test, chore.\n"
            f"Use imperative tone. {sentence_rule} "
            "Keep it concise. Reply with only the commit message."
        ),
        "emoji": (
            "Summarize the following diff into a short commit message starting with "
            "one relevant gitmoji (e.g. ✨ 🐛 📝 ♻️ 🔧).\n"
            f"Use imperative tone after the emoji. {sentence_rule} "
            "Reply with only the commit message."
        ),
    }


# Public alias for CLI --style choices
STYLES = {name: True for name in sorted(VALID_STYLES)}

CHUNK_SUMMARY_PROMPT = (
    "Summarize this portion of a git diff in one short phrase (max 10 words).\n"
    "Focus on what changed. Reply with only the phrase."
)

MERGE_PROMPT_PREFIX = (
    "Combine these partial change summaries into one short commit message.\n"
)


class LLMError(RuntimeError):
    """Raised when summarization fails or configuration is missing."""


def sanitize_message(raw: str) -> str:
    """Normalize model output into a single-line commit message."""
    text = raw.strip()
    if not text:
        return text
    # Drop surrounding quotes / backticks
    text = text.strip("`")
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        text = text[1:-1].strip()
    # Single line
    text = re.sub(r"\s+", " ", text).strip()
    # Drop a trailing period (common model habit)
    if text.endswith(".") and not text.endswith("..."):
        text = text[:-1].rstrip()
    return text


def _split_by_files(diff: str) -> list[str]:
    """Split a unified diff into per-file sections."""
    parts = re.split(r"(?=^diff --git )", diff, flags=re.MULTILINE)
    return [p for p in parts if p.strip()]


def _split_oversized_file(file_diff: str, max_chars: int) -> list[str]:
    """Split one file's diff on hunk headers when it exceeds max_chars."""
    if len(file_diff) <= max_chars:
        return [file_diff]

    hunks = re.split(r"(?=^@@ )", file_diff, flags=re.MULTILINE)
    if len(hunks) == 1:
        return [
            file_diff[i : i + max_chars] for i in range(0, len(file_diff), max_chars)
        ]

    header = hunks[0]
    body_hunks = hunks[1:]
    pieces: list[str] = []
    current = header

    for hunk in body_hunks:
        candidate = current + hunk
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current.strip() and current != header:
            pieces.append(current)
            current = header + hunk
        else:
            blob = header + hunk if current == header else current + hunk
            for i in range(0, len(blob), max_chars):
                pieces.append(blob[i : i + max_chars])
            current = header

    if current.strip() and current != header:
        pieces.append(current)
    return pieces or [file_diff[:max_chars]]


def split_diff_into_chunks(diff: str, max_chars: int) -> list[str]:
    """Pack file/hunk sections into chunks under max_chars."""
    files = _split_by_files(diff)
    if not files:
        return [diff] if diff.strip() else []

    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current)
            current = ""

    for file_diff in files:
        for piece in _split_oversized_file(file_diff, max_chars):
            if not current:
                current = piece
                continue
            if len(current) + 1 + len(piece) <= max_chars:
                current = f"{current}\n{piece}"
            else:
                flush()
                current = piece
    flush()
    return chunks


def _complete(client: Anthropic, model: str, system: str, user: str) -> str:
    try:
        response = client.messages.create(
            model=model,
            max_tokens=80,
            temperature=0.2,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
    except Exception as exc:  # noqa: BLE001 — surface provider errors cleanly
        raise LLMError(f"LLM request failed: {exc}") from exc

    parts = [
        block.text
        for block in response.content
        if getattr(block, "type", None) == "text" and getattr(block, "text", None)
    ]
    content = "".join(parts).strip()
    message = sanitize_message(content)
    if not message:
        raise LLMError("LLM returned an empty commit message")
    return message


def _merge_system_prompt(style: str, max_sentences: int) -> str:
    style_rules = _style_prompts(max_sentences)[style]
    return (
        f"{MERGE_PROMPT_PREFIX}"
        f"Apply these style rules:\n{style_rules}\n"
        "The input is a list of partial summaries, not a raw diff."
    )


def summarize_diff(
    diff: str,
    style: str | None = None,
    settings: Settings | None = None,
) -> str:
    cfg = settings or load_settings()
    chosen_style = style or cfg.style

    if chosen_style not in VALID_STYLES:
        raise LLMError(
            f"Unknown style {chosen_style!r}. Choose from: {', '.join(sorted(VALID_STYLES))}"
        )
    if not diff.strip():
        raise LLMError("Diff is empty; nothing to summarize")
    if not cfg.api_key:
        raise LLMError(
            f"Missing {ENV_API_KEY}. Set it in the environment or a .env file."
        )

    prompts = _style_prompts(cfg.max_sentences)
    client = Anthropic(api_key=cfg.api_key)
    limit = cfg.chunk_chars
    max_chunks = cfg.max_chunks

    if len(diff) <= limit:
        return _complete(client, cfg.model, prompts[chosen_style], diff)

    chunks = split_diff_into_chunks(diff, max_chars=limit)
    if len(chunks) > max_chunks:
        raise LLMError(
            f"Diff is too large ({len(diff)} chars → {len(chunks)} chunks). "
            f"Max allowed chunks is {max_chunks}. "
            "Stage fewer files, raise SMART_COMMIT_MAX_CHUNKS, "
            "or raise SMART_COMMIT_CHUNK_CHARS."
        )

    partials: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        phrase = _complete(
            client,
            cfg.model,
            CHUNK_SUMMARY_PROMPT,
            f"Chunk {index}/{len(chunks)}:\n\n{chunk}",
        )
        partials.append(phrase)

    bullet_list = "\n".join(f"- {p}" for p in partials)
    return _complete(
        client,
        cfg.model,
        _merge_system_prompt(chosen_style, cfg.max_sentences),
        bullet_list,
    )
