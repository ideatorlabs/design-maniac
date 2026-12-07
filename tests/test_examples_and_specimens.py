"""End to end: the before/after example pages, and specimens for generated and hand-written tokens."""

import re
from pathlib import Path

import pytest

from designmaniac import (
    GalleryPage,
    TokenError,
    directions,
    gallery,
    lint,
    lint_sources,
    load_brief,
    specimen,
)
from designmaniac.specimen import find_roles
from designmaniac.tokens import dtcg_color

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
BRIEFS = sorted((EXAMPLES / "briefs").glob("*.toml"))


def test_before_page_shows_every_expected_problem():
    report = lint([EXAMPLES / "before"])
    rules = {f.rule for f in report.findings}
    expected = {
        "slop.purple-gradient",
        "type.default-face",
        "ux.native-dialog",
        "type.caps-eyebrow",
        "a11y.contrast",
        "a11y.focus-hidden",
        "a11y.zoom-blocked",
        "a11y.target-size",
        "a11y.reduced-motion",
        "a11y.img-alt",
        "ux.spinner-only",
        "slop.uniform-radius",
        "slop.soft-shadow-everywhere",
        "slop.arrow-cta",
        "slop.dot-meta",
        "copy.title-case-button",
        "copy.filler",
        "copy.emoji-overload",
    }
    assert expected <= rules, expected - rules
    assert report.exit_code("error") == 1


def test_after_page_is_clean_and_built_on_a_direction():
    report = lint([EXAMPLES / "after"])
    assert report.findings == [], report.to_markdown()
    html = (EXAMPLES / "after" / "index.html").read_text()
    css = (EXAMPLES / "directions" / "field-inspections" / "close-to-category.css").read_text().rstrip("\n")
    assert css in html


def no_external_requests(html: str) -> None:
    assert "@import" not in html
    assert "url(" not in html
    assert not re.search(r"<(link|script)\b[^>]*\b(src|href)=", html, re.I)
    assert "http://" not in html and "https://" not in html


PARTS = (
    'class="swatch"',
    ":1 on canvas",
    'class="t-display"',
    "btn btn-primary",
    "btn btn-secondary",
    "btn btn-quiet",
    'class="card"',
    'class="stat"',
    'class="chip"',
    'class="toast" role="status"',
    'class="sheet"',
    "<input",
    "<table>",
    "@media (prefers-reduced-motion: reduce)",
    ":focus-visible",
)


@pytest.mark.parametrize("path", BRIEFS, ids=lambda p: p.stem)
def test_generated_specimens_lint_clean(path):
    for d in directions(load_brief(path)):
        html = specimen(d.tokens, d.name, d.summary)
        report = lint_sources({f"{d.slug}.html": html})
        assert report.findings == [], report.to_markdown()
        no_external_requests(html)
        for part in PARTS:
            assert part in html, part


def test_specimen_of_a_minimal_doc_falls_back():
    doc = {"size": {"$type": "number", "$value": 1}}
    html = specimen(doc, "Bare", "First paragraph.\n\nSecond paragraph.")
    assert "Roles not in the tokens (defaults shown): canvas, ink, primary, surface." in html
    assert "<p>First paragraph.</p><p>Second paragraph.</p>" in html
    assert "No colour tokens in this document." in html
    assert lint_sources({"bare.html": html}).at_or_above("warning") == []
    no_external_requests(html)


def test_specimen_finds_roles_by_other_names():
    doc = {
        "palette": {"$type": "color", "blue": {"$value": dtcg_color("#1d4ed8")}},
        "theme": {
            "$type": "color",
            "background": {"$value": dtcg_color("#101014")},
            "text": {"$value": dtcg_color("#f2f2f5")},
            "brand": {"$value": dtcg_color("#7dd3c0")},
            "border": {"$value": dtcg_color("#8a8a99")},
            "success": {"$value": dtcg_color("#4ade80")},
        },
        "fonts": {"$type": "fontFamily", "ui": {"$value": ["Lexend", "sans-serif"]}},
    }
    roles = find_roles(doc)
    assert roles.found == {
        "canvas": "theme.background",
        "ink": "theme.text",
        "line": "theme.border",
        "line-strong": "theme.border",
        "primary": "theme.brand",
        "good": "theme.success",
    }
    assert roles.hexes["surface"] == "#101014"  # missing roles fall back to related ones
    assert roles.hexes["on-primary"] == "#111111"  # computed for contrast, since no on-brand token
    assert roles.font["body"] == "var(--dm-fonts-ui)"
    html = specimen(doc, "Dark theme")
    assert lint_sources({"dark.html": html}).at_or_above("warning") == []


def test_specimen_hard_shadow_press():
    shadow = {
        "color": dtcg_color("#000000"),
        "offsetX": {"value": 4, "unit": "px"},
        "offsetY": {"value": 4, "unit": "px"},
        "blur": {"value": 0, "unit": "px"},
        "spread": {"value": 0, "unit": "px"},
    }
    press = {**shadow, "offsetX": {"value": 1, "unit": "px"}, "offsetY": {"value": 1, "unit": "px"}}
    doc = {"shadow": {"$type": "shadow", "rest": {"$value": shadow}, "press": {"$value": press}}}
    assert "translate(3px, 3px); box-shadow: var(--dm-shadow-press)" in specimen(doc, "x")
    soft = {**shadow, "blur": {"value": 6, "unit": "px"}}
    doc = {"shadow": {"$type": "shadow", "rest": {"$value": soft}, "press": {"$value": press}}}
    assert "translateY(1px); box-shadow: var(--dm-shadow-press)" in specimen(doc, "x")


def test_specimen_rejects_invalid_docs():
    with pytest.raises(TokenError):
        specimen({"a": {"$value": "{b}"}}, "x")


def test_gallery_links_pages():
    d = directions(load_brief(BRIEFS[0]), count=2)
    pages = [GalleryPage(x.name, f"{x.slug}.html", x.summary, x.tokens) for x in d]
    pages.append(GalleryPage("Plain", "plain.html"))
    html = gallery(pages, "Options", "Pick one.")
    for p in pages:
        assert f'href="{p.href}"' in html
    assert '<p class="lede">Pick one.</p>' in html
    assert lint_sources({"index.html": html}).at_or_above("warning") == []
    no_external_requests(html)
