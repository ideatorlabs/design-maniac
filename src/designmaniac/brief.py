"""The design-research brief: product, market, users, brand, tone, feel, trends and evidence.

A brief is a TOML file (``design-brief.toml``) or the same structure as JSON. :func:`check_brief` reports what
is missing or stale, and adds research nudges: what the users' context means for contrast, text size, targets,
density and energy, each with a public source.

TOML is read with the standard library's ``tomllib`` on Python 3.11+, and with a small built-in reader on 3.10
(:mod:`designmaniac._toml`), so there are no dependencies. JSON briefs work everywhere.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import _toml
from .findings import Finding, Severity

__all__ = [
    "AXES",
    "TONE_DIMENSIONS",
    "Brand",
    "Brief",
    "BriefError",
    "Competitor",
    "Evidence",
    "Market",
    "Needs",
    "Product",
    "Trend",
    "User",
    "brief_template",
    "check_brief",
    "load_brief",
    "parse_brief",
    "user_needs",
]

AXES = ("energy", "density", "warmth", "craft")
TONE_DIMENSIONS = ("humor", "formality", "respect", "enthusiasm")
FREQUENCIES = ("many times a day", "daily", "weekly", "occasional")
SESSIONS = ("seconds", "minutes", "hours")
TECH_COMFORT = ("low", "mid", "high")
STAGES = ("idea", "beta", "live")
PLATFORMS = ("web", "ios", "android", "desktop")
LOW_VISION = ("low vision", "low-vision", "visual impair", "partially sighted")
SECTIONS = ("product", "market", "users", "brand", "tone", "feel", "trends", "evidence", "constraints")

WCAG = "https://www.w3.org/WAI/WCAG22/Understanding/"
SRC_TONE = "NN/g, tone of voice dimensions https://www.nngroup.com/articles/tone-of-voice-dimensions/"
SRC_COMPETITORS = "NN/g, competitive usability evaluations https://www.nngroup.com/articles/competitive-usability-evaluations/"
SRC_INTERVIEWS = "NN/g, user interviews https://www.nngroup.com/articles/user-interviews/"
SRC_CALM = (
    "NN/g, aesthetic and minimalist design https://www.nngroup.com/articles/aesthetic-minimalist-design/"
)
SRC_AAA = f"WCAG 2.2 SC 1.4.6 Contrast (Enhanced) {WCAG}contrast-enhanced.html"
SRC_SENIORS = "NN/g, usability for seniors https://www.nngroup.com/articles/usability-for-senior-citizens/"
SRC_TARGET = f"WCAG 2.2 SC 2.5.5 Target Size (Enhanced) {WCAG}target-size-enhanced.html"
SRC_COLOUR = f"WCAG 2.2 SC 1.4.1 Use of Color {WCAG}use-of-color.html"
SRC_COGA = "W3C, Making Content Usable for People with Cognitive and Learning Disabilities https://www.w3.org/TR/coga-usable/"
SRC_FAMILIAR = "NN/g, the end of web design (users prefer familiar patterns) https://www.nngroup.com/articles/end-of-web-design/"
SRC_GLANCE = "NN/g heuristic 7, flexibility and efficiency of use https://www.nngroup.com/articles/ten-usability-heuristics/"
SRC_SOURCES = (
    "NN/g, user interviews (keep claims tied to evidence) https://www.nngroup.com/articles/user-interviews/"
)


class BriefError(ValueError):
    """The brief file cannot be read or has the wrong shape."""


@dataclass
class Product:
    name: str = ""
    one_liner: str = ""
    category: str = ""
    platforms: list[str] = field(default_factory=list)
    stage: str = ""


@dataclass
class Competitor:
    name: str = ""
    url: str = ""
    notes: str = ""


@dataclass
class Market:
    regions: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    competitors: list[Competitor] = field(default_factory=list)
    conventions: list[str] = field(default_factory=list)
    differentiate_on: list[str] = field(default_factory=list)


@dataclass
class User:
    who: str = ""
    age_range: str = ""
    tech_comfort: str = ""
    context: str = ""
    frequency: str = ""
    session: str = ""
    devices: list[str] = field(default_factory=list)
    accessibility: list[str] = field(default_factory=list)
    goals: list[str] = field(default_factory=list)
    pains: list[str] = field(default_factory=list)

    @property
    def min_age(self) -> int | None:
        m = re.search(r"\d+", self.age_range)
        return int(m.group(0)) if m else None

    def mentions(self, *words: str) -> bool:
        """True when any of ``words`` appears in this user's context, accessibility needs or pains."""
        text = " ".join([self.context, *self.accessibility, *self.pains]).lower()
        return any(w in text for w in words)


@dataclass
class Brand:
    colors: list[str] = field(default_factory=list)
    must_keep: list[str] = field(default_factory=list)
    personality: list[str] = field(default_factory=list)


@dataclass
class Trend:
    name: str = ""
    fit: str = ""
    source: str = ""
    checked: str = ""


@dataclass
class Evidence:
    claim: str = ""
    source: str = ""
    checked: str = ""


@dataclass
class Brief:
    product: Product = field(default_factory=Product)
    market: Market = field(default_factory=Market)
    users: list[User] = field(default_factory=list)
    brand: Brand = field(default_factory=Brand)
    tone: dict[str, Any] | None = None
    feel: dict[str, Any] | None = None
    trends: list[Trend] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    path: str = ""
    unknown: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return Path(self.path).name if self.path else "brief"


# --- reading ----------------------------------------------------------------------------------------------


def _text(value: Any, where: str) -> str:
    if value is None:
        return ""
    if isinstance(value, (_dt.date, _dt.datetime)):
        return value.isoformat()[:10]
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BriefError(f"{where} must be text")
    return str(value).strip()


def _texts(value: Any, where: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if not isinstance(value, list):
        raise BriefError(f"{where} must be a list of text")
    return [t for i, v in enumerate(value) if (t := _text(v, f"{where}[{i}]"))]


def _table(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key) or {}
    if not isinstance(value, dict):
        raise BriefError(f"[{key}] must be a table")
    return value


def _tables(data: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = data.get(key) or []
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise BriefError(f"[[{key}]] must be a list of tables")
    return value


def _scores(data: dict[str, Any], key: str, names: tuple[str, ...]) -> dict[str, Any] | None:
    if key not in data:
        return None
    table = _table(data, key)
    out: dict[str, Any] = {}
    for name in names:
        if name in table:
            value = table[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise BriefError(f"{key}.{name} must be a number from 1 to 5")
            out[name] = value
    return out


def parse_brief(data: dict[str, Any], path: str = "") -> Brief:
    """Build a :class:`Brief` from parsed TOML/JSON data. Raises :class:`BriefError` on a wrong shape."""
    if not isinstance(data, dict):
        raise BriefError("a brief must be a table/object at the top level")
    p = _table(data, "product")
    m = _table(data, "market")
    b = _table(data, "brand")
    competitors = [
        Competitor(
            _text(c.get("name"), f"market.competitors[{i}].name"),
            _text(c.get("url"), f"market.competitors[{i}].url"),
            _text(c.get("notes"), f"market.competitors[{i}].notes"),
        )
        for i, c in enumerate(_tables(m, "competitors"))
    ]
    users = []
    for i, u in enumerate(_tables(data, "users")):
        w = f"users[{i}]"
        users.append(
            User(
                who=_text(u.get("who"), f"{w}.who"),
                age_range=_text(u.get("age_range"), f"{w}.age_range"),
                tech_comfort=_text(u.get("tech_comfort"), f"{w}.tech_comfort").lower(),
                context=_text(u.get("context"), f"{w}.context"),
                frequency=_text(u.get("frequency"), f"{w}.frequency").lower(),
                session=_text(u.get("session"), f"{w}.session").lower(),
                devices=_texts(u.get("devices"), f"{w}.devices"),
                accessibility=_texts(u.get("accessibility"), f"{w}.accessibility"),
                goals=_texts(u.get("goals"), f"{w}.goals"),
                pains=_texts(u.get("pains"), f"{w}.pains"),
            )
        )
    trends = [
        Trend(
            _text(t.get("name"), f"trends[{i}].name"),
            _text(t.get("fit"), f"trends[{i}].fit"),
            _text(t.get("source"), f"trends[{i}].source"),
            _text(t.get("checked"), f"trends[{i}].checked"),
        )
        for i, t in enumerate(_tables(data, "trends"))
    ]
    evidence = [
        Evidence(
            _text(e.get("claim"), f"evidence[{i}].claim"),
            _text(e.get("source"), f"evidence[{i}].source"),
            _text(e.get("checked"), f"evidence[{i}].checked"),
        )
        for i, e in enumerate(_tables(data, "evidence"))
    ]
    constraints = data.get("constraints") or {}
    items = _texts(
        constraints.get("items") if isinstance(constraints, dict) else constraints, "constraints.items"
    )
    return Brief(
        product=Product(
            name=_text(p.get("name"), "product.name"),
            one_liner=_text(p.get("one_liner"), "product.one_liner"),
            category=_text(p.get("category"), "product.category"),
            platforms=[x.lower() for x in _texts(p.get("platforms"), "product.platforms")],
            stage=_text(p.get("stage"), "product.stage").lower(),
        ),
        market=Market(
            regions=_texts(m.get("regions"), "market.regions"),
            languages=_texts(m.get("languages"), "market.languages"),
            competitors=competitors,
            conventions=_texts(m.get("conventions"), "market.conventions"),
            differentiate_on=_texts(m.get("differentiate_on"), "market.differentiate_on"),
        ),
        users=users,
        brand=Brand(
            colors=_texts(b.get("colors"), "brand.colors"),
            must_keep=_texts(b.get("must_keep"), "brand.must_keep"),
            personality=[x.lower() for x in _texts(b.get("personality"), "brand.personality")],
        ),
        tone=_scores(data, "tone", TONE_DIMENSIONS),
        feel=_scores(data, "feel", AXES),
        trends=trends,
        evidence=evidence,
        constraints=items,
        path=path,
        unknown=[k for k in data if k not in SECTIONS],
    )


def _toml_loads(text: str) -> dict[str, Any]:
    if sys.version_info >= (3, 11):
        import tomllib

        return tomllib.loads(text)
    return _toml.loads(text)  # pragma: no cover - Python 3.10 (the reader is tested on every version)


def load_brief(path: str | Path) -> Brief:
    """Read a brief from a ``.toml`` or ``.json`` file."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise BriefError(f"cannot read {p}: {exc.strerror or exc}") from exc
    try:
        data = json.loads(text) if p.suffix.lower() == ".json" else _toml_loads(text)
    except (ValueError, json.JSONDecodeError) as exc:
        raise BriefError(
            f"{p} is not valid {'JSON' if p.suffix.lower() == '.json' else 'TOML'}: {exc}"
        ) from exc
    return parse_brief(data, str(p))


# --- what the users need ----------------------------------------------------------------------------------


@dataclass
class Needs:
    """Limits the users put on a design, each with the brief fields that caused it."""

    aaa: bool = False
    text_px: int = 16
    target_px: int = 44
    max_energy: int = 5
    max_density: int = 5
    max_craft: int = 5
    not_colour_alone: bool = False
    plain_language: bool = False
    familiar: bool = False
    reasons: dict[str, list[str]] = field(default_factory=dict)

    def because(self, need: str, why: str) -> None:
        self.reasons.setdefault(need, [])
        if why not in self.reasons[need]:
            self.reasons[need].append(why)

    def why(self, need: str) -> str:
        return "; ".join(self.reasons.get(need, []))

    @property
    def floor(self) -> float:
        """The text contrast floor: 7:1 when users need AAA, else 4.5:1."""
        return 7.0 if self.aaa else 4.5


def _daily(u: User) -> bool:
    return u.frequency in ("many times a day", "daily")


def user_needs(brief: Brief) -> Needs:
    """The strictest limits across all users (the design has to work for every listed user)."""
    n = Needs()
    for i, u in enumerate(brief.users):
        w = f"users[{i}]"
        age = u.min_age
        if age is not None and age >= 60:
            n.aaa, n.text_px, n.max_density = True, 18, min(n.max_density, 3)
            for need in ("aaa", "text", "density"):
                n.because(need, f"{w}.age_range = {u.age_range!r}")
        if u.mentions(*LOW_VISION):
            n.aaa, n.text_px, n.max_density = True, 18, min(n.max_density, 3)
            for need in ("aaa", "text", "density"):
                n.because(need, f"{w}.accessibility mentions low vision")
        if u.mentions("outdoor", "sunlight", "glare"):
            n.aaa, n.target_px = True, 48
            n.because("aaa", f"{w}.context = {u.context!r}")
            n.because("target", f"{w}.context = {u.context!r}")
        if u.mentions("glove"):
            n.target_px = 48
            n.because("target", f"{w} mentions gloves")
        if u.mentions("motor", "tremor", "dexterity"):
            n.target_px = max(n.target_px, 44)
            n.because("target", f"{w}.accessibility mentions motor needs")
        if u.mentions(
            "colour blind", "color blind", "colour-blind", "color-blind", "colour vision", "color vision"
        ):
            n.not_colour_alone = True
            n.because("colour", f"{w}.accessibility mentions colour blindness")
        if u.mentions("cognitive", "dyslexia", "learning", "memory"):
            n.max_density, n.max_energy, n.plain_language = min(n.max_density, 3), min(n.max_energy, 3), True
            n.text_px = max(n.text_px, 17)
            for need in ("density", "energy", "text"):
                n.because(need, f"{w}.accessibility mentions cognitive needs")
        if u.tech_comfort == "low":
            n.familiar, n.max_craft = True, min(n.max_craft, 3)
            n.text_px = max(n.text_px, 17)
            n.because("craft", f"{w}.tech_comfort = 'low'")
            n.because("text", f"{w}.tech_comfort = 'low'")
        if _daily(u):
            n.max_energy = min(n.max_energy, 3)
            n.because("energy", f"{w}.frequency = {u.frequency!r}")
        if u.session == "seconds":
            n.max_energy = min(n.max_energy, 3)
            n.because("energy", f"{w}.session = 'seconds'")
        if "on the move" in u.context.lower():
            n.text_px = max(n.text_px, 17)
            n.because("text", f"{w}.context = {u.context!r}")
    if not n.reasons.get("target"):
        n.because("target", "users[*]: no special context, so 44px (WCAG 2.5.5)")
    if not n.reasons.get("text"):
        n.because("text", "users[*]: no age or vision needs listed, so 16px")
    return n


# --- checks -----------------------------------------------------------------------------------------------


def _parse_date(text: str) -> _dt.date | None:
    try:
        return _dt.date.fromisoformat(text[:10])
    except ValueError:
        return None


def check_brief(brief: Brief, today: _dt.date | None = None) -> list[Finding]:
    """Errors (missing essentials), warnings (gaps in the research) and info nudges for a brief."""
    today = today or _dt.date.today()
    out: list[Finding] = []
    label = brief.label

    def add(rule: str, severity: Severity, message: str, where: str, fix: str = "", source: str = "") -> None:
        out.append(
            Finding(
                rule=rule,
                severity=severity,
                message=message,
                where=f"{label}#{where}",
                fix=fix,
                source=source or SRC_INTERVIEWS,
            )
        )

    if not brief.product.name or not brief.product.one_liner:
        missing = [k for k in ("name", "one_liner") if not getattr(brief.product, k)]
        add(
            "brief.product",
            "error",
            f"product.{' and product.'.join(missing)} missing",
            "product",
            "say what the product is called and what it does, in one sentence",
        )
    if not brief.users:
        add(
            "brief.users",
            "error",
            "no [[users]]: directions come from the people who use the product",
            "users",
            "add at least one [[users]] block, primary user first",
        )
    for key in brief.unknown:
        add("brief.unknown", "warning", f"unknown section [{key}] is ignored", key)
    if brief.product.stage and brief.product.stage not in STAGES:
        add(
            "brief.value",
            "warning",
            f"product.stage {brief.product.stage!r} is not one of {', '.join(STAGES)}",
            "product.stage",
        )
    for plat in brief.product.platforms:
        if plat not in PLATFORMS:
            add(
                "brief.value",
                "warning",
                f"platform {plat!r} is not one of {', '.join(PLATFORMS)}",
                "product.platforms",
            )

    comps = brief.market.competitors
    if len(comps) < 3:
        add(
            "brief.competitors",
            "warning",
            f"{len(comps)} competitor(s) listed; look at 3 or more",
            "market.competitors",
            "list at least three products people compare this with, with links",
            SRC_COMPETITORS,
        )
    for i, c in enumerate(comps):
        if not c.url:
            add(
                "brief.competitors",
                "warning",
                f"competitor {c.name or i!r} has no URL",
                f"market.competitors[{i}]",
                "add the link you looked at",
                SRC_COMPETITORS,
            )

    def dated(kind: str, i: int, source: str, checked: str) -> None:
        where = f"{kind}[{i}]"
        if not source:
            add(
                "brief.sources",
                "warning",
                f"{where} has no source",
                where,
                "add a link, or say where it came from (e.g. 'interview, 5 users, 2026-11')",
                SRC_SOURCES,
            )
        if not checked:
            add(
                "brief.sources",
                "warning",
                f"{where} has no checked date",
                where,
                'add checked = "YYYY-MM-DD"',
                SRC_SOURCES,
            )
            return
        day = _parse_date(checked)
        if day is None:
            add(
                "brief.sources",
                "warning",
                f"{where}.checked {checked!r} is not a date (YYYY-MM-DD)",
                where,
                source=SRC_SOURCES,
            )
            return
        age = (today - day).days
        if age > 90:
            add(
                "brief.sources",
                "warning",
                f"{where} was checked {age} days ago; check it again",
                where,
                source=SRC_SOURCES,
            )
        elif age > 30:
            add("brief.sources", "info", f"{where} was checked {age} days ago", where, source=SRC_SOURCES)

    for i, t in enumerate(brief.trends):
        dated("trends", i, t.source, t.checked)
    for i, e in enumerate(brief.evidence):
        dated("evidence", i, e.source, e.checked)

    for key, names in (("tone", TONE_DIMENSIONS), ("feel", AXES)):
        table = getattr(brief, key)
        if table is None:
            add(
                f"brief.{key}",
                "warning",
                f"no [{key}]: directions will use middle values",
                key,
                f"score {', '.join(names)} from 1 to 5",
                SRC_TONE if key == "tone" else SRC_INTERVIEWS,
            )
            continue
        for name in names:
            if name not in table:
                add(f"brief.{key}", "warning", f"{key}.{name} is missing (3 is used)", f"{key}.{name}")
            elif not 1 <= table[name] <= 5:
                add(
                    "brief.range",
                    "error",
                    f"{key}.{name} = {table[name]} must be from 1 to 5",
                    f"{key}.{name}",
                )

    for i, u in enumerate(brief.users):
        w = f"users[{i}]"
        if not u.context or not u.frequency:
            gaps = " and ".join(k for k in ("context", "frequency") if not getattr(u, k))
            add(
                "brief.user",
                "warning",
                f"{w} has no {gaps}",
                w,
                "say where and how often they use it; both shape the design",
            )
        for key, allowed in (
            ("frequency", FREQUENCIES),
            ("session", SESSIONS),
            ("tech_comfort", TECH_COMFORT),
        ):
            value = getattr(u, key)
            if value and value not in allowed:
                add(
                    "brief.value",
                    "warning",
                    f"{w}.{key} {value!r} is not one of {', '.join(allowed)}",
                    f"{w}.{key}",
                )
    out.extend(_nudges(brief, label))
    return out


def _nudges(brief: Brief, label: str) -> list[Finding]:
    out: list[Finding] = []
    seen: set[str] = set()
    energy = (brief.feel or {}).get("energy")
    density = (brief.feel or {}).get("density")

    def nudge(name: str, message: str, where: str, source: str) -> None:
        if name in seen:
            return
        seen.add(name)
        out.append(Finding(f"brief.nudge.{name}", "info", message, f"{label}#{where}", source=source))

    for i, u in enumerate(brief.users):
        w = f"users[{i}]"
        if _daily(u) and isinstance(energy, (int, float)) and energy >= 4:
            nudge(
                "calm-daily",
                "a loud interface used many times a day tires people; keep the app calmer than the marketing",
                f"{w}.frequency",
                SRC_CALM,
            )
        if (u.min_age or 0) >= 60 or u.mentions(*LOW_VISION):
            nudge(
                "large-text",
                "base text 18px or more and AAA contrast (7:1) for these users",
                f"{w}",
                f"{SRC_AAA}; {SRC_SENIORS}",
            )
        if u.mentions("outdoor", "sunlight", "glare"):
            nudge(
                "outdoors",
                "outdoors: AAA contrast (7:1) and 48px targets",
                f"{w}.context",
                f"{SRC_AAA}; {SRC_TARGET}",
            )
        if u.mentions("motor", "tremor", "dexterity", "glove"):
            nudge(
                "motor", "targets of 44px or more, with space between them", f"{w}.accessibility", SRC_TARGET
            )
        if u.mentions("colour blind", "color blind", "colour-blind", "color-blind"):
            nudge(
                "colour-blind",
                "never use colour alone: pair state colours with icons or words",
                f"{w}.accessibility",
                SRC_COLOUR,
            )
        if u.mentions("cognitive", "dyslexia", "learning", "memory"):
            nudge(
                "cognitive",
                "lower density and plain language; one task per screen",
                f"{w}.accessibility",
                SRC_COGA,
            )
        if u.tech_comfort == "low":
            nudge(
                "familiar",
                "familiar patterns over novel ones; people expect it to work like products they know",
                f"{w}.tech_comfort",
                SRC_FAMILIAR,
            )
        if u.session == "seconds":
            hint = "density 4 or more is fine for glances; keep energy at 3 or less"
            if isinstance(density, (int, float)) and density < 4:
                hint += f" (feel.density is {density})"
            nudge("glance", hint, f"{w}.session", SRC_GLANCE)
    return out


# --- template ---------------------------------------------------------------------------------------------

_TEMPLATE = """\
# Design brief for designmaniac. Answer from research, not taste: what you saw, heard and measured.
# Every claim about the market, users or trends should carry a source and the date you checked it.
# Run `designmaniac brief check design-brief.toml` to see what is missing.

[product]
name = ""                 # what the product is called (required)
one_liner = ""            # what it does and for whom, in one sentence (required)
category = ""             # what a buyer would compare it with
platforms = []            # any of "web", "ios", "android", "desktop"
stage = ""                # "idea", "beta" or "live"

[market]
regions = []              # where the users are
languages = []            # languages the interface must handle
competitors = [
  # { name = "", url = "https://", notes = "what you observed" },
]
conventions = []          # what most products in this category look like (observed, not assumed)
differentiate_on = []     # where this product should look or feel different, e.g. "calmer", "warmer"

# One [[users]] block per kind of user, primary user first.
[[users]]
who = ""                  # the role or situation, not a persona name
age_range = ""            # e.g. "25-40" or "60+"
tech_comfort = ""         # "low", "mid" or "high"
context = ""              # where they are when they use it: desk, on the move, outdoors, noisy floor ...
frequency = ""            # "many times a day", "daily", "weekly" or "occasional"
session = ""              # "seconds", "minutes" or "hours"
devices = []              # e.g. "phone", "tablet", "laptop"
accessibility = []        # needs you know of: "low vision", "colour blindness", "motor", "cognitive" ...
goals = []                # what they are trying to get done
pains = []                # what gets in their way today

[brand]
colors = []               # existing brand colours as hex, main colour first (optional)
must_keep = []            # anything that cannot change: a logo colour, a typeface, a word
personality = []          # three or four words, e.g. from stakeholder interviews

# Tone of voice, 1 to 5 (NN/g's four dimensions):
# 1 = serious, formal, respectful, matter-of-fact; 5 = funny, casual, irreverent, enthusiastic.
[tone]
humor = 3
formality = 3
respect = 3
enthusiasm = 3

# How it should feel, 1 to 5: energy calm→loud, density airy→dense, warmth cool→warm, craft polished→handmade.
[feel]
energy = 3
density = 3
warmth = 3
craft = 3

# Trends you think fit these users, each with a source.
# [[trends]]
# name = ""
# fit = ""                # why it fits these users
# source = "https://"
# checked = "YYYY-MM-DD"

# Research findings behind the brief.
# [[evidence]]
# claim = ""
# source = ""             # a link, or e.g. "interview, 5 users, 2026-11"
# checked = "YYYY-MM-DD"

[constraints]
items = []                # technical, legal or brand limits
"""


def brief_template() -> str:
    """A commented brief template with prompts and empty answers."""
    return _TEMPLATE
