<p align="center"><a href="https://ideatorlabs.github.io/design-maniac/"><img src="https://raw.githubusercontent.com/ideatorlabs/design-maniac/main/docs/assets/brand/banner.gif" alt="Design Maniac: research the users, then design like a maniac. Brief to directions, an anti-slop linter, DTCG tokens. By Ideator Labs." width="100%"></a></p>
<h1 align="center">Design Maniac</h1>
<p align="center"><b>Research the users. Then design like a maniac.</b> A design-research skill and toolkit: start from the product, the market, the target users and current trends, and get evidence-backed design directions with tokens, a rationale for every choice, and a linter that catches AI slop.<br><sub>An open-source package by <a href="https://github.com/ideatorlabs">Ideator Labs</a> · zero dependencies</sub></p>
<p align="center">
  <a href="https://github.com/ideatorlabs/design-maniac/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/ideatorlabs/design-maniac/ci.yml?branch=main&style=for-the-badge&label=tests&labelColor=121212&color=FF3EA5" alt="Tests"></a>
  <a href="https://ideatorlabs.github.io/design-maniac/"><img src="https://img.shields.io/badge/docs-do%20the%20research-F5FF3B?style=for-the-badge&labelColor=121212" alt="Documentation"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-2B44FF?style=for-the-badge&labelColor=121212" alt="License: Apache-2.0"></a>
  <img src="https://img.shields.io/badge/deps-zero-FF3EA5?style=for-the-badge&labelColor=121212" alt="Zero dependencies">
</p>
<p align="center"><b><a href="https://ideatorlabs.github.io/design-maniac/">Documentation</a></b> · <a href="https://ideatorlabs.github.io/design-maniac/research-process/">Research process</a> · <a href="https://ideatorlabs.github.io/design-maniac/examples/">Examples</a> · <a href="https://ideatorlabs.github.io/design-maniac/rules/">Linter rules</a> · <a href="CHANGELOG.md">Changelog</a></p>

## Why it exists

> **tl;dr** Ask an agent for a design and you get the same purple gradient, the same Inter, the same soft cards,
> whoever the users are. Design Maniac makes it do the research first: who uses this, where, how often, what the
> competition looks like, what is current for *these* people. Then it designs, and shows its reasons. 🫠

A design for retirees checking savings once a week should not look like a design for students ticking habits forty
times a day, or for technicians filling checklists outdoors in gloves. Design Maniac turns those differences into
decisions: text size, contrast, density, colour, type, motion and tone, each one traceable to the brief and a public
source. No house style, no preset theme.

## Features

- **A design-research brief** (`design-brief.toml`): product, market and competitors, user groups and their context
  of use, brand, tone (the four NN/g dimensions), feel axes, trends and evidence, each with a source and a date.
- **Brief check**: what is missing, unsourced or stale, plus the hard limits your users impose (18 px text and AAA
  contrast for low vision or 60+, 48 px targets outdoors, never colour alone for colour-blind users, calmer UIs for
  many-times-a-day use), each with a WCAG, W3C or NN/g source.
- **Directions**: two or three candidates per brief (close to category, differentiate, stretch) as DTCG 2025.10
  tokens, CSS, a specimen page and a rationale table ("decision, value, because, source"). Deterministic, and they
  never cross the users' limits.
- **A design linter** for HTML, CSS, JS/TS, JSX/TSX, Vue, Svelte and Markdown: contrast, hidden focus, tiny targets,
  missing reduced-motion, blocked zoom, missing alt text, browser dialogs, spinners without progress, too many
  fonts, default faces, generic AI looks (purple gradients, one radius everywhere, arrow CTAs, dot-joined meta),
  filler copy. Every finding names its source. `--roast` adds a kind joke to each.
- **Token tools**: a DTCG 2025.10 validator (types, aliases, `$ref` pointers, circular chains, every value format,
  contrast of text pairs) and exporters to CSS custom properties and a Tailwind v4 theme.
- **Colour tools**: WCAG 2.2 contrast, and an OKLCH 50–950 scale from one colour.
- **An Agent Skill** (`skills/design-maniac/`): the research process, users, market, trends, directions, voice,
  heuristics, anti-slop and validation, for any agent that supports the Agent Skills format.
- **Zero runtime dependencies.** Standard library only (with a small built-in TOML reader on Python 3.10).

## Install

```bash
pip install designmaniac
```

> Until the first PyPI release, install straight from GitHub:
> `pip install "designmaniac @ git+https://github.com/ideatorlabs/design-maniac"`

## 60-second quickstart

```bash
designmaniac brief init                                  # design-brief.toml with prompts
designmaniac brief check design-brief.toml               # gaps, stale sources, your users' limits
designmaniac direction design-brief.toml -o directions/  # tokens, CSS, specimens, rationale; open directions/index.html
designmaniac lint src/ --fail-on warning                 # add --roast for the fun version
designmaniac contrast "#5B574C" "#F6F3EC"
```

From Python, with an example brief from this repository:

```python
from designmaniac import directions, load_brief

brief = load_brief("examples/briefs/retirement-dashboard.toml")
for d in directions(brief):
    primary = d.tokens["color"]["primary"]["$value"]["hex"]
    body = d.tokens["font"]["body"]["$value"][0]
    print(f"{d.name:18} {primary}  {body}")
```

```python
from designmaniac import lint_sources

page = '<html lang="en"><body><button onclick="alert(1)">Submit Your Order Now</button></body></html>'
for finding in lint_sources({"page.html": page}, roast=True).findings:
    print(f"{finding.severity:8} {finding.rule:24} {finding.roast}")
```

## Concepts

<p align="center"><img src="https://raw.githubusercontent.com/ideatorlabs/design-maniac/main/docs/assets/brand/directions.png" alt="Three fictional briefs (a habit tracker for students, field inspections for technicians outdoors, a retirement dashboard for people over 60), each with three generated directions in clearly different colours, type and depth." width="100%"></p>

```
 product · market · users · trends ──► design-brief.toml ──► brief check (gaps + user limits)
                                                     │
                                                     ▼
                                       direction ──► close to category · differentiate · stretch
                                                     each: tokens (DTCG) · CSS · specimen · rationale
                                                     │
                     your build ──► lint ──► findings (rule, severity, where, evidence, fix, source)
```

- **Brief.** The single source for decisions. Every outside fact has a source and a checked date; assumptions are
  written as assumptions.
- **User limits.** Floors derived from who the users are and where they use the product. Brand and trends move only
  above them.
- **Direction.** A coherent answer to the brief: colour, type, space, shape, depth and motion, with a reason for each
  choice. The generator gives a defensible starting point; a designer refines it.
- **Heuristic tables.** Mapping personality words to hues and tone to typefaces is a starting heuristic, not
  science. Both tables are editable and every rationale says so.

## Configuration

Every command takes `--format markdown|json` and `--fail-on error|warning|info|never` where it reports findings
(exit code 0 clean, 1 findings at or above the level, 2 usage or file error).

| Command | Options |
| --- | --- |
| `brief init` | `-o FILE` (refuses to overwrite) |
| `brief check <brief>` | `--today YYYY-MM-DD` (for stale-source checks) |
| `direction <brief>` | `--count 1-3`, `-o DIR` |
| `specimen <tokens.json>` | `-o FILE`, `--title` |
| `lint <paths…>` | `--roast`; skips `node_modules`, `.git`, `dist`, `build`, virtualenvs and minified files |
| `tokens check <file>` / `tokens export <file>` | `--to css\|tailwind`, `--prefix`, `-o FILE` |
| `contrast <fg> <bg>` | any CSS colour: hex, `rgb()`, `hsl()`, the 148 named colours |
| `palette <colour>` | `--steps N`, `--export css` |

Briefs can be TOML or JSON.

## Extending

- **Tune the heuristics**: `designmaniac.HUE_HINTS` (personality words to hues) and `designmaniac.FONTS` (open-licence
  families with classification, legibility and tone fit) are plain data. Change them for your market or language.
- **Your own tokens**: run `designmaniac tokens check` after editing a generated file, then `tokens export` for CSS
  or Tailwind, and `specimen` to see it.
- **A new lint rule**: add a `Rule` with severity, fix and a public source, a failing and a passing fixture, and a
  roast line.
- **Agents**: copy `skills/design-maniac/` into your agent's skills folder.

## Running the example

Three fictional briefs live in `examples/briefs/`, their generated directions in `examples/directions/`:

```bash
designmaniac brief check examples/briefs/field-inspections.toml
designmaniac direction examples/briefs/field-inspections.toml -o /tmp/field && open /tmp/field/index.html
designmaniac lint examples/before --roast      # a deliberately sloppy page
designmaniac lint examples/after               # the same page on a generated direction: clean
```

## Testing

```bash
uv venv .venv && uv pip install -p .venv -e ".[dev]"
.venv/bin/pytest --cov
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy
```

The tests check the contrast maths against known WCAG pairs, the token validator against the 2025.10 rules, that
every generated direction validates, meets its users' contrast floor, lints clean as a specimen and names a reason
for every decision, and that the example output regenerates byte for byte.

## Limitations and non-goals

- It structures research; it doesn't do it for you. The brief is only as good as what goes in, and real users
  beat any generator.
- The linter reads source text; it doesn't render pages. Layout problems need screenshots and people.
- Typefaces are suggested by name from open-licence families; check each licence and load them yourself.

## Roadmap

- Rendered checks (contrast and target size as displayed).
- Competitor capture helpers (palettes and type from a URL you are allowed to read).
- Figma variables and Style Dictionary export.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Better heuristic tables for other markets and languages, lint rules with
low false positives, and better roast lines are all welcome.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
