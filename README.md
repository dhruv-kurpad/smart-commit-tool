# smart-commit

Global git commit wrapper: detects changes, summarizes them with Claude Haiku, and commits with an AI-generated message (max 2 sentences by default).

**Version:** 0.1.0

Requires **Python 3.10+** and **git** on PATH.

---

## What to do (recommended)

Homebrew Python blocks `pip install --user`, so the simple path is: install into a project venv, then alias the binary so it works from any repo.

### 1. Clone / open this repo and create the venv

```bash
cd /path/to/GitCommitWrap
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2. Add your Anthropic API key

```bash
cp .env.example .env
```

Edit `.env` and set:

```bash
SMART_COMMIT_API_KEY=sk-ant-...
```

(The tool loads this project’s `.env` even when you run it from another directory.)

### 3. Make `smart-commit` available everywhere

Add this alias to `~/.zshrc` (use your real path):

```bash
alias smart-commit='/path/to/GitCommitWrap/.venv/bin/smart-commit'
```

Reload:

```bash
source ~/.zshrc
smart-commit --help
```

### 4. Use it in any git repo

```bash
cd /any/git/repo
smart-commit                  # git add -A → summarize → commit
smart-commit --dry-run        # preview message only
smart-commit --staged-only    # only already-staged changes
smart-commit --style conventional
smart-commit --style emoji
```

That’s it.

---

## Optional config

### Config files

- `~/.config/smart-commit/config.toml` — user defaults  
- `.smart-commit.toml` — project defaults (cwd or git root)

See `smart-commit.example.toml`:

```toml
model = "claude-haiku-4-5-20251001"
style = "imperative"
max_sentences = 2
chunk_chars = 12000
max_chunks = 8
```

### Environment overrides

Env vars win over config files:

| Variable | Default | Meaning |
|----------|---------|---------|
| `SMART_COMMIT_API_KEY` | _(required)_ | Anthropic API key |
| `SMART_COMMIT_MODEL` | `claude-haiku-4-5-20251001` | Claude model id |
| `SMART_COMMIT_STYLE` | `imperative` | Default style if `--style` omitted |
| `SMART_COMMIT_MAX_SENTENCES` | `2` | Max sentences in generated message |
| `SMART_COMMIT_CHUNK_CHARS` | `12000` | Diff size before chunking |
| `SMART_COMMIT_MAX_CHUNKS` | `8` | Max chunk LLM calls before failing |

---

## Diff behavior

| Mode | Diff source | Stages? | Commits? |
|------|-------------|---------|----------|
| default | after `git add -A` | yes | yes |
| `--staged-only` | `git diff --cached` | no | yes |
| `--dry-run` | staged + unstaged (tracked) | no | no |
| `--dry-run --staged-only` | `git diff --cached` | no | no |

Untracked files are included on a real commit (auto-stage), but not in `--dry-run` previews.

Large diffs over `chunk_chars` are split by file/hunk, summarized per chunk, then merged into one message.

---

## Development

```bash
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
