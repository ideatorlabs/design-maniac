"""Directions: deterministic, valid, accessible for the brief's users, and traceable to the brief."""

import re
from pathlib import Path

import pytest

from designmaniac.brief import load_brief, parse_brief, user_needs
from designmaniac.color import contrast_ratio, to_oklch
from designmaniac.direction import FONTS, HUE_HINTS, directions, rationale_markdown
from designmaniac.tokens import contrast_pairs, resolve, validate

BRIEFS = Path(__file__).resolve().parent.parent / "examples" / "briefs"
NAMES = ["habit-tracker", "field-inspections", "retirement-dashboard"]
FIELD = re.compile(
    r"\b(product|market|users|brand|tone|feel|trends|evidence|constraints)(\[[\d*]+\])?[.\s(:]"
)


def load(name):
    return load_brief(BRIEFS / f"{name}.toml")


def base(**over):
    data = {
        "product": {"name": "Sample", "one_liner": "Does one thing."},
        "users": [{"who": "people", "context": "desk", "frequency": "weekly"}],
        "feel": {"energy": 3, "density": 3, "warmth": 3, "craft": 2},
    }
    data.update(over)
    return parse_brief(data, "b.toml")


def hexes(d):
    flat = resolve(d.tokens)
    return {k.split(".", 1)[1]: v["hex"] for k, v in flat.items() if k.startswith("color.")}


@pytest.mark.parametrize("name", NAMES)
def test_deterministic(name):
    a, b = directions(load(name)), directions(load(name))
    assert [d.tokens for d in a] == [d.tokens for d in b]
    assert [d.rationale for d in a] == [d.rationale for d in b]
    assert [d.name for d in a] == ["close to category", "differentiate", "stretch"]


@pytest.mark.parametrize("name", NAMES)
def test_valid_and_accessible(name):
    brief = load(name)
    floor = user_needs(brief).floor
    for d in directions(brief):
        assert validate(d.tokens) == []
        c = hexes(d)
        pairs = [("ink", "canvas"), ("ink", "surface"), ("muted", "canvas"), ("muted", "surface")]
        pairs += [("on-primary", "primary"), ("on-accent", "accent")]
        pairs += [(s, bg) for s in ("good", "warn", "bad", "info") for bg in ("canvas", "surface")]
        for fg, bg in pairs:
            assert contrast_ratio(c[fg], c[bg]) >= floor, (d.name, fg, bg)
        assert contrast_ratio(c["focus"], c["canvas"]) >= 3
        assert contrast_ratio(c["line-strong"], c["surface"]) >= 3
        assert [f for f in contrast_pairs(d.tokens) if f.severity != "info"] == []
        assert resolve(d.tokens)["size.target"]["value"] == user_needs(brief).target_px


@pytest.mark.parametrize("name", NAMES)
def test_every_decision_names_a_brief_field(name):
    brief = load(name)
    for d in directions(brief):
        assert len(d.rationale) >= 20
        for dec in d.rationale:
            assert FIELD.search(dec.because + " "), (d.name, dec.what, dec.because)
            assert dec.source, dec.what
        whats = {dec.what for dec in d.rationale}
        assert {"reduced motion", "text contrast floor", "body font", "touch target"} <= whats
        md = rationale_markdown(d, brief)
        assert "| Decision | Value | Because | Source |" in md
        assert "## Trade-offs" in md and "## Validate with users" in md
        assert md.count("\n| ") >= len(d.rationale) + 1


def axes(name):
    return [d.axes for d in directions(load(name))]


def test_differentiate_moves_the_named_axes():
    close, diff, _ = axes("habit-tracker")  # "warmer than …", "type with more personality"
    assert diff["warmth"] > close["warmth"]
    close, diff, _ = axes("field-inspections")  # "calmer …", "denser lists …"
    assert diff["energy"] < close["energy"] and diff["density"] > close["density"]
    close, diff, _ = axes("retirement-dashboard")  # "warmer …", "roomier layouts …"
    assert diff["warmth"] > close["warmth"] and diff["density"] < close["density"]


@pytest.mark.parametrize("name", NAMES)
def test_stretch_never_breaks_user_limits(name):
    brief = load(name)
    needs = user_needs(brief)
    close, _, stretch = directions(brief)
    assert stretch.axes["energy"] >= close.axes["energy"] and stretch.axes["craft"] >= close.axes["craft"]
    assert stretch.axes["energy"] > close.axes["energy"] or stretch.axes["craft"] > close.axes["craft"]
    for d in directions(brief):
        assert d.axes["energy"] <= needs.max_energy
        assert d.axes["density"] <= needs.max_density
        assert d.axes["craft"] <= needs.max_craft


def test_limits_hold_the_brief_back():
    close, _, stretch = directions(load("habit-tracker"))
    assert close.axes["energy"] == 3  # the brief asks for 4; daily use in seconds caps it at 3
    energy = next(dec for dec in close.rationale if dec.what == "energy (feel axis)")
    assert "held at 3" in energy.because and "users[0].frequency" in energy.because
    assert stretch.axes["energy"] == 3 and stretch.axes["craft"] == 5


def test_the_three_briefs_differ():
    firsts = {name: directions(load(name))[0] for name in NAMES}
    hues = [round(d.hue) for d in firsts.values()]
    fonts = [d.fonts["body"] for d in firsts.values()]
    density = [d.axes["density"] for d in firsts.values()]
    assert len(set(hues)) == 3 and len(set(fonts)) == 3 and len(set(density)) == 3
    sizes = {n: resolve(d.tokens)["type.size.base"]["value"] for n, d in firsts.items()}
    assert sizes == {"habit-tracker": 17, "field-inspections": 16, "retirement-dashboard": 18}


def test_brand_colour_is_kept_when_it_works():
    field = directions(load("field-inspections"))
    assert all(hexes(d)["primary"] == "#f2a900" for d in field)
    assert hexes(field[0])["on-primary"] != "#ffffff"  # dark text on amber
    # a brand colour that cannot carry text at the floor is kept as `brand`, buttons use a darker step
    older = [{"who": "people", "age_range": "65+", "context": "desk", "frequency": "weekly"}]
    mid = directions(base(brand={"colors": ["#2E9E8F"]}, users=older), count=1)[0]
    c = hexes(mid)
    assert c["brand"] == "#2e9e8f" and c["primary"] != "#2e9e8f"
    assert contrast_ratio(c["on-primary"], c["primary"]) >= 7


def test_hue_from_personality_and_default():
    d = directions(base(brand={"personality": ["trustworthy"]}), count=1)[0]
    assert round(d.hue) == HUE_HINTS["trustworthy"]
    assert "HUE_HINTS" in next(x for x in d.rationale if x.what == "primary hue").source
    none = directions(base(), count=1)[0]
    assert "default" in next(x for x in none.rationale if x.what == "primary hue").because


def test_differentiate_without_instructions_and_colour_words():
    close, diff = directions(base(), count=2)
    assert diff.axes["warmth"] == 4 and diff.hue != close.hue
    brief = base(
        market={"conventions": ["teal headers everywhere"], "differentiate_on": ["a different palette"]}
    )
    close, diff = directions(brief, count=2)
    teal = to_oklch("#008080")[2]
    assert abs(diff.hue - close.hue) >= 60
    assert min(abs(diff.hue - teal) % 360, 360 - abs(diff.hue - teal) % 360) >= 30


def test_type_shift_and_must_keep():
    close, diff, _ = directions(load("habit-tracker"))
    classes = {f.name: f.cls for f in FONTS}
    assert classes[diff.fonts["display"]] != classes[close.fonts["display"]]
    kept = directions(base(brand={"must_keep": ["our Inter typeface"]}), count=1)[0]
    assert kept.fonts["body"] == "Inter"
    assert resolve(kept.tokens)["font.body"][0] == "Inter"


def test_default_faces_are_avoided():
    for name in NAMES:
        for d in directions(load(name)):
            for role in ("display", "body"):
                assert d.fonts[role].lower() not in ("inter", "roboto", "arial")
    assert all(f.name.lower() not in ("inter", "roboto", "arial") for f in FONTS)


def test_shadow_styles_and_motion():
    hard = directions(base(feel={"energy": 4, "density": 3, "warmth": 3, "craft": 5}), count=1)[0]
    assert hard.shadow_style == "hard" and resolve(hard.tokens)["shadow.rest"]["blur"]["value"] == 0
    flat = directions(base(feel={"energy": 1, "density": 2, "warmth": 1, "craft": 1}), count=1)[0]
    assert flat.shadow_style == "none" and "shadow.rest" not in resolve(flat.tokens)
    soft = directions(base(), count=1)[0]
    assert soft.shadow_style == "soft"
    assert resolve(hard.tokens)["motion.ease"][1] > 1  # loud: overshoot
    assert resolve(flat.tokens)["motion.ease"] == [0.2, 0, 0, 1]


def test_loud_brief_gets_bright_buttons_with_dark_text():
    loud = directions(base(feel={"energy": 5, "density": 3, "warmth": 3, "craft": 3}), count=1)[0]
    c = hexes(loud)
    assert c["on-primary"] != "#ffffff" and contrast_ratio(c["on-primary"], c["primary"]) >= 4.5


def test_count_and_missing_feel():
    assert len(directions(base(), count=1)) == 1
    with pytest.raises(ValueError):
        directions(base(), count=4)
    d = directions(
        parse_brief({"product": {"name": "x", "one_liner": "y"}, "users": [{"who": "a"}]}), count=1
    )[0]
    assert "feel.energy not set" in next(x for x in d.rationale if x.what == "energy (feel axis)").because


def test_trends_are_recorded():
    brief = load("habit-tracker")
    close, _, stretch = directions(brief)
    trend = next(x for x in stretch.rationale if x.what.startswith("trend:"))
    assert trend.value == "leaned into" and trend.source == brief.trends[0].source
    assert next(x for x in close.rationale if x.what.startswith("trend:")).value == "noted, not used here"


def test_validation_steps_follow_the_users():
    close = directions(load("field-inspections"))[0]
    text = " ".join(close.validate)
    assert "colour-blindness simulator" in text and "daylight" in text and "rugged tablet" in text
