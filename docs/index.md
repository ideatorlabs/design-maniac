---
hide:
  - navigation
---

<div class="pop-hero" markdown>
<img src="assets/brand/banner.gif" alt="Design Maniac: Research the users. Then design like a maniac. By Ideator Labs." width="1280" height="420">
<p class="pop-by">An open-source package by <a href="https://ideatorlabs.github.io/">Ideator Labs</a></p>
[Get started](#install){ .md-button .md-button--primary }
[GitHub](https://github.com/ideatorlabs/design-maniac){ .md-button }
</div>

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
