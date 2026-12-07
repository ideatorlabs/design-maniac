# Contributing to Design Maniac

Thanks for helping. Small, focused pull requests are the easiest to review and merge.

## Setup

```bash
uv venv --python 3.11 .venv
uv pip install -p .venv -e ".[dev]"
```

## Before you open a pull request

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/pytest --cov
```

## Rules

- **Zero runtime dependencies.** The package uses the standard library only.
- **A new lint rule** needs a failing and a passing fixture, a one-line fix, a source (a standard, a vendor guide, or
  "practice" with its rules page), and at least one roast line that is about the design, never the person.
- **Low false positives beat coverage.** If a rule fires on good, ordinary code, it needs to be narrower.
- **Heuristic tables** (`HUE_HINTS`, `FONTS`): changes need a reason (a market, a language, legibility research) and
  must keep every generated direction above its users' contrast floor. Open-licence fonts only.
- **No house styles.** Directions come from briefs. Don't add preset themes copied from a product or a brand.
- **Tokens follow the Design Tokens Format Module 2025.10.** If the spec and our output disagree, the spec wins.
- New behaviour needs a test, and user-facing changes need a line in `CHANGELOG.md`.
- No Contributor License Agreement or DCO sign-off is required. By contributing you agree that your contribution is
  licensed under the Apache License 2.0.
