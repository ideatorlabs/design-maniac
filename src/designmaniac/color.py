"""Colour parsing, WCAG contrast and OKLab/OKLCH maths.

Everything here is plain Python with no dependencies. Colours are carried as :class:`RGBA` with sRGB
channels and alpha in the 0..1 range.

References:

- WCAG 2.2 relative luminance and contrast ratio: https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio
- OKLab by Björn Ottosson: https://bottosson.github.io/posts/oklab/
- CSS named colours: https://www.w3.org/TR/css-color-4/#named-colors
"""

from __future__ import annotations

import math
import re
from typing import NamedTuple

__all__ = [
    "NAMED_COLORS",
    "RGBA",
    "blend",
    "contrast_ratio",
    "from_oklab",
    "from_oklch",
    "in_gamut",
    "palette",
    "parse_color",
    "relative_luminance",
    "to_hex",
    "to_oklab",
    "to_oklch",
    "try_parse_color",
    "wcag_levels",
]


class RGBA(NamedTuple):
    """An sRGB colour with channels and alpha in 0..1."""

    r: float
    g: float
    b: float
    a: float = 1.0

    @property
    def hex(self) -> str:
        """Six-digit lowercase hex (alpha dropped)."""
        return to_hex(self)


# The full CSS Color 4 named colour list (148 names, including grey/gray spellings).
NAMED_COLORS: dict[str, str] = {
    "aliceblue": "#f0f8ff",
    "antiquewhite": "#faebd7",
    "aqua": "#00ffff",
    "aquamarine": "#7fffd4",
    "azure": "#f0ffff",
    "beige": "#f5f5dc",
    "bisque": "#ffe4c4",
    "black": "#000000",
    "blanchedalmond": "#ffebcd",
    "blue": "#0000ff",
    "blueviolet": "#8a2be2",
    "brown": "#a52a2a",
    "burlywood": "#deb887",
    "cadetblue": "#5f9ea0",
    "chartreuse": "#7fff00",
    "chocolate": "#d2691e",
    "coral": "#ff7f50",
    "cornflowerblue": "#6495ed",
    "cornsilk": "#fff8dc",
    "crimson": "#dc143c",
    "cyan": "#00ffff",
    "darkblue": "#00008b",
    "darkcyan": "#008b8b",
    "darkgoldenrod": "#b8860b",
    "darkgray": "#a9a9a9",
    "darkgreen": "#006400",
    "darkgrey": "#a9a9a9",
    "darkkhaki": "#bdb76b",
    "darkmagenta": "#8b008b",
    "darkolivegreen": "#556b2f",
    "darkorange": "#ff8c00",
    "darkorchid": "#9932cc",
    "darkred": "#8b0000",
    "darksalmon": "#e9967a",
    "darkseagreen": "#8fbc8f",
    "darkslateblue": "#483d8b",
    "darkslategray": "#2f4f4f",
    "darkslategrey": "#2f4f4f",
    "darkturquoise": "#00ced1",
    "darkviolet": "#9400d3",
    "deeppink": "#ff1493",
    "deepskyblue": "#00bfff",
    "dimgray": "#696969",
    "dimgrey": "#696969",
    "dodgerblue": "#1e90ff",
    "firebrick": "#b22222",
    "floralwhite": "#fffaf0",
    "forestgreen": "#228b22",
    "fuchsia": "#ff00ff",
    "gainsboro": "#dcdcdc",
    "ghostwhite": "#f8f8ff",
    "gold": "#ffd700",
    "goldenrod": "#daa520",
    "gray": "#808080",
    "green": "#008000",
    "greenyellow": "#adff2f",
    "grey": "#808080",
    "honeydew": "#f0fff0",
    "hotpink": "#ff69b4",
    "indianred": "#cd5c5c",
    "indigo": "#4b0082",
    "ivory": "#fffff0",
    "khaki": "#f0e68c",
    "lavender": "#e6e6fa",
    "lavenderblush": "#fff0f5",
    "lawngreen": "#7cfc00",
    "lemonchiffon": "#fffacd",
    "lightblue": "#add8e6",
    "lightcoral": "#f08080",
    "lightcyan": "#e0ffff",
    "lightgoldenrodyellow": "#fafad2",
    "lightgray": "#d3d3d3",
    "lightgreen": "#90ee90",
    "lightgrey": "#d3d3d3",
    "lightpink": "#ffb6c1",
    "lightsalmon": "#ffa07a",
    "lightseagreen": "#20b2aa",
    "lightskyblue": "#87cefa",
    "lightslategray": "#778899",
    "lightslategrey": "#778899",
    "lightsteelblue": "#b0c4de",
    "lightyellow": "#ffffe0",
    "lime": "#00ff00",
    "limegreen": "#32cd32",
    "linen": "#faf0e6",
    "magenta": "#ff00ff",
    "maroon": "#800000",
    "mediumaquamarine": "#66cdaa",
    "mediumblue": "#0000cd",
    "mediumorchid": "#ba55d3",
    "mediumpurple": "#9370db",
    "mediumseagreen": "#3cb371",
    "mediumslateblue": "#7b68ee",
    "mediumspringgreen": "#00fa9a",
    "mediumturquoise": "#48d1cc",
    "mediumvioletred": "#c71585",
    "midnightblue": "#191970",
    "mintcream": "#f5fffa",
    "mistyrose": "#ffe4e1",
    "moccasin": "#ffe4b5",
    "navajowhite": "#ffdead",
    "navy": "#000080",
    "oldlace": "#fdf5e6",
    "olive": "#808000",
    "olivedrab": "#6b8e23",
    "orange": "#ffa500",
    "orangered": "#ff4500",
    "orchid": "#da70d6",
    "palegoldenrod": "#eee8aa",
    "palegreen": "#98fb98",
    "paleturquoise": "#afeeee",
    "palevioletred": "#db7093",
    "papayawhip": "#ffefd5",
    "peachpuff": "#ffdab9",
    "peru": "#cd853f",
    "pink": "#ffc0cb",
    "plum": "#dda0dd",
    "powderblue": "#b0e0e6",
    "purple": "#800080",
    "rebeccapurple": "#663399",
    "red": "#ff0000",
    "rosybrown": "#bc8f8f",
    "royalblue": "#4169e1",
    "saddlebrown": "#8b4513",
    "salmon": "#fa8072",
    "sandybrown": "#f4a460",
    "seagreen": "#2e8b57",
    "seashell": "#fff5ee",
    "sienna": "#a0522d",
    "silver": "#c0c0c0",
    "skyblue": "#87ceeb",
    "slateblue": "#6a5acd",
    "slategray": "#708090",
    "slategrey": "#708090",
    "snow": "#fffafa",
    "springgreen": "#00ff7f",
    "steelblue": "#4682b4",
    "tan": "#d2b48c",
    "teal": "#008080",
    "thistle": "#d8bfd8",
    "tomato": "#ff6347",
    "turquoise": "#40e0d0",
    "violet": "#ee82ee",
    "wheat": "#f5deb3",
    "white": "#ffffff",
    "whitesmoke": "#f5f5f5",
    "yellow": "#ffff00",
    "yellowgreen": "#9acd32",
}

_HEX_RE = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$")
_FUNC_RE = re.compile(r"^(rgba?|hsla?)\(\s*(.*?)\s*\)$")
_NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?"
_NUM_RE = re.compile(rf"^({_NUM})(%|deg|grad|rad|turn)?$")


def _clamp01(x: float) -> float:
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def _split_args(body: str) -> tuple[list[str], str | None]:
    """Split function arguments in either comma or space syntax; returns (channels, alpha)."""
    if "," in body:
        parts = [p.strip() for p in body.split(",")]
        if len(parts) == 4:
            return parts[:3], parts[3]
        return parts, None
    alpha: str | None = None
    if "/" in body:
        body, _, alpha_part = body.partition("/")
        alpha = alpha_part.strip()
    return body.split(), alpha


def _number(token: str) -> tuple[float, str]:
    m = _NUM_RE.match(token.strip())
    if not m:
        raise ValueError(f"not a number: {token!r}")
    return float(m.group(1)), m.group(2) or ""


def _alpha(token: str | None) -> float:
    if token is None:
        return 1.0
    value, unit = _number(token)
    if unit == "%":
        value /= 100
    elif unit:
        raise ValueError(f"bad alpha: {token!r}")
    return _clamp01(value)


def _hue(token: str) -> float:
    value, unit = _number(token)
    if unit == "rad":
        value = math.degrees(value)
    elif unit == "grad":
        value *= 0.9
    elif unit == "turn":
        value *= 360
    elif unit not in ("", "deg"):
        raise ValueError(f"bad hue: {token!r}")
    return value % 360


def _hsl_to_rgb(h: float, s: float, light: float) -> tuple[float, float, float]:
    def channel(n: float) -> float:
        k = (n + h / 30) % 12
        a = s * min(light, 1 - light)
        return light - a * max(-1.0, min(k - 3, 9 - k, 1.0))

    return channel(0), channel(8), channel(4)


def parse_color(text: str) -> RGBA:
    """Parse a CSS colour: hex (3/4/6/8 digits), ``rgb()``/``rgba()``, ``hsl()``/``hsla()``, a named colour
    or ``transparent``. Raises :class:`ValueError` for anything else."""
    s = text.strip().lower()
    if s in NAMED_COLORS:
        s = NAMED_COLORS[s]
    if s == "transparent":
        return RGBA(0.0, 0.0, 0.0, 0.0)
    m = _HEX_RE.match(s)
    if m:
        digits = m.group(1)
        if len(digits) in (3, 4):
            digits = "".join(ch * 2 for ch in digits)
        vals = [int(digits[i : i + 2], 16) / 255 for i in range(0, len(digits), 2)]
        return RGBA(vals[0], vals[1], vals[2], vals[3] if len(vals) == 4 else 1.0)
    m = _FUNC_RE.match(s)
    if not m:
        raise ValueError(f"not a colour: {text!r}")
    kind, body = m.group(1), m.group(2)
    channels, alpha_token = _split_args(body)
    if len(channels) != 3:
        raise ValueError(f"not a colour: {text!r}")
    if kind.startswith("rgb"):
        rgb: list[float] = []
        for token in channels:
            value, unit = _number(token)
            if unit == "%":
                rgb.append(_clamp01(value / 100))
            elif unit == "":
                rgb.append(_clamp01(value / 255))
            else:
                raise ValueError(f"not a colour: {text!r}")
        return RGBA(rgb[0], rgb[1], rgb[2], _alpha(alpha_token))
    h = _hue(channels[0])
    sat, sat_unit = _number(channels[1])
    lig, lig_unit = _number(channels[2])
    if sat_unit not in ("", "%") or lig_unit not in ("", "%"):
        raise ValueError(f"not a colour: {text!r}")
    r, g, b = _hsl_to_rgb(h, _clamp01(sat / 100), _clamp01(lig / 100))
    return RGBA(_clamp01(r), _clamp01(g), _clamp01(b), _alpha(alpha_token))


def try_parse_color(text: str) -> RGBA | None:
    """Like :func:`parse_color` but returns ``None`` instead of raising."""
    try:
        return parse_color(text)
    except ValueError:
        return None


def _as_rgba(color: RGBA | str) -> RGBA:
    return parse_color(color) if isinstance(color, str) else color


def to_hex(color: RGBA | str) -> str:
    """Six-digit lowercase hex for a colour (alpha is ignored)."""
    c = _as_rgba(color)
    return "#" + "".join(f"{round(_clamp01(v) * 255):02x}" for v in (c.r, c.g, c.b))


def blend(fg: RGBA | str, bg: RGBA | str) -> RGBA:
    """Composite ``fg`` over ``bg`` (simple alpha "over" in sRGB, as browsers paint)."""
    f, b = _as_rgba(fg), _as_rgba(bg)
    a = f.a + b.a * (1 - f.a)
    if a == 0:
        return RGBA(0.0, 0.0, 0.0, 0.0)

    def mix(x: float, y: float) -> float:
        return (x * f.a + y * b.a * (1 - f.a)) / a

    return RGBA(mix(f.r, b.r), mix(f.g, b.g), mix(f.b, b.b), a)


def _linear(c: float) -> float:
    # WCAG 2.2 uses the sRGB threshold 0.04045.
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gamma(c: float) -> float:
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def relative_luminance(color: RGBA | str) -> float:
    """WCAG 2.x relative luminance of an opaque sRGB colour (alpha ignored)."""
    c = _as_rgba(color)
    return 0.2126 * _linear(c.r) + 0.7152 * _linear(c.g) + 0.0722 * _linear(c.b)


def contrast_ratio(fg: RGBA | str, bg: RGBA | str, backdrop: RGBA | str = "#ffffff") -> float:
    """WCAG contrast ratio between ``fg`` and ``bg``.

    A translucent background is first painted over ``backdrop`` (white unless given), then a translucent
    foreground is painted over that result, matching what a reader sees.
    """
    back = _as_rgba(backdrop)
    if back.a < 1:
        back = blend(back, RGBA(1.0, 1.0, 1.0, 1.0))
    b = blend(_as_rgba(bg), back)
    f = blend(_as_rgba(fg), b)
    l1, l2 = relative_luminance(f), relative_luminance(b)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def wcag_levels(ratio: float) -> dict[str, bool]:
    """Pass/fail for WCAG 2.2 AA and AAA, normal and large text (SC 1.4.3 and 1.4.6)."""
    return {
        "AA normal": ratio >= 4.5,
        "AA large": ratio >= 3.0,
        "AAA normal": ratio >= 7.0,
        "AAA large": ratio >= 4.5,
    }


# --- OKLab / OKLCH (Björn Ottosson's published matrices) -----------------------------------------------


def _cbrt(x: float) -> float:
    return math.copysign(abs(x) ** (1 / 3), x)


def to_oklab(color: RGBA | str) -> tuple[float, float, float]:
    """sRGB → OKLab ``(L, a, b)``."""
    c = _as_rgba(color)
    r, g, b = _linear(c.r), _linear(c.g), _linear(c.b)
    lng = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    med = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    sht = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = _cbrt(lng), _cbrt(med), _cbrt(sht)
    return (
        0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
    )


def _oklab_to_linear(lightness: float, a: float, b: float) -> tuple[float, float, float]:
    l_ = lightness + 0.3963377774 * a + 0.2158037573 * b
    m_ = lightness - 0.1055613458 * a - 0.0638541728 * b
    s_ = lightness - 0.0894841775 * a - 1.2914855480 * b
    lng, med, sht = l_**3, m_**3, s_**3
    return (
        +4.0767416621 * lng - 3.3077115913 * med + 0.2309699292 * sht,
        -1.2684380046 * lng + 2.6097574011 * med - 0.3413193965 * sht,
        -0.0041960863 * lng - 0.7034186147 * med + 1.7076147010 * sht,
    )


def from_oklab(lightness: float, a: float, b: float, alpha: float = 1.0) -> RGBA:
    """OKLab → sRGB (channels clamped to 0..1; use :func:`in_gamut` to check first)."""
    r, g, bl = _oklab_to_linear(lightness, a, b)
    return RGBA(
        _clamp01(_gamma(_clamp01(r))), _clamp01(_gamma(_clamp01(g))), _clamp01(_gamma(_clamp01(bl))), alpha
    )


def to_oklch(color: RGBA | str) -> tuple[float, float, float]:
    """sRGB → OKLCH ``(L, C, h)`` with ``h`` in degrees 0..360."""
    lightness, a, b = to_oklab(color)
    chroma = math.hypot(a, b)
    hue = math.degrees(math.atan2(b, a)) % 360
    return lightness, chroma, hue


def from_oklch(lightness: float, chroma: float, hue: float, alpha: float = 1.0) -> RGBA:
    """OKLCH → sRGB (clamped)."""
    rad = math.radians(hue)
    return from_oklab(lightness, chroma * math.cos(rad), chroma * math.sin(rad), alpha)


def in_gamut(lightness: float, chroma: float, hue: float, eps: float = 1e-6) -> bool:
    """True when an OKLCH colour fits inside sRGB."""
    rad = math.radians(hue)
    rgb = _oklab_to_linear(lightness, chroma * math.cos(rad), chroma * math.sin(rad))
    return all(-eps <= v <= 1 + eps for v in rgb)


def _clip_chroma(lightness: float, chroma: float, hue: float) -> float:
    """Largest chroma <= ``chroma`` that is inside sRGB at this lightness and hue (binary search)."""
    if in_gamut(lightness, chroma, hue):
        return chroma
    lo, hi = 0.0, chroma
    for _ in range(40):
        mid = (lo + hi) / 2
        if in_gamut(lightness, mid, hue):
            lo = mid
        else:
            hi = mid
    return lo


_SCALE_11 = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"]


def palette(color: str, steps: int = 11, lightest: float = 0.97, darkest: float = 0.27) -> dict[str, str]:
    """A 50–950 scale from one colour, built in OKLCH.

    Lightness is spaced evenly from ``lightest`` to ``darkest``; hue and chroma come from the input, and
    chroma is reduced (never hue or lightness) wherever the colour would fall outside sRGB.
    With 11 steps the keys are the usual 50, 100 … 900, 950; other counts spread keys evenly over 50–950.
    """
    if steps < 2 or steps > 41:
        raise ValueError("steps must be between 2 and 41")
    _, chroma, hue = to_oklch(parse_color(color))
    if steps == 11:
        names = _SCALE_11
    else:
        names = [str(round((50 + i * 900 / (steps - 1)) / 10) * 10) for i in range(steps)]
        names[0], names[-1] = "50", "950"
    out: dict[str, str] = {}
    for i, name in enumerate(names):
        lightness = lightest + (darkest - lightest) * i / (steps - 1)
        c = _clip_chroma(lightness, chroma, hue)
        out[name] = to_hex(from_oklch(lightness, c, hue))
    return out
