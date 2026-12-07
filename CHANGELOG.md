# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-07

### Added

- The Design Maniac Agent Skill: a research-driven design process (brief, users, market, trends, directions, voice,
  heuristics, anti-slop, validation) with public sources for every universal rule.
- `designmaniac brief init` and `brief check`: a design-research brief (TOML or JSON) and a check for gaps, stale or
  unsourced facts, and the limits the target users impose.
- `designmaniac direction`: two or three evidence-backed directions per brief (close to category, differentiate,
  stretch) as DTCG 2025.10 tokens, CSS, a specimen page and a rationale for every decision.
- `designmaniac lint`: deterministic checks for accessibility, product-UI mistakes, type, generic AI looks and copy,
  with an optional `--roast` voice.
- A DTCG 2025.10 validator and CSS / Tailwind v4 exporters; WCAG 2.2 contrast and OKLCH palette helpers;
  `specimen` for any token file.
- Three fictional example briefs and their generated directions.

[Unreleased]: https://github.com/ideatorlabs/design-maniac/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ideatorlabs/design-maniac/releases/tag/v0.1.0
