# smart-commit — Spec

A global git commit wrapper that detects changes, summarizes them with an LLM, and commits with an AI-generated message.

## Goal

From any directory, run:

```bash
smart-commit
```

and the tool will:

1. Detect changed files (inside a git repo)
2. Generate a short, accurate summary of the diff
3. Run `git commit -m "<AI summary>"`
4. Print the commit message used

Looks like an impressive AI-powered devtool; implementation stays small.

---

## Architecture

| Component | Responsibility |
|-----------|----------------|
| **Diff Collector** | Runs `git diff --cached` or `git diff` to gather changes |
| **Change Summarizer** | Sends diff to an LLM with a tight prompt |
| **Commit Executor** | Runs `git commit -m "<summary>"` |
| **Global CLI Wrapper** | Installed via pip so it works anywhere |

### Why this is easy

- Python + FastAPI familiarity transfers directly to a CLI
- Git diff is plain text
- LLM summarization is a single API call with a short prompt
- CLI packaging is `pip install -e .`

### Conceptual flow

```
smart-commit
│
├── Check if inside a git repo
├── Collect diff (staged or unstaged)
├── Send diff to LLM with prompt:
│      "Summarize these code changes in one short commit message."
├── Receive summary
├── Run: git commit -m "<summary>"
└── Print the commit message used
```

---

## Key design choices

### 1. Staged vs unstaged changes

| Option | Behavior | Notes |
|--------|----------|-------|
| **A** | Commit only staged changes | Uses `git diff --cached`; user must `git add` first |
| **B** | Auto-stage everything (`git add -A`) | More convenient; default for MVP |

**Decision (MVP):** Option B — auto-stage with `git add -A`, then commit from the staged diff. Support `--staged-only` later for Option A.

### 2. Diff size handling

If the diff is huge:

1. Chunk the diff
2. Summarize each chunk
3. Summarize the summaries into one commit message

Keep chunk boundaries on file or hunk boundaries when practical.

### 3. Commit message style

Configurable styles (prompt variants):

- Conventional commits (`feat:`, `fix:`, `docs:`, …)
- GitHub-style summaries
- Verb-first / imperative tone
- Emoji commits (optional / fun)

**Default prompt:**

```
Summarize the following diff into a short, accurate commit message.
Use imperative tone. Max 12 words.
```

---

## Implementation steps

### Step 1 — Collect diff

```bash
# Option B (default)
git add -A
git diff --cached
```

or

```bash
# Option A
git diff --cached
```

Abort early if:

- Not inside a git repository
- Diff is empty (nothing to commit)

### Step 2 — Summarize

Send the collected diff to the LLM with the style prompt. Strip wrapping quotes / trailing punctuation from the model output so the message is commit-safe.

### Step 3 — Commit

```bash
git commit -m "<summary>"
```

Print the message used (and optionally the commit hash on success).

---

## Suggested folder structure

```
smart_commit/
  smart_commit/
    cli.py          # Entry point / argparse / UX
    git_utils.py    # Repo check, add, diff, commit
    llm.py          # Prompt + LLM client + chunking
  pyproject.toml    # Package metadata + console_scripts
```

### Global install

```bash
pip install -e .
```

Then `smart-commit` works from any directory (via `console_scripts` entry point).

---

## CLI surface (MVP)

| Flag / behavior | Description |
|-----------------|-------------|
| `smart-commit` | Auto-stage all, summarize, commit |
| `--dry-run` | Show generated message; do not commit |
| `--staged-only` | Do not auto-stage; use existing index (Option A) |
| `--style <name>` | `imperative` (default), `conventional`, `emoji` |

Environment / config for LLM API key and model (e.g. `SMART_COMMIT_API_KEY`, optional config file later).

---

## Extra features (post-MVP)

Optional polish that makes the project feel elite:

- **Commit message linting** — length, conventional format checks
- **Auto-tagging** — classify change type (`refactor`, `fix`, `docs`, …)
- **PR description generator** — summarize branch vs base into a PR body
- **Diff complexity scoring** — warn when the change set is large/risky
- **Security change detection** — flag secrets, auth, crypto-related hunks

---

## Success criteria

- [ ] `pip install -e .` exposes `smart-commit` on PATH
- [ ] Works from any git working tree
- [ ] Produces a short imperative commit message from the current diff
- [ ] Commits successfully when there are changes; exits cleanly when there are none
- [ ] `--dry-run` prints the message without committing
