"""Specimen pages: render any valid DTCG token document as one self-contained HTML page, plus a gallery.

The page looks for common roles (``color.canvas``, ``color.surface``, ``color.ink``, ``color.muted``,
``color.primary``/``on-primary``, ``color.accent``, ``color.good``/``warn``/``bad``/``info``,
``font.display``/``body``/``mono``, ``radius.*``, ``shadow.*``, ``motion.*``, ``type.size.*``) and falls
back to safe defaults when a role is missing. Pages use inline CSS only and the token font stacks, so they
make no network requests.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from html import escape
from typing import Any

from .color import RGBA, contrast_ratio, parse_color, to_hex
from .tokens import TokenError, _css_namer, _model, dtcg_to_rgba, to_css

__all__ = ["GalleryPage", "find_roles", "gallery", "specimen"]

ROLE_NAMES: dict[str, tuple[str, ...]] = {
    "canvas": ("canvas", "background", "bg", "page"),
    "surface": ("surface", "card", "panel"),
    "ink": ("ink", "text", "foreground", "fg"),
    "muted": ("muted", "text-muted", "subtle", "secondary-text"),
    "line": ("line", "border", "divider"),
    "line-strong": ("line-strong", "border-strong", "control-border"),
    "primary": ("primary", "brand", "action"),
    "on-primary": ("on-primary", "on-brand", "on-action"),
    "accent": ("accent", "secondary"),
    "on-accent": ("on-accent", "on-secondary"),
    "good": ("good", "success", "positive"),
    "warn": ("warn", "warning", "caution"),
    "bad": ("bad", "danger", "error", "negative"),
    "info": ("info", "notice"),
}


@dataclass
class _Roles:
    colors: dict[str, str]  # role -> CSS value (var() or literal)
    hexes: dict[str, str]  # role -> hex, for contrast notes
    found: dict[str, str]  # role -> token path that supplied it
    font: dict[str, str]
    dims: dict[str, str]
    shadow: dict[str, str]
    press: str
    sizes: list[tuple[str, str]]
    color_tokens: list[tuple[str, str, str]]  # (path, css var, hex)


def _best_text(bg: RGBA) -> str:
    return max(("#111111", "#ffffff"), key=lambda t: contrast_ratio(t, bg))


def find_roles(doc: Any, prefix: str = "dm") -> _Roles:
    """Map the roles a specimen needs onto tokens in ``doc`` (with fallbacks for missing ones)."""
    model, findings = _model(doc)
    errors = [f for f in findings if f.severity == "error"]
    if errors:
        raise TokenError("; ".join(f"{f.where}: {f.message}" for f in errors[:5]))
    namer = _css_namer(prefix)
    values = {p: model.token_value(p, []) for p in model.tokens}
    types = {p: model.type_of(p) for p in model.tokens}
    colors_by_path: dict[tuple[str, ...], RGBA] = {}
    for path, t in types.items():
        if t == "color":
            rgba = dtcg_to_rgba(values[path])
            if rgba is not None:
                colors_by_path[path] = rgba

    def lookup(kind: str, names: Sequence[str], group: str) -> tuple[str, ...] | None:
        for name in names:
            if (group, name) in types and types[(group, name)] == kind:
                return (group, name)
        for name in names:
            for path, t in types.items():
                if t == kind and path[-1] == name and path[0] != "palette":
                    return path
        return None

    colors: dict[str, str] = {}
    hexes: dict[str, str] = {}
    found: dict[str, str] = {}
    rgba_of: dict[str, RGBA] = {}

    def set_role(role: str, path: tuple[str, ...] | None, fallback: RGBA | str) -> None:
        if path is not None and path in colors_by_path:
            colors[role] = f"var({namer(path, 'color')})"
            rgba_of[role] = colors_by_path[path]
            found[role] = ".".join(path)
        else:
            rgba_of[role] = fallback if isinstance(fallback, RGBA) else parse_color(fallback)
            colors[role] = to_hex(rgba_of[role])
        hexes[role] = to_hex(rgba_of[role])

    def role(name: str) -> tuple[str, ...] | None:
        return lookup("color", ROLE_NAMES[name], "color")

    set_role("canvas", role("canvas"), "#ffffff")
    set_role("surface", role("surface"), rgba_of["canvas"])
    set_role("ink", role("ink"), _best_text(rgba_of["canvas"]))
    set_role("muted", role("muted"), rgba_of["ink"])
    light = contrast_ratio("#000000", rgba_of["canvas"]) > contrast_ratio("#ffffff", rgba_of["canvas"])
    set_role("line", role("line"), "#d6d6d6" if light else "#3a3a3a")
    strong = role("line-strong")
    if strong is None and contrast_ratio(rgba_of["line"], rgba_of["surface"]) >= 3:
        strong = role("line")
    set_role("line-strong", strong, rgba_of["muted"])
    set_role("primary", role("primary"), rgba_of["ink"])
    set_role("on-primary", role("on-primary"), _best_text(rgba_of["primary"]))
    set_role("accent", role("accent"), rgba_of["primary"])
    set_role("on-accent", role("on-accent"), _best_text(rgba_of["accent"]))
    for state in ("good", "warn", "bad", "info"):
        set_role(state, role(state), rgba_of["ink"])
    ring = "primary" if contrast_ratio(rgba_of["primary"], rgba_of["canvas"]) >= 3 else "ink"
    colors["focus"] = colors[ring]

    font: dict[str, str] = {}
    for name, fallback in (
        ("body", "system-ui, sans-serif"),
        ("display", ""),
        ("mono", "ui-monospace, monospace"),
    ):
        fpath = lookup("fontFamily", (name,), "font")
        if fpath is None and name == "body":
            fpath = next((p for p, t in types.items() if t == "fontFamily"), None)
        font[name] = f"var({namer(fpath, 'fontFamily')})" if fpath else fallback
    font["display"] = font["display"] or font["body"]

    dims: dict[str, str] = {}
    for key, group, name, fallback in (
        ("radius-sm", "radius", "sm", "4px"),
        ("radius-md", "radius", "md", "8px"),
        ("radius-lg", "radius", "lg", "12px"),
        ("radius-pill", "radius", "pill", "999px"),
        ("border", "border", "width", "1px"),
        ("target", "size", "target", "44px"),
        ("text", "size", "base", "16px"),
    ):
        dpath: tuple[str, ...] | None = (group, name) if key != "text" else ("type", "size", "base")
        if dpath is not None and types.get(dpath) != "dimension":
            dpath = None
        dims[key] = f"var({namer(dpath, 'dimension')})" if dpath else fallback
    for key, kind, path, fallback in (
        ("fast", "duration", ("motion", "fast"), "120ms"),
        ("base-ms", "duration", ("motion", "base"), "200ms"),
        ("ease", "cubicBezier", ("motion", "ease"), "ease-out"),
        ("leading", "number", ("type", "line-height", "body"), "1.5"),
    ):
        dims[key] = f"var({namer(path, kind)})" if types.get(path) == kind else fallback

    shadow: dict[str, str] = {}
    for name in ("rest", "press", "overlay"):
        path = ("shadow", name)
        shadow[name] = f"var({namer(path, 'shadow')})" if types.get(path) == "shadow" else ""
    shadow["overlay"] = shadow["overlay"] or shadow["rest"] or "none"
    press = "transform: translateY(1px);"
    rest_value = values.get(("shadow", "rest"))
    if isinstance(rest_value, dict) and shadow["press"]:
        hard = _num(rest_value.get("blur")) == 0 and not rest_value.get("inset")
        dx, dy = _num(rest_value.get("offsetX")), _num(rest_value.get("offsetY"))
        press_value = values.get(("shadow", "press"))
        if hard and (dx > 0 or dy > 0) and isinstance(press_value, dict):
            px, py = _num(press_value.get("offsetX")), _num(press_value.get("offsetY"))
            press = f"transform: translate({dx - px:g}px, {dy - py:g}px); box-shadow: {shadow['press']};"
        else:
            press = f"transform: translateY(1px); box-shadow: {shadow['press']};"

    sizes = [
        (path[-1], f"var({namer(path, 'dimension')})")
        for path, t in types.items()
        if t == "dimension" and path[:2] == ("type", "size")
    ]
    color_tokens = [(".".join(p), f"var({namer(p, 'color')})", to_hex(c)) for p, c in colors_by_path.items()][
        :48
    ]
    return _Roles(colors, hexes, found, font, dims, shadow, press, sizes, color_tokens)


def _num(dim: Any) -> float:
    if isinstance(dim, dict) and isinstance(dim.get("value"), (int, float)):
        return float(dim["value"]) * (16 if dim.get("unit") == "rem" else 1)
    return 0.0


_CSS = """
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--sp-canvas); color: var(--sp-ink); font-family: var(--sp-font-body);
  font-size: var(--sp-text); line-height: var(--sp-leading); }
:focus-visible { outline: 3px solid var(--sp-focus); outline-offset: 2px; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 32px 20px 64px; }
h1, h2, h3 { font-family: var(--sp-font-display); line-height: 1.15; margin: 0; }
h1 { font-size: 2.75em; }
h2 { font-size: 1.4em; margin: 48px 0 16px; }
h3 { font-size: 1.2em; margin-bottom: 8px; }
p { margin: 0; }
.muted { color: var(--sp-muted); }
.t-display { font-family: var(--sp-font-display); font-size: 2em; line-height: 1.15; }
.notes { max-width: 70ch; margin-top: 12px; color: var(--sp-muted); }
.notes p + p { margin-top: 8px; }
.mono { font-family: var(--sp-font-mono); font-variant-numeric: tabular-nums; }
.grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); }
.swatch { margin: 0; background: var(--sp-surface); color: var(--sp-ink); overflow: hidden;
  border: var(--sp-border) solid var(--sp-line); border-radius: var(--sp-radius-md); }
.swatch .fill { height: 64px; border-bottom: var(--sp-border) solid var(--sp-line); }
.swatch figcaption { padding: 10px 12px; font-size: 0.875em; overflow-wrap: anywhere; }
.swatch figcaption strong { display: block; }
.type-row { display: flex; gap: 16px; align-items: baseline; padding: 10px 0;
  border-bottom: var(--sp-border) solid var(--sp-line); }
.type-row .label { width: 110px; flex: none; font-size: 0.875em; color: var(--sp-muted); }
.row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
.btn { display: inline-flex; align-items: center; justify-content: center; min-height: var(--sp-target);
  padding: 0 20px; font: inherit; font-weight: 600; border-radius: var(--sp-radius-md); cursor: pointer;
  border: var(--sp-border) solid transparent;
  transition: transform var(--sp-fast) var(--sp-ease), box-shadow var(--sp-fast) var(--sp-ease); }
.btn-primary { background: var(--sp-primary); color: var(--sp-on-primary);
  box-shadow: var(--sp-shadow-rest); }
.btn-primary:active { __PRESS__ }
.btn-accent { background: var(--sp-accent); color: var(--sp-on-accent); }
.btn-secondary { background: var(--sp-surface); color: var(--sp-ink); border-color: var(--sp-line-strong); }
.btn-secondary:active { transform: translateY(1px); }
.btn-quiet { background: transparent; color: var(--sp-ink); text-decoration: underline;
  text-underline-offset: 3px; }
.card { background: var(--sp-surface); color: var(--sp-ink); max-width: 440px; padding: 20px;
  border: var(--sp-border) solid var(--sp-line); border-radius: var(--sp-radius-lg);
  box-shadow: var(--sp-shadow-rest); }
.card .actions { margin-top: 16px; }
.stats { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }
.stat { background: var(--sp-surface); color: var(--sp-ink); padding: 18px 20px;
  border: var(--sp-border) solid var(--sp-line); border-radius: var(--sp-radius-lg); }
.stat .value { font-family: var(--sp-font-display); font-size: 2.4em; font-variant-numeric: tabular-nums;
  line-height: 1.1; margin: 4px 0 8px; }
.stat .label { font-size: 0.875em; color: var(--sp-muted); }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; font-size: 0.875em;
  border-radius: var(--sp-radius-pill); background: var(--sp-surface); color: var(--sp-ink);
  border: var(--sp-border) solid var(--sp-line); }
.dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex: none; }
.dot-good { background: var(--sp-good); }
.dot-warn { background: var(--sp-warn); }
.dot-bad { background: var(--sp-bad); }
.dot-info { background: var(--sp-info); }
.status-good { color: var(--sp-good); background: var(--sp-surface); }
.status-bad { color: var(--sp-bad); background: var(--sp-surface); }
.stage { position: relative; min-height: 260px; overflow: hidden; border-radius: var(--sp-radius-lg);
  border: var(--sp-border) solid var(--sp-line); background: var(--sp-canvas); color: var(--sp-ink); }
.stage .backdrop { padding: 72px 20px 20px; }
.toast { position: absolute; top: 12px; left: 50%; transform: translateX(-50%); z-index: 3;
  display: flex; gap: 8px; align-items: center; padding: 10px 16px; border-radius: var(--sp-radius-md);
  background: var(--sp-ink); color: var(--sp-canvas); box-shadow: var(--sp-shadow-overlay);
  animation: sp-drop var(--sp-base-ms) var(--sp-ease) both; }
@keyframes sp-drop { from { opacity: 0; transform: translate(-50%, -8px); } }
.scrim { position: absolute; inset: 0; background: rgb(0 0 0 / 0.32); }
.sheet { position: absolute; left: 0; right: 0; bottom: 0; z-index: 2; padding: 20px;
  background: var(--sp-surface); color: var(--sp-ink); box-shadow: var(--sp-shadow-overlay);
  border-radius: var(--sp-radius-lg) var(--sp-radius-lg) 0 0; }
.sheet .row { margin-top: 14px; }
.field { display: grid; gap: 6px; max-width: 360px; }
.field label { font-weight: 600; }
.field input { font: inherit; min-height: var(--sp-target); padding: 0 12px;
  border-radius: var(--sp-radius-sm);
  background: var(--sp-surface); color: var(--sp-ink); border: var(--sp-border) solid var(--sp-line-strong); }
.field input:focus-visible { outline: 3px solid var(--sp-focus); outline-offset: 2px; }
.field .hint { font-size: 0.875em; color: var(--sp-muted); }
table { border-collapse: collapse; width: 100%; max-width: 720px; background: var(--sp-surface);
  color: var(--sp-ink); }
th, td { text-align: left; padding: 12px; border-bottom: var(--sp-border) solid var(--sp-line); }
th { font-size: 0.875em; font-weight: 600; color: var(--sp-muted); }
td.num { text-align: right; font-variant-numeric: tabular-nums; font-family: var(--sp-font-mono); }
footer { margin-top: 56px; font-size: 0.875em; color: var(--sp-muted); }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
@media (max-width: 640px) { h1 { font-size: 2em; } .type-row { flex-direction: column; gap: 4px; } }
"""


def _level(ratio: float) -> str:
    if ratio >= 7:
        return "AAA"
    if ratio >= 4.5:
        return "AA"
    if ratio >= 3:
        return "large text"
    return "decoration"


def specimen(doc: Any, title: str, notes: str = "", prefix: str = "dm") -> str:
    """A self-contained HTML page showing a token document's colours, type and components.

    ``notes`` (plain text, paragraphs split on blank lines) appear under the title. Raises
    :class:`~designmaniac.tokens.TokenError` when the document is not valid DTCG.
    """
    roles = find_roles(doc, prefix)
    sp_vars = {f"--sp-{k}": v for k, v in roles.colors.items()}
    sp_vars.update({f"--sp-font-{k}": v for k, v in roles.font.items()})
    sp_vars.update({f"--sp-{k}": v for k, v in roles.dims.items()})
    sp_vars.update({f"--sp-shadow-{k}": v or "none" for k, v in roles.shadow.items() if k != "press"})
    root = ":root {\n" + "".join(f"  {k}: {v};\n" for k, v in sp_vars.items()) + "}\n"
    css = to_css(doc, prefix=prefix) + root + _CSS.replace("__PRESS__", roles.press)
    canvas = roles.hexes["canvas"]
    css += "".join(f".sw-{i} {{ background: {var}; }}\n" for i, (_, var, _) in enumerate(roles.color_tokens))

    swatches = (
        "".join(
            f'<figure class="swatch"><div class="fill sw-{i}"></div><figcaption>'
            f'<strong>{escape(path)}</strong><span class="mono">{hexval}</span><br><span class="muted">'
            f"{contrast_ratio(hexval, canvas):.2f}:1 on canvas, "
            f"{_level(contrast_ratio(hexval, canvas))}</span>"
            "</figcaption></figure>"
            for i, (path, _, hexval) in enumerate(roles.color_tokens)
        )
        or '<p class="muted">No colour tokens in this document.</p>'
    )
    if roles.sizes:
        type_rows = "".join(
            f'<div class="type-row"><span class="label">{escape(name)}</span>'
            f'<span class="t-{i}">The quick brown fox, 1,240.00</span></div>'
            for i, (name, _) in enumerate(roles.sizes)
        )
        css += "".join(f".t-{i} {{ font-size: {var}; }}\n" for i, (_, var) in enumerate(roles.sizes))
    else:
        type_rows = (
            '<div class="type-row"><span class="label">Body</span>'
            "<span>The quick brown fox, 1,240.00</span></div>"
        )
    missing = [r for r in ("canvas", "ink", "primary", "surface") if r not in roles.found]
    missing_note = (
        f'<p class="muted">Roles not in the tokens (defaults shown): {escape(", ".join(missing))}.</p>'
        if missing
        else ""
    )
    notes_html = "".join(f"<p>{escape(p.strip())}</p>" for p in notes.split("\n\n") if p.strip())
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
{css}</style>
</head>
<body>
<div class="wrap">
<header>
<h1>{escape(title)}</h1>
<div class="notes">{notes_html}</div>
{missing_note}
</header>

<section aria-labelledby="colour"><h2 id="colour">Colour</h2>
<div class="grid">{swatches}</div></section>

<section aria-labelledby="type"><h2 id="type">Type</h2>
<div class="type-row"><span class="label">Display</span><span class="t-display">Today at a glance</span></div>
{type_rows}
<div class="type-row"><span class="label">Mono</span><span class="mono">1,240.00  08:45  #A1042</span></div>
</section>

<section aria-labelledby="buttons"><h2 id="buttons">Buttons</h2>
<div class="row"><button class="btn btn-primary" type="button">Save changes</button>
<button class="btn btn-accent" type="button">Share</button>
<button class="btn btn-secondary" type="button">Preview</button>
<button class="btn btn-quiet" type="button">Cancel</button></div></section>

<section aria-labelledby="card"><h2 id="card">Card</h2>
<article class="card"><h3>Weekly report</h3><p class="muted">Seven days of activity, ready to share with
the team.</p><div class="row actions"><button class="btn btn-primary" type="button">Open report</button>
<button class="btn btn-quiet" type="button">Not now</button></div></article></section>

<section aria-labelledby="stats"><h2 id="stats">Stats</h2>
<div class="stats">
<div class="stat"><p class="label">Done today</p><p class="value">128</p>
<span class="chip"><span class="dot dot-good" aria-hidden="true"></span>12% more than last Tuesday
</span></div>
<div class="stat"><p class="label">Open items</p><p class="value">4</p>
<span class="chip"><span class="dot dot-warn" aria-hidden="true"></span>2 waiting on you</span></div>
</div></section>

<section aria-labelledby="states"><h2 id="states">States</h2>
<div class="row">
<span class="chip"><span class="dot dot-good" aria-hidden="true"></span>Done</span>
<span class="chip"><span class="dot dot-warn" aria-hidden="true"></span>Needs a look</span>
<span class="chip"><span class="dot dot-bad" aria-hidden="true"></span>Failed</span>
<span class="chip"><span class="dot dot-info" aria-hidden="true"></span>New</span>
<span class="status-good">Saved</span>
<span class="status-bad">Could not save: retry</span>
</div></section>

<section aria-labelledby="overlays"><h2 id="overlays">Message and sheet</h2>
<div class="stage">
<div class="toast" role="status"><span class="dot dot-good" aria-hidden="true"></span>Changes saved</div>
<div class="backdrop"><p>A short message, then a sheet asking to confirm.</p></div>
<div class="scrim" aria-hidden="true"></div>
<div class="sheet" role="group" aria-labelledby="sheet-title">
<h3 id="sheet-title">Remove this item?</h3>
<p class="muted">It leaves the list now. You can add it back later.</p>
<div class="row"><button class="btn btn-primary" type="button">Remove item</button>
<button class="btn btn-secondary" type="button">Keep it</button></div>
</div>
</div></section>

<section aria-labelledby="form"><h2 id="form">Form field</h2>
<div class="field"><label for="email">Email</label>
<input id="email" type="email" autocomplete="email" placeholder="name@example.com">
<span class="hint">Tab into the field to see the focus ring.</span></div></section>

<section aria-labelledby="table"><h2 id="table">Table</h2>
<table><thead><tr><th scope="col">Item</th><th scope="col">Owner</th><th scope="col">Status</th>
<th scope="col">Total</th></tr></thead>
<tbody><tr><td class="mono">A1042</td><td>Asha</td>
<td><span class="chip"><span class="dot dot-good" aria-hidden="true"></span>Done</span></td>
<td class="num">1,240.00</td></tr></tbody></table></section>

<footer><p>Specimen generated by Design Maniac from a DTCG token file. Fonts come from local stacks; nothing
loads from the network.</p></footer>
</div>
</body>
</html>
"""


@dataclass
class GalleryPage:
    """One card in a gallery: a title, the link, a short summary and (optionally) its tokens for a preview."""

    title: str
    href: str
    summary: str = ""
    tokens: Any = None


_GALLERY_CSS = """
:root { --g-canvas: #f6f6f4; --g-surface: #ffffff; --g-ink: #15161a; --g-muted: #5a5d66; --g-line: #dedfe3; }
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--g-canvas); color: var(--g-ink); line-height: 1.5;
  font-family: "Avenir Next", "Segoe UI", "Helvetica Neue", sans-serif; }
:focus-visible { outline: 3px solid var(--g-ink); outline-offset: 3px; }
.wrap { max-width: 1200px; margin: 0 auto; padding: 40px 20px 64px; }
h1 { font-size: 40px; margin: 0 0 8px; line-height: 1.1; }
.lede { color: var(--g-muted); max-width: 64ch; margin: 0 0 32px; }
.cards { display: grid; gap: 20px; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  list-style: none; margin: 0; padding: 0; }
.card { display: block; height: 100%; text-decoration: none; overflow: hidden;
  background: var(--g-surface); color: var(--g-ink); border: 1px solid var(--g-line); border-radius: 16px;
  transition: transform 160ms ease; }
.card:hover { transform: translateY(-2px); }
.card .body { padding: 16px 18px 20px; }
.card h2 { font-size: 20px; margin: 0 0 6px; }
.card p { margin: 0; color: var(--g-muted); }
.preview { padding: 18px; display: flex; gap: 10px; align-items: center; }
.sample { display: inline-flex; align-items: center; min-height: 36px; padding: 0 14px; border-radius: 8px;
  font-weight: 600; font-size: 14px; }
.dots { display: flex; gap: 6px; margin-left: auto; }
.dots span { width: 18px; height: 18px; border-radius: 50%; border: 1px solid var(--g-line); }
@media (prefers-reduced-motion: reduce) { .card { transition: none; } }
"""


def gallery(pages: Sequence[GalleryPage], title: str = "Directions", lede: str = "") -> str:
    """One page linking several specimens as cards (with a colour preview when tokens are given)."""
    css = [_GALLERY_CSS]
    cards = []
    for i, page in enumerate(pages):
        preview = ""
        if page.tokens is not None:
            r = find_roles(page.tokens)
            h = r.hexes
            css.append(
                f".p-{i} {{ background: {h['canvas']}; color: {h['ink']}; }}\n"
                f".p-{i} .sample {{ background: {h['primary']}; color: {h['on-primary']}; }}\n"
                + "".join(
                    f".d-{i}-{k} {{ background: {h[k]}; }}\n" for k in ("canvas", "primary", "accent", "ink")
                )
            )
            dots = "".join(f'<span class="d-{i}-{k}"></span>' for k in ("canvas", "primary", "accent", "ink"))
            preview = (
                f'<div class="preview p-{i}"><span class="sample">Primary</span>'
                f'<span class="dots" aria-hidden="true">{dots}</span></div>'
            )
        cards.append(
            f'<li><a class="card" href="{escape(page.href)}">{preview}<div class="body">'
            f"<h2>{escape(page.title)}</h2><p>{escape(page.summary)}</p></div></a></li>"
        )
    lede_html = f'<p class="lede">{escape(lede)}</p>' if lede else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
{"".join(css)}</style>
</head>
<body>
<main class="wrap">
<h1>{escape(title)}</h1>
{lede_html}
<ul class="cards">
{"".join(cards)}
</ul>
</main>
</body>
</html>
"""
