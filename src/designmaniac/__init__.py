"""Design Maniac: research-driven design directions for agents and humans.

Write a design brief (product, market, users, tone, feel, trends, evidence), check it, and generate design
directions as DTCG 2025.10 tokens with a rationale for every decision. Lint front-end files for accessibility
problems and generated-design tells, check contrast, and build OKLCH palettes.
"""

from ._version import __version__
from .brief import Brief, BriefError, brief_template, check_brief, load_brief, parse_brief, user_needs
from .color import RGBA, contrast_ratio, palette, parse_color, relative_luminance, to_oklch, wcag_levels
from .direction import FONTS, HUE_HINTS, Decision, Direction, directions, rationale_markdown
from .findings import Finding, Report
from .lint import RULES, lint, lint_sources
from .roast import ROASTS, roast_for
from .specimen import GalleryPage, gallery, specimen
from .tokens import TokenError, contrast_pairs, resolve, to_css, to_json, to_tailwind, validate

__all__ = [
    "FONTS",
    "HUE_HINTS",
    "RGBA",
    "ROASTS",
    "RULES",
    "Brief",
    "BriefError",
    "Decision",
    "Direction",
    "Finding",
    "GalleryPage",
    "Report",
    "TokenError",
    "__version__",
    "brief_template",
    "check_brief",
    "contrast_pairs",
    "contrast_ratio",
    "directions",
    "gallery",
    "lint",
    "lint_sources",
    "load_brief",
    "palette",
    "parse_brief",
    "parse_color",
    "rationale_markdown",
    "relative_luminance",
    "resolve",
    "roast_for",
    "specimen",
    "to_css",
    "to_json",
    "to_oklch",
    "to_tailwind",
    "user_needs",
    "validate",
    "wcag_levels",
]
