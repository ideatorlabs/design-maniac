import json
import re

import pytest

from designmaniac.tokens import (
    VENDOR_KEY,
    TokenError,
    contrast_pairs,
    dtcg_color,
    dtcg_to_rgba,
    resolve,
    to_css,
    to_json,
    to_tailwind,
    token_types,
    validate,
)


def _c(hexval):
    return {"$value": dtcg_color(hexval)}


def sample_doc():
    """A small hand-written token document (no presets ship with the package)."""
    shadow = {
        "color": "{color.ink}",
        "offsetX": {"value": 4, "unit": "px"},
        "offsetY": {"value": 4, "unit": "px"},
        "blur": {"value": 0, "unit": "px"},
        "spread": {"value": 0, "unit": "px"},
    }
    soft = {
        "color": dtcg_color("rgba(20, 24, 38, 0.18)"),
        "offsetX": {"value": 0, "unit": "px"},
        "offsetY": {"value": 2, "unit": "px"},
        "blur": {"value": 0, "unit": "px"},
        "spread": {"value": 0, "unit": "px"},
        "inset": True,
    }
    return {
        "$description": "sample",
        "$extensions": {VENDOR_KEY: {"note": "kept as-is"}},
        "color": {
            "$type": "color",
            "canvas": _c("#f6f3ec"),
            "surface": _c("#ffffff"),
            "ink": _c("#16150f"),
            "primary": _c("#c6f432"),
            "on-primary": _c("#16150f"),
            "accent": _c("#ff4d2e"),
            "on-accent": _c("#16150f"),
        },
        "font": {
            "$type": "fontFamily",
            "display": {"$value": ["Archivo Black", "Futura", "Arial Black", "sans-serif"]},
        },
        "radius": {"$type": "dimension", "md": {"$value": {"value": 10, "unit": "px"}}},
        "shadow": {"$type": "shadow", "rest": {"$value": shadow}, "press": {"$value": soft}},
        "motion": {
            "ease": {"$type": "cubicBezier", "$value": [0.34, 1.56, 0.64, 1]},
            "fast": {"$type": "duration", "$value": {"value": 120, "unit": "ms"}},
        },
    }


def css_is_parseable(css: str) -> None:
    """Balanced braces, one declaration per line, and every var() used is defined."""
    assert css.count("{") == css.count("}")
    defined = set(re.findall(r"^\s*(--[\w-]+):", css, re.M))
    used = set(re.findall(r"var\((--[\w-]+)\)", css))
    assert used <= defined, used - defined
    for line in css.splitlines():
        line = line.strip()
        if line.startswith("--"):
            assert line.endswith(";")
            assert line.count("(") == line.count(")")


def test_sample_is_valid():
    assert validate(sample_doc()) == []


def test_css_export():
    css = to_css(sample_doc())
    css_is_parseable(css)
    assert css.startswith(":root {")
    assert "--dm-color-ink: #16150f;" in css
    assert "--dm-motion-ease: cubic-bezier(0.34, 1.56, 0.64, 1);" in css
    assert "--dm-motion-fast: 120ms;" in css
    assert "--dm-radius-md: 10px;" in css


def test_css_export_details():
    css = to_css(sample_doc(), prefix="x")
    assert "--x-color-ink: #16150f;" in css
    assert "--x-shadow-rest: 4px 4px 0px 0px var(--x-color-ink);" in css
    assert '--x-font-display: "Archivo Black", Futura, "Arial Black", sans-serif;' in css
    flat = to_css(sample_doc(), prefix="")
    assert "--shadow-press: inset 0px 2px 0px 0px rgb(20 24 38 / 0.18);" in flat


def test_tailwind_export():
    css = to_tailwind(sample_doc())
    css_is_parseable(css)
    assert css.startswith("@theme {")
    for var in ("--color-ink", "--radius-md", "--font-display", "--shadow-rest", "--ease-default"):
        assert f"{var}:" in css


def test_json_export_round_trip():
    doc = sample_doc()
    assert json.loads(to_json(doc)) == doc
    assert to_json(doc).endswith("\n")


def test_dtcg_color_helper():
    assert dtcg_color("rgba(0, 0, 0, 0.5)") == {
        "colorSpace": "srgb",
        "components": [0, 0, 0],
        "alpha": 0.5,
        "hex": "#000000",
    }


@pytest.mark.parametrize(
    ("value", "hexval"),
    [
        ({"colorSpace": "srgb", "components": [1, 0, 0]}, "#ff0000"),
        ({"colorSpace": "srgb-linear", "components": [0.2140, 0.2140, 0.2140]}, "#7f7f7f"),
        ({"colorSpace": "hsl", "components": [120, 100, 25]}, "#008000"),
        ({"colorSpace": "hwb", "components": [0, 0, 0]}, "#ff0000"),
        ({"colorSpace": "hwb", "components": [0, 60, 60]}, "#808080"),
        ({"colorSpace": "oklab", "components": [1, 0, 0]}, "#ffffff"),
        ({"colorSpace": "oklch", "components": [0, 0, "none"]}, "#000000"),
        ({"colorSpace": "display-p3", "components": [1, 0, 0], "hex": "#ff0000"}, "#ff0000"),
    ],
)
def test_dtcg_to_rgba(value, hexval):
    rgba = dtcg_to_rgba(value)
    assert rgba is not None
    assert rgba.hex == hexval


def test_dtcg_to_rgba_unknown():
    assert dtcg_to_rgba({"colorSpace": "lab", "components": [50, 0, 0]}) is None
    assert dtcg_to_rgba("#fff") is None


def test_contrast_pairs_auto_and_levels():
    doc = {
        "c": {
            "$type": "color",
            "bg": {"$value": {"colorSpace": "srgb", "components": [1, 1, 1]}},
            "on-bg": {"$value": {"colorSpace": "srgb", "components": [0.6, 0.6, 0.6]}},
            "faint": {"$value": {"colorSpace": "srgb", "components": [0.5, 0.5, 0.5]}},
            "ghost": {"$value": {"colorSpace": "srgb", "components": [0.9, 0.9, 0.9]}},
        }
    }
    results = {f.where: f for f in contrast_pairs(doc, [("c.faint", "c.bg"), ("c.ghost", "c.bg")])}
    assert results["c.on-bg on c.bg"].severity == "error"  # 2.85:1
    assert results["c.faint on c.bg"].severity == "warning"  # 3.95:1
    assert results["c.ghost on c.bg"].severity == "error"
    large = {f.where: f for f in contrast_pairs(doc, [("c.faint", "c.bg")], auto=False, large_text=True)}
    assert large["c.faint on c.bg"].severity == "info"
    missing = contrast_pairs(doc, [("c.nope", "c.bg")], auto=False)
    assert missing[0].severity == "error" and "not a colour token" in missing[0].message


def test_auto_pairs_flag_weak_on_accent():
    doc = sample_doc()
    assert [f for f in contrast_pairs(doc) if f.severity != "info"] == []
    doc["color"]["on-accent"] = _c("#ffffff")  # white on #ff4d2e is 3.31:1
    found = {f.where: f for f in contrast_pairs(doc)}
    assert found["color.on-accent on color.accent"].severity == "warning"


def test_exporters_refuse_invalid_docs():
    bad = {"a": {"$value": "{b}"}}
    with pytest.raises(TokenError):
        to_css(bad)
    with pytest.raises(TokenError):
        to_tailwind(bad)
    with pytest.raises(TokenError):
        resolve(bad)
    with pytest.raises(TokenError):
        token_types(bad)


def test_export_every_type():
    doc = {
        "base": {
            "blue": {"$type": "color", "$value": {"colorSpace": "srgb", "components": [0, 0, 1]}},
            "half": {
                "$type": "color",
                "$value": {"colorSpace": "srgb", "components": [0, 0, 0], "alpha": 0.5},
            },
            "p3": {"$type": "color", "$value": {"colorSpace": "display-p3", "components": [1, 0.5, 0]}},
            "ok": {
                "$type": "color",
                "$value": {"colorSpace": "oklch", "components": [0.5, 0.1, "none"], "alpha": 0.8},
            },
            "hue": {"$type": "color", "$value": {"colorSpace": "hsl", "components": [200, 50, "none"]}},
            "lab": {"$type": "color", "$value": {"colorSpace": "lab", "components": [50, 10, -20]}},
            "gap": {"$type": "dimension", "$value": {"value": 1.5, "unit": "rem"}},
            "fast": {"$type": "duration", "$value": {"value": 0.2, "unit": "s"}},
            "ease": {"$type": "cubicBezier", "$value": [0.4, 0, 0.2, 1]},
            "weight": {"$type": "fontWeight", "$value": "semi-bold"},
            "weight2": {"$type": "fontWeight", "$value": 450},
            "ratio": {"$type": "number", "$value": 1.5},
            "face": {"$type": "fontFamily", "$value": "Inter Tight"},
            "dash": {"$type": "strokeStyle", "$value": "dashed"},
            "dots": {
                "$type": "strokeStyle",
                "$value": {"dashArray": [{"value": 2, "unit": "px"}], "lineCap": "round"},
            },
        },
        "line": {
            "$type": "border",
            "$value": {"color": "{base.blue}", "width": {"value": 1, "unit": "px"}, "style": "{base.dash}"},
        },
        "move": {
            "$type": "transition",
            "$value": {
                "duration": "{base.fast}",
                "delay": {"value": 0, "unit": "ms"},
                "timingFunction": "{base.ease}",
            },
        },
        "glow": {
            "$type": "shadow",
            "$value": [
                {
                    "color": "{base.half}",
                    "offsetX": {"value": 0, "unit": "px"},
                    "offsetY": {"value": 2, "unit": "px"},
                    "blur": {"value": 4, "unit": "px"},
                    "spread": {"value": 0, "unit": "px"},
                },
                {
                    "color": {"colorSpace": "srgb", "components": [1, 0, 0]},
                    "offsetX": {"value": 0, "unit": "px"},
                    "offsetY": {"value": 0, "unit": "px"},
                    "blur": {"value": 0, "unit": "px"},
                    "spread": {"value": 1, "unit": "px"},
                    "inset": True,
                },
            ],
        },
        "glow2": {"$type": "shadow", "$value": ["{glow}"]},
        "fade": {
            "$type": "gradient",
            "$value": [{"color": "{base.blue}", "position": 0}, {"color": "{base.half}", "position": 1}],
        },
        "fade2": {"$type": "gradient", "$value": ["{fade}"]},
        "body": {
            "$type": "typography",
            "$value": {
                "fontFamily": ["Inter", "sans-serif"],
                "fontSize": "{base.gap}",
                "fontWeight": "{base.weight}",
                "letterSpacing": {"value": 0, "unit": "px"},
                "lineHeight": "{base.ratio}",
            },
        },
        "alias": {"$value": "{base.blue}"},
        "brand": {"$root": {"$type": "color", "$value": "{base.blue}"}},
    }
    assert validate(doc) == []
    css = to_css(doc)
    css_is_parseable(css)
    expect = [
        "--dm-base-blue: #0000ff;",
        "--dm-base-half: rgb(0 0 0 / 0.5);",
        "--dm-base-p3: color(display-p3 1 0.5 0);",
        "--dm-base-ok: oklch(0.5 0.1 none / 0.8);",
        "--dm-base-hue: hsl(200 50% none);",
        "--dm-base-lab: lab(50 10 -20);",
        "--dm-base-gap: 1.5rem;",
        "--dm-base-fast: 0.2s;",
        "--dm-base-ease: cubic-bezier(0.4, 0, 0.2, 1);",
        "--dm-base-weight: 600;",
        "--dm-base-weight2: 450;",
        "--dm-base-ratio: 1.5;",
        '--dm-base-face: "Inter Tight";',
        "--dm-base-dots: dashed;",
        "--dm-line: 1px var(--dm-base-dash) var(--dm-base-blue);",
        "--dm-move: var(--dm-base-fast) var(--dm-base-ease) 0ms;",
        "--dm-glow: 0px 2px 4px 0px var(--dm-base-half), inset 0px 0px 0px 1px #ff0000;",
        "--dm-glow2: var(--dm-glow);",
        "--dm-fade: linear-gradient(var(--dm-base-blue) 0%, var(--dm-base-half) 100%);",
        "--dm-fade2: linear-gradient(#0000ff 0%, rgb(0 0 0 / 0.5) 100%);",
        "--dm-body-font-family: Inter, sans-serif;",
        "--dm-body-font-size: var(--dm-base-gap);",
        "--dm-body-line-height: var(--dm-base-ratio);",
        "--dm-alias: var(--dm-base-blue);",
        "--dm-brand: var(--dm-base-blue);",
    ]
    for line in expect:
        assert line in css, line
    tw = to_tailwind(doc)
    css_is_parseable(tw)
    assert "--color-blue: #0000ff;" not in tw  # base.* is not a colour group
    assert "--color-base-blue: #0000ff;" in tw
    assert "--font-weight-base-weight: 600;" in tw
    assert "--ease-base-ease:" in tw
    types = token_types(doc)
    assert types["alias"] == "color"
    assert types["brand.$root"] == "color"
    flat = resolve(doc)
    assert flat["brand.$root"] == {"colorSpace": "srgb", "components": [0, 0, 1]}
    assert flat["line"]["style"] == "dashed"


def test_tailwind_namespaces():
    doc = {
        "radius": {"$type": "dimension", "sm": {"$value": {"value": 4, "unit": "px"}}},
        "spacing": {"$type": "dimension", "4": {"$value": {"value": 1, "unit": "rem"}}},
        "leading": {"$type": "number", "tight": {"$value": 1.2}},
        "shadows": {"$type": "shadow"},
        "size": {"$type": "dimension", "$value": {"value": 16, "unit": "px"}},
    }
    tw = to_tailwind(doc)
    assert "--radius-sm: 4px;" in tw
    assert "--spacing-4: 1rem;" in tw
    assert "--leading-tight: 1.2;" in tw
    assert "--text-size: 16px;" in tw
