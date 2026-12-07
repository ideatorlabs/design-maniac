"""Design directions from a brief: tokens plus the reasons behind every decision.

:func:`directions` is deterministic: the same brief always gives the same directions. Each direction is a
valid DTCG 2025.10 token document and a rationale where every decision names the brief field it came from
and a public source. By default there are three:

- **close to category**: the brief's own feel values, within the limits the users set;
- **differentiate**: moves the axes named in ``market.differentiate_on`` (and colour or type when named);
- **stretch**: pushes energy and craft further, never past what the users' context allows.

Some choices rest on starting heuristics rather than research (``HUE_HINTS``, the font catalogue scores); they
are labelled as such in the rationale and are plain tables you can edit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .brief import AXES, Brief, Needs, user_needs
from .color import (
    NAMED_COLORS,
    _clip_chroma,
    contrast_ratio,
    from_oklch,
    palette,
    parse_color,
    to_hex,
    to_oklch,
)
from .tokens import VENDOR_KEY, dtcg_color, validate

__all__ = [
    "DEFAULT_FEEL",
    "DEFAULT_TONE",
    "FONTS",
    "HUE_HINTS",
    "Decision",
    "Direction",
    "Font",
    "directions",
    "rationale_markdown",
]

DEFAULT_FEEL = {"energy": 3, "density": 3, "warmth": 3, "craft": 2}
DEFAULT_TONE = {"humor": 2, "formality": 3, "respect": 3, "enthusiasm": 3}

#: Personality word → OKLCH hue. A starting heuristic for when the brief has no brand colour, not science:
#: colour meaning depends on culture and category. Edit freely.
HUE_HINTS: dict[str, float] = {
    "trustworthy": 245,
    "reliable": 240,
    "secure": 235,
    "professional": 250,
    "serious": 255,
    "calm": 215,
    "reassuring": 200,
    "clear": 225,
    "practical": 210,
    "technical": 230,
    "precise": 235,
    "rugged": 65,
    "sturdy": 70,
    "honest": 150,
    "fresh": 155,
    "natural": 140,
    "healthy": 150,
    "growth": 145,
    "safe": 160,
    "caring": 20,
    "warm": 50,
    "friendly": 55,
    "optimistic": 85,
    "cheerful": 90,
    "energetic": 35,
    "bold": 28,
    "playful": 340,
    "fun": 345,
    "creative": 305,
    "premium": 295,
    "luxurious": 300,
    "innovative": 275,
}
DEFAULT_HUE = 210.0

SRC_CONTRAST = "WCAG 2.2 SC 1.4.3 / 1.4.6 https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html"
SRC_NONTEXT = (
    "WCAG 2.2 SC 1.4.11 Non-text Contrast https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html"
)
SRC_COLOUR_ALONE = (
    "WCAG 2.2 SC 1.4.1 Use of Color https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html"
)
SRC_COLOUR = "NN/g, using color to enhance design https://www.nngroup.com/articles/color-enhance-design/"
SRC_HIERARCHY = "NN/g, visual hierarchy https://www.nngroup.com/articles/visual-hierarchy-ux-definition/"
SRC_TYPE = "NN/g, serif vs sans-serif on screens https://www.nngroup.com/articles/serif-vs-sans-serif-fonts-hd-screens/"
SRC_SLOP = "practice (anti-slop) https://ideatorlabs.github.io/design-maniac/anti-slop/#type.default-face"
SRC_TEXT_SIZE = "NN/g, usability for seniors https://www.nngroup.com/articles/usability-for-senior-citizens/"
_TEXT_SPACING = (
    "WCAG 2.2 SC 1.4.12 Text Spacing https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html"
)
SRC_SPACING = f"{_TEXT_SPACING}; {SRC_HIERARCHY}"
SRC_WHITESPACE = "NN/g, white space in form design https://www.nngroup.com/articles/form-design-white-space/"
SRC_DEPTH = "NN/g, flat design and signifiers https://www.nngroup.com/articles/flat-design/"
SRC_CLICKABLE = "NN/g, clickable elements https://www.nngroup.com/articles/clickable-elements/"
SRC_TARGET = "WCAG 2.2 SC 2.5.5 Target Size (Enhanced) https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html"
SRC_MOTION = "NN/g, animation duration https://www.nngroup.com/articles/animation-duration/"
SRC_REDUCED = (
    "WCAG 2.2 SC 2.3.3 Animation from Interactions "
    "https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html"
)
SRC_HEURISTIC = "starting heuristic (designmaniac.direction.HUE_HINTS; edit it)"
SRC_FONTS = "starting heuristic (designmaniac.direction.FONTS scores; edit it)"
SRC_DTCG = "DTCG 2025.10 https://www.designtokens.org/tr/2025.10/format/"
SRC_TESTING = "NN/g, how many test users https://www.nngroup.com/articles/how-many-test-users/"
SRC_FIRST = "NN/g, first impressions https://www.nngroup.com/articles/first-impressions-human-automaticity/"


@dataclass(frozen=True)
class Font:
    """An open-licence family in the catalogue (names only; no font files ship with this package)."""

    name: str
    cls: str  # humanist, geometric, grotesk, neo-grotesk, serif, slab, rounded, condensed, mono
    x_height: str  # large, medium, small
    tags: frozenset[str]

    @property
    def stack(self) -> list[str]:
        return [self.name, *FALLBACKS[self.cls]]


def _f(name: str, cls: str, x_height: str, tags: str) -> Font:
    return Font(name, cls, x_height, frozenset(tags.split()))


FALLBACKS: dict[str, list[str]] = {
    "humanist": ["Segoe UI", "Helvetica Neue", "sans-serif"],
    "geometric": ["Avenir Next", "Century Gothic", "sans-serif"],
    "grotesk": ["Helvetica Neue", "Segoe UI", "sans-serif"],
    "neo-grotesk": ["Helvetica Neue", "Segoe UI", "sans-serif"],
    "serif": ["Georgia", "Times New Roman", "serif"],
    "slab": ["Rockwell", "Georgia", "serif"],
    "rounded": ["Arial Rounded MT Bold", "Avenir Next", "sans-serif"],
    "condensed": ["Arial Narrow", "Avenir Next Condensed", "sans-serif"],
    "mono": ["SFMono-Regular", "Menlo", "Consolas", "monospace"],
}

#: Open-licence families with a classification, x-height and tone tags. Scores built on these tags are a
#: starting heuristic; test the pick with real content.
FONTS: list[Font] = [
    _f("Atkinson Hyperlegible", "humanist", "large", "legible friendly plain"),
    _f("Source Sans 3", "humanist", "large", "neutral formal plain"),
    _f("Noto Sans", "humanist", "large", "neutral formal global"),
    _f("Fira Sans", "humanist", "large", "technical neutral"),
    _f("Lexend", "humanist", "large", "legible friendly plain"),
    _f("Nunito Sans", "humanist", "large", "friendly warm"),
    _f("Figtree", "geometric", "large", "friendly modern clean"),
    _f("Outfit", "geometric", "medium", "modern friendly"),
    _f("Plus Jakarta Sans", "geometric", "medium", "modern polished"),
    _f("Sora", "geometric", "large", "modern technical"),
    _f("Space Grotesk", "grotesk", "medium", "technical quirky"),
    _f("Bricolage Grotesque", "grotesk", "medium", "expressive playful crafted"),
    _f("Hanken Grotesk", "grotesk", "large", "neutral clean"),
    _f("Schibsted Grotesk", "grotesk", "medium", "editorial neutral"),
    _f("Public Sans", "neo-grotesk", "large", "formal neutral civic plain"),
    _f("IBM Plex Sans", "neo-grotesk", "large", "technical formal"),
    _f("Instrument Sans", "neo-grotesk", "medium", "polished modern"),
    _f("Work Sans", "neo-grotesk", "large", "neutral friendly"),
    _f("Source Serif 4", "serif", "medium", "formal editorial legible"),
    _f("Literata", "serif", "large", "legible editorial warm"),
    _f("Newsreader", "serif", "medium", "editorial formal"),
    _f("Fraunces", "serif", "medium", "playful crafted warm expressive"),
    _f("Merriweather", "serif", "large", "legible formal warm"),
    _f("Zilla Slab", "slab", "medium", "crafted warm"),
    _f("Arvo", "slab", "medium", "crafted sturdy"),
    _f("Nunito", "rounded", "large", "playful friendly warm"),
    _f("Quicksand", "rounded", "medium", "playful soft"),
    _f("Varela Round", "rounded", "large", "friendly soft"),
    _f("Barlow Condensed", "condensed", "medium", "technical sturdy legible"),
    _f("Oswald", "condensed", "medium", "bold sturdy"),
    _f("Anton", "condensed", "small", "loud bold"),
    _f("JetBrains Mono", "mono", "large", "technical clean"),
    _f("IBM Plex Mono", "mono", "large", "formal technical"),
    _f("Source Code Pro", "mono", "large", "neutral"),
    _f("Space Mono", "mono", "medium", "crafted quirky"),
    _f("DM Mono", "mono", "medium", "polished"),
]
DEFAULT_FACES = ("inter", "roboto", "arial")

#: Words in ``market.differentiate_on`` that move an axis, and which way.
AXIS_WORDS: dict[str, tuple[str, int]] = {
    **dict.fromkeys(
        ("calm", "calmer", "quiet", "quieter", "softer", "gentler", "restrained"), ("energy", -1)
    ),
    **dict.fromkeys(
        ("loud", "louder", "bold", "bolder", "energetic", "vibrant", "livelier", "punchier"), ("energy", 1)
    ),
    **dict.fromkeys(("roomy", "roomier", "airy", "airier", "spacious", "lighter"), ("density", -1)),
    **dict.fromkeys(("dense", "denser", "compact", "tighter"), ("density", 1)),
    **dict.fromkeys(("warm", "warmer", "friendly", "friendlier", "human", "humane"), ("warmth", 1)),
    **dict.fromkeys(("cool", "cooler", "clinical", "neutral"), ("warmth", -1)),
    **dict.fromkeys(("crafted", "handmade", "hand-made", "editorial", "tactile", "textured"), ("craft", 1)),
    **dict.fromkeys(("polished", "sleek", "slick", "precise", "cleaner"), ("craft", -1)),
}
COLOUR_WORDS = ("colour", "color", "colours", "colors", "palette", "hue")
TYPE_WORDS = ("type", "typography", "typeface", "font", "fonts", "lettering")
SOFT_WORDS = ("slightly", "a bit", "a little", "somewhat")


@dataclass(frozen=True)
class Decision:
    """One design decision: what, the value, which brief fields it came from, and the source."""

    what: str
    value: str
    because: str
    source: str


@dataclass
class Direction:
    name: str
    slug: str
    axes: dict[str, int]
    tokens: dict[str, Any]
    rationale: list[Decision]
    summary: str = ""
    tradeoffs: list[str] = field(default_factory=list)
    validate: list[str] = field(default_factory=list)
    fonts: dict[str, str] = field(default_factory=dict)
    hue: float = 0.0
    shadow_style: str = ""


# --- colour helpers ---------------------------------------------------------------------------------------


def _hex(lightness: float, chroma: float, hue: float) -> str:
    """An sRGB hex for an OKLCH colour, reducing chroma (never hue or lightness) to stay in gamut."""
    return to_hex(from_oklch(lightness, _clip_chroma(lightness, chroma, hue), hue))


def _solve(hue: float, chroma: float, bg: str, ratio: float, light: bool = False) -> str:
    """The lightest (or, with ``light``, darkest) colour of this hue/chroma reaching ``ratio`` on ``bg``."""
    lo, hi = (0.0, 1.0)
    best = "#000000" if not light else "#ffffff"
    for _ in range(40):
        mid = (lo + hi) / 2
        cand = _hex(mid, chroma, hue)
        ok = contrast_ratio(cand, bg) >= ratio
        if light:
            if ok:
                best, hi = cand, mid
            else:
                lo = mid
        elif ok:
            best, lo = cand, mid
        else:
            hi = mid
    return best


def _hue_distance(a: float, b: float) -> float:
    d = abs(a - b) % 360
    return min(d, 360 - d)


def _circular_mean(hues: list[float]) -> float:
    import math

    x = sum(math.cos(math.radians(h)) for h in hues)
    y = sum(math.sin(math.radians(h)) for h in hues)
    return round(math.degrees(math.atan2(y, x)) % 360, 1)


def _colour_names(words: list[str]) -> list[str]:
    """Chromatic CSS colour names among ``words`` (e.g. 'blue' in 'warmer than the bank-blue portals')."""
    out = []
    for word in words:
        for part in word.split("-"):
            if part in NAMED_COLORS and part not in ("white", "black", "gray", "grey", "silver"):
                out.append(part)
    return out


def _convention_hues(brief: Brief) -> list[tuple[str, float]]:
    """Colour words named in ``market.conventions`` (any CSS colour name), with their hue."""
    found = []
    for text in brief.market.conventions:
        for word in re.findall(r"[a-z]+", text.lower()):
            if word in NAMED_COLORS and word not in ("white", "black", "gray", "grey", "silver"):
                _, chroma, hue = to_oklch(NAMED_COLORS[word])
                if chroma > 0.03:
                    found.append((word, hue))
    return found


# --- choosing ---------------------------------------------------------------------------------------------


@dataclass
class _Plan:
    """What a direction varies: its axes, hue handling and type variant, with reasons."""

    name: str
    slug: str
    axes: dict[str, int]
    reasons: dict[str, str]
    hue_shift: bool = False
    type_shift: bool = False
    notes: list[str] = field(default_factory=list)


def _limits(needs: Needs) -> dict[str, int]:
    return {"energy": needs.max_energy, "density": needs.max_density, "warmth": 5, "craft": needs.max_craft}


def _clamp(axis: str, value: int, needs: Needs) -> int:
    return max(1, min(_limits(needs)[axis], value))


def _base_axes(brief: Brief, needs: Needs) -> tuple[dict[str, int], dict[str, str]]:
    feel = brief.feel or {}
    axes, reasons = {}, {}
    for axis in AXES:
        raw = feel.get(axis)
        given = int(round(raw)) if isinstance(raw, (int, float)) else DEFAULT_FEEL[axis]
        value = _clamp(axis, given, needs)
        why = (
            f"feel.{axis} = {raw}"
            if raw is not None
            else f"feel.{axis} not set (default {DEFAULT_FEEL[axis]})"
        )
        if value != given:
            why += f"; held at {value} because {needs.why(axis)}"
        axes[axis], reasons[axis] = value, why
    return axes, reasons


def _plans(brief: Brief, needs: Needs, count: int) -> list[_Plan]:
    base, base_why = _base_axes(brief, needs)
    plans = [_Plan("close to category", "close-to-category", dict(base), dict(base_why))]

    diff = dict(base)
    why = {a: f"{base_why[a]} (unchanged)" for a in AXES}
    hue_shift = type_shift = False
    notes = []
    for i, phrase in enumerate(brief.market.differentiate_on):
        low = phrase.lower()
        field_ref = f"market.differentiate_on[{i}] = {phrase!r}"
        words = re.findall(r"[a-z-]+", low)
        step = 1 if any(s in low for s in SOFT_WORDS) else 2
        for word in words:
            if word in AXIS_WORDS:
                axis, sign = AXIS_WORDS[word]
                wanted = max(1, min(5, base[axis] + sign * step))
                diff[axis] = _clamp(axis, wanted, needs)
                why[axis] = f"{field_ref}: {base[axis]} → {diff[axis]}"
                if diff[axis] != wanted:
                    why[axis] += f" (held by {needs.why(axis)})"
                break
        if any(w in words for w in COLOUR_WORDS) or _colour_names(words):
            hue_shift = True
            notes.append(f"colour: {field_ref}")
        if any(w in words for w in TYPE_WORDS):
            type_shift = True
            notes.append(f"type: {field_ref}")
    if not brief.market.differentiate_on:
        target = 4 if base["warmth"] <= 3 else 2
        diff["warmth"] = target
        why["warmth"] = (
            f"market.differentiate_on not set: warmth moved {base['warmth']} → {target} as a default"
        )
        hue_shift = True
        notes.append("colour: market.differentiate_on not set, so the hue moves away from the category")
    plans.append(_Plan("differentiate", "differentiate", diff, why, hue_shift, type_shift, notes))

    stretch = dict(base)
    s_why = {a: f"{base_why[a]} (unchanged)" for a in AXES}
    for axis in ("energy", "craft"):
        wanted = base[axis] + 2
        stretch[axis] = _clamp(axis, wanted, needs)
        s_why[axis] = f"{base_why[axis]}; stretch pushes it to {stretch[axis]}"
        if stretch[axis] < min(wanted, 5):
            s_why[axis] += f", held by {needs.why(axis)}"
    plans.append(_Plan("stretch", "stretch", stretch, s_why, type_shift=True))
    return plans[:count]


def _base_hue(brief: Brief) -> tuple[float, float | None, str, str]:
    """(hue, chroma or None, because, source)."""
    if brief.brand.colors:
        c = parse_color(brief.brand.colors[0])
        _, chroma, hue = to_oklch(c)
        return (
            round(hue, 1),
            chroma,
            f"brand.colors[0] = {brief.brand.colors[0]!r}",
            "the brief's brand colour",
        )
    hits = [(w, HUE_HINTS[w]) for w in brief.brand.personality if w in HUE_HINTS]
    if hits:
        words = ", ".join(w for w, _ in hits)
        return (
            _circular_mean([h for _, h in hits]),
            None,
            f"brand.personality ({words}) via HUE_HINTS",
            SRC_HEURISTIC,
        )
    return DEFAULT_HUE, None, "brand.colors and brand.personality give no hue; default", SRC_HEURISTIC


def _shifted_hue(base: float, brief: Brief) -> tuple[float, str]:
    avoid = [base] + [h for _, h in _convention_hues(brief)]
    best, best_d = base, -1.0
    for step in range(4, 21):  # 60° … 300° away, in 15° steps
        cand = (base + step * 15) % 360
        d = min(_hue_distance(cand, a) for a in avoid)
        if d > best_d + 1e-9:
            best, best_d = cand, d
    named = ", ".join(w for w, _ in _convention_hues(brief))
    why = f"moved away from {base:.0f}°" + (
        f" and the category's {named} (market.conventions)" if named else ""
    )
    return best, why


def _pick_button(hue: float, chroma: float, floor: float, energy: int, ink: str) -> tuple[str, str, str]:
    """(background, text, scale step) for a filled button of this hue reaching ``floor``."""
    scale = palette(_hex(0.6, chroma, hue))
    if energy >= 4:
        for step in ("300", "400", "500"):
            if contrast_ratio(ink, scale[step]) >= floor:
                return scale[step], ink, step
    for step in ("500", "600", "700", "800", "900", "950"):
        if contrast_ratio("#ffffff", scale[step]) >= floor:
            return scale[step], "#ffffff", step
    return scale["950"], "#ffffff", "950"  # pragma: no cover - 950 always clears 7:1 with white


def _score_body(f: Font, tone: dict[str, int], axes: dict[str, int], needs: Needs) -> float:
    if f.cls in ("condensed", "mono"):
        return -99
    s = {"large": 1.0, "medium": 0.5, "small": -5.0}[f.x_height]
    if needs.text_px >= 18 or needs.plain_language:
        s += {"large": 2, "medium": 0, "small": -5}[f.x_height] + (3 if "legible" in f.tags else 0)
    if tone["formality"] >= 4 and f.tags & {"formal", "neutral", "civic"}:
        s += 2
    if tone["formality"] <= 2 and f.tags & {"friendly", "playful", "warm"}:
        s += 2
    if tone["humor"] >= 4 and "playful" in f.tags:
        s += 2
    if tone["humor"] <= 2 and "playful" in f.tags:
        s -= 2
    if axes["density"] >= 4 and "technical" in f.tags:
        s += 1
    if needs.familiar and f.tags & {"neutral", "plain"}:
        s += 1
    if f.cls in ("serif", "slab") and axes["craft"] < 4:
        s -= 2
    if f.cls == "rounded" and tone["formality"] >= 4:
        s -= 3
    return s


def _score_display(f: Font, body: Font, tone: dict[str, int], axes: dict[str, int], needs: Needs) -> float:
    if f.cls == "mono":
        return -99
    e, c = axes["energy"], axes["craft"]
    s = 0.0
    if e >= 4 and tone["humor"] >= 4 and f.cls in ("rounded", "geometric"):
        s += 3
    if e >= 4 and f.cls == "condensed":
        s += 2
    if tone["formality"] >= 4 and e <= 3 and f.cls == "serif":
        s += 3
    if tone["formality"] >= 4 and f.cls == "neo-grotesk":
        s += 1
    if c >= 4 and f.tags & {"crafted", "expressive"}:
        s += 3
    if c >= 4 and f.cls == "slab":
        s += 1
    if tone["humor"] >= 4 and "playful" in f.tags:
        s += 2
    if tone["humor"] <= 2 and "playful" in f.tags:
        s -= 2
    if axes["density"] >= 4 and f.tags & {"technical", "sturdy"}:
        s += 1
    if c <= 2 and e <= 2 and f == body:
        s += 3
    if needs.familiar and f == body:
        s += 2
    if needs.text_px >= 18:
        s += {"large": 1, "medium": 0, "small": -4}[f.x_height] - (2 if f.cls == "condensed" else 0)
    if f.cls == "rounded" and tone["formality"] >= 4:
        s -= 3
    return s


def _score_mono(f: Font, tone: dict[str, int], axes: dict[str, int]) -> float:
    if f.cls != "mono":
        return -99
    s = 0.0
    if axes["craft"] >= 4 and "crafted" in f.tags:
        s += 2
    if tone["formality"] >= 4 and "formal" in f.tags:
        s += 2
    if axes["craft"] <= 3 and "technical" in f.tags:
        s += 1
    return s


def _best(scored: list[tuple[float, int, Font]]) -> Font:
    return max(scored, key=lambda t: (t[0], -t[1]))[2]


def _kept_font(brief: Brief) -> str | None:
    known = {f.name.lower(): f.name for f in FONTS} | {"inter": "Inter", "roboto": "Roboto", "arial": "Arial"}
    for item in brief.brand.must_keep:
        low = item.lower()
        for key, name in known.items():
            if re.search(rf"\b{re.escape(key)}\b", low):
                return name
    return None


def _fonts(
    brief: Brief, tone: dict[str, int], axes: dict[str, int], needs: Needs, shift: bool, avoid_cls: str | None
) -> tuple[list[str], list[str], list[str], dict[str, str]]:
    order = list(enumerate(FONTS))
    body = _best([(_score_body(f, tone, axes, needs), i, f) for i, f in order])
    display_pool = [(_score_display(f, body, tone, axes, needs), i, f) for i, f in order]
    if shift and avoid_cls:
        display_pool = [t for t in display_pool if t[2].cls != avoid_cls] or display_pool
    display = _best(display_pool)
    mono = _best([(_score_mono(f, tone, axes), i, f) for i, f in order])
    names = {"display": display.name, "body": body.name, "mono": mono.name, "display_cls": display.cls}
    body_stack = body.stack
    kept = _kept_font(brief)
    if kept:
        body_stack = [kept, *FALLBACKS["humanist"]]
        names["body"] = kept
    return display.stack, body_stack, mono.stack, names


# --- building one direction -------------------------------------------------------------------------------


def _ratio_for(density: int) -> float:
    return {1: 1.333, 2: 1.25, 3: 1.2, 4: 1.15, 5: 1.125}[density]


def _dim(value: float, unit: str = "px") -> dict[str, Any]:
    v = round(value, 3)
    return {"value": int(v) if float(v).is_integer() else v, "unit": unit}


def _ms(value: float) -> dict[str, Any]:
    return {"value": int(round(value / 10) * 10), "unit": "ms"}


def _build(brief: Brief, plan: _Plan, needs: Needs, ref_display_cls: str | None) -> Direction:
    axes = plan.axes
    e, d, w, c = axes["energy"], axes["density"], axes["warmth"], axes["craft"]
    tone = {k: int(round((brief.tone or {}).get(k, DEFAULT_TONE[k]))) for k in DEFAULT_TONE}
    tone_why = ", ".join(
        f"tone.{k} = {(brief.tone or {}).get(k, f'{DEFAULT_TONE[k]} (default)')}"
        for k in ("formality", "humor")
    )
    floor = needs.floor
    floor_why = needs.why("aaa") if needs.aaa else "users[*]: no AAA needs listed, so AA"
    decisions: list[Decision] = []

    def add(what: str, value: str, because: str, source: str) -> None:
        decisions.append(Decision(what, value, because, source))

    for axis in AXES:
        add(f"{axis} (feel axis)", str(axes[axis]), plan.reasons[axis], SRC_HIERARCHY)

    # colour ---------------------------------------------------------------------------------------------
    hue, brand_chroma, hue_why, hue_src = _base_hue(brief)
    accent_offset = {1: 30, 2: 40, 3: 150, 4: 170, 5: 180}[e]
    if plan.hue_shift and not brief.brand.colors:
        hue, shift_why = _shifted_hue(hue, brief)
        hue_why += f"; {shift_why} ({'; '.join(plan.notes) or 'differentiate'})"
    elif plan.hue_shift:
        accent_offset = (accent_offset + 90) % 360
        hue_why += "; brand colour kept, accent moved further (market.differentiate_on)"
    add("primary hue", f"{hue:.0f}° (OKLCH)", hue_why, hue_src)
    chroma = brand_chroma if brand_chroma is not None else 0.07 + 0.035 * (e - 1)
    neutral_hue, neutral_chroma = {
        1: (250.0, 0.014),
        2: (250.0, 0.007),
        3: (hue, 0.004),
        4: (70.0, 0.010),
        5: (65.0, 0.018),
    }[w]
    canvas = _hex(0.965 if c >= 4 else 0.985, neutral_chroma, neutral_hue)
    surface = "#ffffff" if w <= 3 else _hex(0.995, neutral_chroma * 0.6, neutral_hue)
    darker_bg = canvas if contrast_ratio("#000000", canvas) < contrast_ratio("#000000", surface) else surface
    ink = _hex(0.2, neutral_chroma * 2, neutral_hue)
    if contrast_ratio(ink, darker_bg) < floor + 0.5:
        ink = _solve(neutral_hue, neutral_chroma * 2, darker_bg, floor + 0.5)
    muted = _solve(neutral_hue, neutral_chroma * 2.5, darker_bg, floor + 0.2)
    line = _hex(0.9, neutral_chroma * 1.5, neutral_hue)
    line_strong = _solve(neutral_hue, neutral_chroma * 2, surface, 3.2)
    add(
        "neutrals",
        f"canvas {canvas}, surface {surface}, ink {ink}, muted {muted}",
        f"feel.warmth = {w} tints the greys; muted text solved to {floor:g}:1 ({floor_why})",
        SRC_COLOUR,
    )
    primary, on_primary, step = (
        (brief.brand.colors[0].lower(), "", "brand") if brief.brand.colors else ("", "", "")
    )
    if primary:
        best_text = max(("#ffffff", ink), key=lambda t: contrast_ratio(t, primary))
        if contrast_ratio(best_text, primary) >= floor:
            on_primary = best_text
        else:
            primary = ""
    if not primary:
        primary, on_primary, step = _pick_button(hue, chroma, floor, e, ink)
    add(
        "primary (buttons, links)",
        f"{primary} with {on_primary} text, {contrast_ratio(on_primary, primary):.2f}:1 (scale step {step})",
        f"feel.energy = {e} sets chroma {chroma:.3f}; text floor {floor:g}:1 from {floor_why}",
        SRC_CONTRAST,
    )
    accent_hue = (hue + accent_offset) % 360
    accent, on_accent, _ = _pick_button(accent_hue, 0.05 + 0.04 * (e - 1), floor, e, ink)
    add(
        "accent",
        f"{accent} at {accent_hue:.0f}° ({'analogous' if accent_offset < 90 else 'contrasting'})",
        f"feel.energy = {e}: calm briefs get a near hue, loud briefs a contrasting one",
        SRC_COLOUR,
    )
    states = {
        "good": _solve(180, 0.12, darker_bg, floor),
        "warn": _solve(75, 0.13, darker_bg, floor),
        "bad": _solve(35, 0.16, darker_bg, floor),
        "info": _solve(255, 0.13, darker_bg, floor),
    }
    state_why = needs.why("colour") or "users[*] (always)"
    add(
        "state colours",
        ", ".join(f"{k} {v}" for k, v in states.items()),
        f"{state_why}: hues sit apart on the blue–yellow axis most colour-blind people still see; "
        "always pair with an icon or word",
        SRC_COLOUR_ALONE,
    )
    focus = primary if contrast_ratio(primary, canvas) >= 3 else ink
    add("focus ring", focus, "users[*] (keyboard and switch users): 3:1 against the canvas", SRC_NONTEXT)
    add("text contrast floor", f"{floor:g}:1", floor_why, SRC_CONTRAST)

    # type -----------------------------------------------------------------------------------------------
    display_stack, body_stack, mono_stack, names = _fonts(
        brief, tone, axes, needs, plan.type_shift, ref_display_cls
    )
    add(
        "body font",
        names["body"],
        f"{tone_why}; text needs: {needs.why('text')}"
        + ("; brand.must_keep names it" if _kept_font(brief) else ""),
        f"{SRC_TYPE}; {SRC_FONTS}",
    )
    add(
        "display font",
        names["display"],
        f"{tone_why}; feel.energy = {e}, feel.craft = {c}"
        + ("; differentiate/stretch asks for a different type voice" if plan.type_shift else ""),
        f"{SRC_FONTS}; {SRC_SLOP}",
    )
    add("mono font", names["mono"], f"feel.craft = {c}; tone.formality = {tone['formality']}", SRC_FONTS)
    base_px = needs.text_px
    ratio = _ratio_for(d)
    sizes = {
        "sm": base_px / ratio,
        "base": base_px,
        "lg": base_px * ratio,
        "xl": base_px * ratio**2,
        "2xl": base_px * ratio**3,
        "3xl": base_px * ratio**4,
    }
    sizes = {k: max(round(v), 14 if needs.text_px < 18 else 16) for k, v in sizes.items()}
    add("base text size", f"{base_px}px", needs.why("text"), SRC_TEXT_SIZE)
    add(
        "type scale ratio",
        f"{ratio}",
        f"feel.density = {d}: denser screens use a tighter scale",
        SRC_HIERARCHY,
    )
    lh_body = {1: 1.7, 2: 1.6, 3: 1.5, 4: 1.45, 5: 1.4}[d]
    if needs.text_px >= 17 or needs.plain_language:
        lh_body = max(lh_body, 1.5)
    add(
        "line height",
        f"body {lh_body}, headings 1.2",
        f"feel.density = {d}; {needs.why('text')}",
        SRC_SPACING,
    )
    display_weight = 800 if e >= 4 else 600 if tone["formality"] >= 4 else 700

    # shape, depth, space, motion ------------------------------------------------------------------------
    md = [2, 4, 8, 12, 16][w - 1]
    if c >= 4:
        md = max(0, md - 6)
    radius = {"sm": round(md / 2), "md": md, "lg": round(md * 1.5), "pill": 999}
    add(
        "radius",
        f"sm {radius['sm']}px, md {md}px, lg {radius['lg']}px",
        f"feel.warmth = {w}, feel.craft = {c}",
        SRC_HIERARCHY,
    )
    style = "hard" if c >= 4 and e >= 3 else "none" if c <= 2 and e <= 2 else "soft"
    border = 2 if c >= 4 else 1
    add("shadow style", style, f"feel.craft = {c}, feel.energy = {e}", SRC_DEPTH)
    add("border width", f"{border}px", f"feel.craft = {c}", SRC_DEPTH)
    steps = {
        1: [2, 3, 4, 6, 8, 12, 16, 24],
        2: [2, 3, 4, 6, 8, 12, 16, 24],
        3: [1, 2, 3, 4, 6, 8, 12, 16],
    }.get(d, [1, 2, 3, 4, 5, 6, 8, 12])
    add("spacing scale", "4px × " + ", ".join(map(str, steps)), f"feel.density = {d}", SRC_WHITESPACE)
    add("touch target", f"{needs.target_px}px", needs.why("target"), SRC_TARGET)
    fast, base_ms, slow = 80 + 15 * e, 140 + 30 * e, 220 + 60 * e
    ease = [0.2, 0, 0, 1] if e <= 2 else [0.2, 0.8, 0.2, 1] if e == 3 else [0.34, 1.4, 0.64, 1]
    add(
        "motion",
        f"{_ms(fast)['value']}/{_ms(base_ms)['value']}/{_ms(slow)['value']}ms, cubic-bezier{tuple(ease)}",
        f"feel.energy = {e}",
        SRC_MOTION,
    )
    add(
        "reduced motion",
        "under prefers-reduced-motion: no movement, fades only",
        "users[*] (applies to every user; some get motion sick)",
        SRC_REDUCED,
    )
    for i, t in enumerate(brief.trends):
        used = plan.slug == "stretch" or (plan.slug == "differentiate" and i % 2 == 0)
        add(
            f"trend: {t.name}",
            "leaned into" if used else "noted, not used here",
            f"trends[{i}].fit = {t.fit!r}",
            t.source or "the brief",
        )

    # tokens ---------------------------------------------------------------------------------------------
    ink_rgba = parse_color(ink)

    def shadow(
        x: float, y: float, blur: float, spread: float, alpha: float, alias: bool = False
    ) -> dict[str, Any]:
        colour: Any = "{color.ink}" if alias else dtcg_color(ink_rgba._replace(a=alpha))
        return {
            "color": colour,
            "offsetX": _dim(x),
            "offsetY": _dim(y),
            "blur": _dim(blur),
            "spread": _dim(spread),
        }

    shadows: dict[str, Any] = {"$type": "shadow"}
    if style == "hard":
        off = {3: 2, 4: 3, 5: 4}[e]
        shadows["rest"] = {"$value": shadow(off, off, 0, 0, 1, alias=True)}
        shadows["press"] = {"$value": shadow(1, 1, 0, 0, 1, alias=True)}
    elif style == "soft":
        shadows["rest"] = {"$value": shadow(0, 1, 3, 0, 0.08)}
        shadows["press"] = {"$value": {**shadow(0, 1, 2, 0, 0.12), "inset": True}}
    shadows["overlay"] = {"$value": shadow(0, 12, 32, -8, 0.18)}

    colors = {
        "canvas": canvas,
        "surface": surface,
        "ink": ink,
        "muted": muted,
        "line": line,
        "line-strong": line_strong,
        "primary": primary,
        "on-primary": on_primary,
        "accent": accent,
        "on-accent": on_accent,
        **states,
        "focus": focus,
    }
    if brief.brand.colors and brief.brand.colors[0].lower() != primary:
        colors["brand"] = brief.brand.colors[0].lower()
    scale = palette(_hex(0.6, chroma, hue))
    tokens: dict[str, Any] = {
        "$description": f"{brief.product.name}: {plan.name} direction (generated from a design brief)",
        "$extensions": {
            VENDOR_KEY: {
                "direction": plan.name,
                "axes": dict(axes),
                "brief": brief.product.name,
                "generator": "designmaniac direction",
            }
        },
        "color": {"$type": "color", **{k: {"$value": dtcg_color(v)} for k, v in colors.items()}},
        "palette": {"$type": "color", "primary": {k: {"$value": dtcg_color(v)} for k, v in scale.items()}},
        "font": {
            "$type": "fontFamily",
            "display": {"$value": display_stack},
            "body": {"$value": body_stack},
            "mono": {"$value": mono_stack},
        },
        "type": {
            "size": {"$type": "dimension", **{k: {"$value": _dim(v)} for k, v in sizes.items()}},
            "line-height": {"$type": "number", "body": {"$value": lh_body}, "heading": {"$value": 1.2}},
            "weight": {"$type": "fontWeight", "body": {"$value": 400}, "display": {"$value": display_weight}},
        },
        "typography": {
            "$type": "typography",
            "body": {
                "$value": {
                    "fontFamily": "{font.body}",
                    "fontSize": "{type.size.base}",
                    "fontWeight": "{type.weight.body}",
                    "letterSpacing": _dim(0),
                    "lineHeight": "{type.line-height.body}",
                }
            },
            "heading": {
                "$value": {
                    "fontFamily": "{font.display}",
                    "fontSize": "{type.size.2xl}",
                    "fontWeight": "{type.weight.display}",
                    "letterSpacing": _dim(0),
                    "lineHeight": "{type.line-height.heading}",
                }
            },
        },
        "radius": {"$type": "dimension", **{k: {"$value": _dim(v)} for k, v in radius.items()}},
        "border": {"width": {"$type": "dimension", "$value": _dim(border)}},
        "shadow": shadows,
        "space": {"$type": "dimension", **{str(i + 1): {"$value": _dim(4 * s)} for i, s in enumerate(steps)}},
        "size": {"$type": "dimension", "target": {"$value": _dim(needs.target_px)}},
        "motion": {
            "ease": {"$type": "cubicBezier", "$value": ease},
            "fast": {"$type": "duration", "$value": _ms(fast)},
            "base": {"$type": "duration", "$value": _ms(base_ms)},
            "slow": {"$type": "duration", "$value": _ms(slow)},
        },
    }
    problems = [f for f in validate(tokens) if f.severity == "error"]
    assert not problems, problems  # a generator bug, never the user's

    comps = ", ".join(x.name for x in brief.market.competitors[:3]) or "the category"
    tradeoffs = {
        "close-to-category": [
            f"familiar and low-risk: it will feel like {comps}, so people know how to use it",
            "the risk is blending in: the product has to stand out through content and service, not looks",
        ],
        "differentiate": [
            "stands apart where the brief asks it to ("
            + (", ".join(brief.market.differentiate_on) or "hue, warmth")
            + ")",
            f"must still read as a {brief.product.category or 'product of its category'} at first glance; "
            "test that",
        ],
        "stretch": [
            "the most memorable option; good for marketing pages and launch moments",
            "highest risk for everyday screens: keep working screens calmer than the marketing",
        ],
    }[plan.slug]
    primary_user = brief.users[0] if brief.users else None
    who = primary_user.who if primary_user and primary_user.who else "the primary users"
    devices = ", ".join(primary_user.devices) if primary_user and primary_user.devices else "their device"
    place = f" in the real context ({primary_user.context})" if primary_user and primary_user.context else ""
    checks = [
        f"show the specimen to 5 people like {who!r} and ask what kind of product it is "
        f"({SRC_FIRST.split(' https')[0]})",
        f"run the main task on the real device ({devices}){place}",
    ]
    if needs.aaa:
        checks.append(
            "check text at arm's length and, for outdoor use, in daylight; contrast here is 7:1 or more"
        )
    if needs.not_colour_alone:
        checks.append("check every state with a colour-blindness simulator; icons and words must carry it")
    if plan.slug != "close-to-category":
        checks.append("compare against the close-to-category direction in a preference test")
    summary = (
        f"{plan.name.capitalize()}: energy {e}, density {d}, warmth {w}, craft {c}; "
        f"{names['display']} over {names['body']}; primary {primary}; {style} depth; "
        f"{base_px}px text, {needs.target_px}px targets, {floor:g}:1 text contrast."
    )
    return Direction(
        name=plan.name,
        slug=plan.slug,
        axes=dict(axes),
        tokens=tokens,
        rationale=decisions,
        summary=summary,
        tradeoffs=tradeoffs,
        validate=checks,
        fonts={k: v for k, v in names.items() if k != "display_cls"},
        hue=hue,
        shadow_style=style,
    )


def directions(brief: Brief, count: int = 3) -> list[Direction]:
    """Up to three design directions for a brief (deterministic)."""
    if not 1 <= count <= 3:
        raise ValueError("count must be 1, 2 or 3")
    needs = user_needs(brief)
    out: list[Direction] = []
    first_cls: str | None = None
    for plan in _plans(brief, needs, count):
        direction = _build(brief, plan, needs, first_cls)
        if first_cls is None:
            first_cls = next(f.cls for f in FONTS if f.name == direction.fonts["display"])
        out.append(direction)
    return out


# --- writing ----------------------------------------------------------------------------------------------


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def rationale_markdown(direction: Direction, brief: Brief) -> str:
    """A readable rationale page: summary, decisions table, trade-offs and what to validate."""
    lines = [
        f"# {brief.product.name or 'Product'}: {direction.name}",
        "",
        direction.summary,
        "",
        f"Generated by `designmaniac direction` from `{brief.label}`. Every decision below names the brief "
        "field it "
        "came from. Heuristics are labelled; treat this as a starting point to test, not an answer.",
        "",
        "## Decisions",
        "",
        "| Decision | Value | Because | Source |",
        "| --- | --- | --- | --- |",
    ]
    for dec in direction.rationale:
        lines.append(
            f"| {_cell(dec.what)} | {_cell(dec.value)} | {_cell(dec.because)} | {_cell(dec.source)} |"
        )
    lines += ["", "## Trade-offs", ""]
    lines += [f"- {t}" for t in direction.tradeoffs]
    lines += ["", "## Validate with users", ""]
    lines += [f"- {v}" for v in direction.validate]
    lines += [
        "",
        "## Files",
        "",
        f"- `{direction.slug}.tokens.json`: the DTCG 2025.10 tokens ({SRC_DTCG.split(' https')[0]})",
        f"- `{direction.slug}.css`: the same tokens as CSS custom properties",
        f"- `{direction.slug}.html`: a specimen page built from the tokens",
        "",
    ]
    return "\n".join(lines)
