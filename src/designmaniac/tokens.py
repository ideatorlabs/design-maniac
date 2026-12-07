"""Design tokens in the DTCG 2025.10 format: validate, resolve, check contrast and export.

Format: https://www.designtokens.org/tr/2025.10/format/
Colour: https://www.designtokens.org/tr/2025.10/color/

The validator follows the format's rules closely:

- an object with ``$value`` (or a token-level ``$ref``) is a token, anything else is a group; a token with
  child tokens or groups is an error;
- names must not start with ``$`` (``$root`` is the one reserved token name) or contain ``{``, ``}`` or ``.``;
- a token's type is its own ``$type``, else the type of the token it references, else the nearest parent
  group's ``$type``; anything else is an error (types are never guessed from values);
- curly-brace references must point at tokens, never groups; JSON Pointer ``$ref`` values follow RFC 6901
  (``~0``/``~1`` escapes), may point into a ``$value`` and are resolved like any other reference;
- circular references are reported for every token in the chain;
- ``$extends`` on a group must point at a group; ``$extensions`` data is kept as-is.
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any, cast
from urllib.parse import unquote

from .color import RGBA, contrast_ratio, from_oklab, from_oklch, parse_color, to_hex
from .findings import Finding, Severity

__all__ = [
    "COLOR_SPACES",
    "FONT_WEIGHTS",
    "TOKEN_TYPES",
    "VENDOR_KEY",
    "TokenError",
    "contrast_pairs",
    "dtcg_color",
    "dtcg_to_rgba",
    "resolve",
    "to_css",
    "to_json",
    "to_tailwind",
    "token_types",
    "validate",
]

VENDOR_KEY = "io.github.ideatorlabs.design-maniac"
FORMAT_URL = "https://www.designtokens.org/tr/2025.10/format/"
COLOR_URL = "https://www.designtokens.org/tr/2025.10/color/"
WCAG_CONTRAST = "WCAG 2.2 SC 1.4.3 https://www.w3.org/TR/WCAG22/#contrast-minimum"

TOKEN_TYPES = (
    "color",
    "dimension",
    "fontFamily",
    "fontWeight",
    "duration",
    "cubicBezier",
    "number",
    "strokeStyle",
    "border",
    "transition",
    "shadow",
    "gradient",
    "typography",
)
COLOR_SPACES = (
    "srgb",
    "srgb-linear",
    "hsl",
    "hwb",
    "lab",
    "lch",
    "oklab",
    "oklch",
    "display-p3",
    "a98-rgb",
    "prophoto-rgb",
    "rec2020",
    "xyz-d65",
    "xyz-d50",
)
FONT_WEIGHTS: dict[str, int] = {
    "thin": 100,
    "hairline": 100,
    "extra-light": 200,
    "ultra-light": 200,
    "light": 300,
    "normal": 400,
    "regular": 400,
    "book": 400,
    "medium": 500,
    "semi-bold": 600,
    "demi-bold": 600,
    "bold": 700,
    "extra-bold": 800,
    "ultra-bold": 800,
    "black": 900,
    "heavy": 900,
    "extra-black": 950,
    "ultra-black": 950,
}
STROKE_KEYWORDS = ("solid", "dashed", "dotted", "double", "groove", "ridge", "outset", "inset")
LINE_CAPS = ("round", "butt", "square")
TOKEN_PROPS = {"$value", "$type", "$description", "$extensions", "$deprecated", "$ref"}
GROUP_PROPS = {"$type", "$description", "$extensions", "$deprecated", "$extends", "$root", "$ref"}
ROOT_ONLY_PROPS = {"$schema"}

_ALIAS_RE = re.compile(r"^\{([^{}]+)\}$")
_HEX6_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

Path = tuple[str, ...]


class TokenError(ValueError):
    """Raised when a token document cannot be resolved or exported."""


class _Fail:
    """Marker for a value that could not be resolved (the reason is already recorded)."""


FAIL = _Fail()


# --- helpers ----------------------------------------------------------------------------------------


def _num(x: float) -> float | int:
    """Round to 4 dp and drop a trailing ``.0``."""
    r = round(float(x), 4)
    return int(r) if r.is_integer() else r


def dtcg_color(css: str | RGBA) -> dict[str, Any]:
    """A DTCG ``color`` value (sRGB, 4 dp components, 6-digit hex, alpha when < 1) from a CSS colour."""
    c = parse_color(css) if isinstance(css, str) else css
    value: dict[str, Any] = {
        "colorSpace": "srgb",
        "components": [_num(c.r), _num(c.g), _num(c.b)],
    }
    if c.a < 1:
        value["alpha"] = _num(c.a)
    value["hex"] = to_hex(c)
    return value


# --- the document model -----------------------------------------------------------------------------------


def _is_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _alias_path(value: Any) -> Path | None:
    """``("a", "b")`` for a string ``"{a.b}"``, else ``None``."""
    if isinstance(value, str):
        m = _ALIAS_RE.match(value)
        if m:
            return tuple(m.group(1).split("."))
    return None


def _is_pointer(value: Any) -> bool:
    return isinstance(value, dict) and "$ref" in value and "$value" not in value


def _dotted(path: Path) -> str:
    return ".".join(path) if path else "(root)"


def _decode_pointer(ptr: Any) -> list[str] | str:
    """Split a ``#/a/b`` JSON Pointer (RFC 6901, URI fragment form). Returns segments or an error text."""
    if not isinstance(ptr, str):
        return "a $ref must be a string"
    if not ptr.startswith("#"):
        return f"$ref {ptr!r} must be a JSON Pointer fragment starting with '#'"
    body = unquote(ptr[1:])
    if body == "":
        return f"$ref {ptr!r} points at the whole document, not a value"
    if not body.startswith("/"):
        return f"$ref {ptr!r} must start with '#/'"
    segments = []
    for raw in body[1:].split("/"):
        if re.search(r"~(?![01])", raw):
            return f"$ref {ptr!r} has an invalid '~' escape (use ~0 for '~' and ~1 for '/')"
        segments.append(raw.replace("~1", "/").replace("~0", "~"))
    return segments


class _Model:
    """A parsed token document: expanded groups, token map, types and resolved values."""

    def __init__(self, doc: Any, prefix: str = "") -> None:
        self.prefix = prefix
        self.findings: list[Finding] = []
        self._seen: set[tuple[str, str, str]] = set()
        self.original = doc
        self.tokens: dict[Path, dict[str, Any]] = {}
        self.group_types: dict[Path, str | None] = {}
        self._values: dict[Path, Any] = {}
        self._types: dict[Path, str | None] = {}
        self.cyclic: set[Path] = set()
        self._errored: set[Path] = set()
        if not isinstance(doc, dict):
            self.add("dtcg.structure", "the document must be a JSON object", ())
            self.doc: dict[str, Any] = {}
            return
        self.doc = self._expand((), doc, frozenset())
        self._walk(self.doc, (), None)

    # findings ------------------------------------------------------------------------------------------

    def add(
        self,
        rule: str,
        message: str,
        path: Path,
        severity: Severity = "error",
        evidence: str = "",
        fix: str = "",
        source: str = FORMAT_URL,
    ) -> None:
        where = f"{self.prefix}{_dotted(path)}"
        key = (rule, where, message)
        if key in self._seen:
            return
        self._seen.add(key)
        self._errored.add(path)
        self.findings.append(
            Finding(
                rule=rule,
                severity=severity,
                message=message,
                where=where,
                evidence=evidence,
                fix=fix,
                source=f"DTCG 2025.10 {source}",
            )
        )

    # $extends / group-level $ref ----------------------------------------------------------------------

    def _lookup(self, root: Mapping[str, Any], path: Path) -> Any:
        node: Any = root
        for seg in path:
            if not isinstance(node, dict) or seg not in node:
                return None
            node = node[seg]
        return node

    def _base_group(self, path: Path, node: dict[str, Any], visiting: frozenset[Path]) -> dict[str, Any]:
        """The expanded group a ``$extends`` or group-level ``$ref`` points at (or ``{}``)."""
        target: Path | None = None
        if "$extends" in node:
            target = _alias_path(node["$extends"])
            if target is None:
                self.add(
                    "dtcg.extends",
                    f"$extends must be a reference like '{{group.name}}', got {node['$extends']!r}",
                    path,
                )
                return {}
        elif "$ref" in node:
            segs = _decode_pointer(node["$ref"])
            if isinstance(segs, str):
                self.add("dtcg.reference", segs, path)
                return {}
            target = tuple(segs)
        assert target is not None
        found = self._lookup(self.original, target)
        if found is None:
            self.add("dtcg.extends", f"{_dotted(target)} does not exist", path)
            return {}
        if not isinstance(found, dict) or "$value" in found:
            self.add("dtcg.extends", f"{_dotted(target)} is a token; a group can only extend a group", path)
            return {}
        if target in visiting or target == path:
            self.add("dtcg.extends", f"circular group inheritance through {_dotted(target)}", path)
            return {}
        return self._expand(target, found, visiting | {path})

    def _is_group_ref(self, node: dict[str, Any]) -> bool:
        """True for a ``{"$ref": ...}`` object that points at a group (group-level reuse)."""
        if "$value" in node or "$ref" not in node:
            return False
        segs = _decode_pointer(node["$ref"])
        if isinstance(segs, str) or "$value" in segs:
            return False
        found = self._lookup(self.original, tuple(segs))
        return isinstance(found, dict) and "$value" not in found and "$ref" not in found

    def _expand(self, path: Path, node: dict[str, Any], visiting: frozenset[Path]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if "$extends" in node or self._is_group_ref(node):
            out = {k: v for k, v in self._base_group(path, node, visiting).items() if k != "$extends"}
        for key, child in node.items():
            if key in ("$extends",) or (key == "$ref" and self._is_group_ref(node)):
                continue
            is_group = isinstance(child, dict) and "$value" not in child and not key.startswith("$")
            if is_group and ("$ref" not in child or self._is_group_ref(child)):
                expanded = self._expand((*path, key), child, visiting | {path})
                base = out.get(key)
                if isinstance(base, dict) and "$value" not in base and "$ref" not in base:
                    out[key] = _merge_groups(base, expanded)
                else:
                    out[key] = expanded
            else:
                out[key] = copy.deepcopy(child)
        return out

    # structure ------------------------------------------------------------------------------------------

    def _check_name(self, name: str, path: Path) -> None:
        if name.startswith("$"):
            self.add("dtcg.name", f"name {name!r} must not start with '$'", path)
        bad = [ch for ch in "{}." if ch in name]
        if bad:
            self.add("dtcg.name", f"name {name!r} must not contain {' '.join(repr(c) for c in bad)}", path)

    def _check_common(self, node: dict[str, Any], path: Path) -> None:
        if "$description" in node and not isinstance(node["$description"], str):
            self.add("dtcg.property", "$description must be a string", path)
        if "$deprecated" in node and not isinstance(node["$deprecated"], (bool, str)):
            self.add("dtcg.property", "$deprecated must be true, false or a string", path)
        if "$extensions" in node and not isinstance(node["$extensions"], dict):
            self.add("dtcg.property", "$extensions must be an object of vendor keys", path)
        if "$type" in node and node["$type"] not in TOKEN_TYPES:
            self.add(
                "dtcg.type",
                f"unknown $type {node['$type']!r}",
                path,
                fix=f"use one of: {', '.join(TOKEN_TYPES)}",
            )

    def _walk(self, node: dict[str, Any], path: Path, group_type: str | None) -> None:
        if "$value" in node or _is_pointer(node) and not self._is_group_ref(node):
            self._token(node, path, group_type)
            return
        self._check_common(node, path)
        own = node.get("$type") if node.get("$type") in TOKEN_TYPES else None
        here = own or group_type
        self.group_types[path] = here
        lowered: dict[str, str] = {}
        for key, child in node.items():
            if key.startswith("$") and key != "$root":
                if key in GROUP_PROPS or (not path and key in ROOT_ONLY_PROPS):
                    continue
                if isinstance(child, dict) and ("$value" in child or "$ref" in child):
                    self._check_name(key, (*path, key))
                else:
                    self.add(
                        "dtcg.property",
                        f"unknown property {key!r}: names starting with '$' are reserved",
                        path,
                        severity="warning",
                    )
                continue
            child_path = (*path, key)
            if key != "$root":
                self._check_name(key, child_path)
                low = key.lower()
                if low in lowered and lowered[low] != key:
                    self.add(
                        "dtcg.name",
                        f"{key!r} and {lowered[low]!r} differ only by case",
                        child_path,
                        severity="warning",
                    )
                lowered.setdefault(low, key)
            if not isinstance(child, dict):
                self.add("dtcg.structure", "tokens and groups must be JSON objects", child_path)
                continue
            if key == "$root" and "$value" not in child and "$ref" not in child:
                self.add("dtcg.structure", "$root is reserved for a token and must have a $value", child_path)
                continue
            self._walk(child, child_path, here)

    def _token(self, node: dict[str, Any], path: Path, group_type: str | None) -> None:
        self._check_common(node, path)
        if "$value" in node and "$ref" in node:
            self.add("dtcg.structure", "a token has either $value or $ref, not both", path)
        for key in node:
            if key.startswith("$"):
                if key not in TOKEN_PROPS:
                    self.add(
                        "dtcg.property",
                        f"unknown token property {key!r}: names starting with '$' are reserved",
                        path,
                        severity="warning",
                    )
            else:
                self.add(
                    "dtcg.structure",
                    f"token has a child {key!r}; an object with $value cannot also hold tokens or groups",
                    path,
                    fix="move the children into a sibling group, or use a $root token inside a group",
                )
        self.tokens[path] = node
        self.group_types[path] = group_type

    # resolution ----------------------------------------------------------------------------------------

    def raw_value(self, path: Path) -> Any:
        node = self.tokens[path]
        if "$value" in node:
            return node["$value"]
        return {"$ref": node["$ref"]}

    def _target_token(self, target: Path, owner: Path) -> Path | None:
        if target in self.tokens:
            return target
        found = self._lookup(self.doc, target)
        if found is None:
            self.add("dtcg.reference", f"reference {{{'.'.join(target)}}} points at nothing", owner)
        else:
            self.add(
                "dtcg.reference",
                f"reference {{{'.'.join(target)}}} points at a group; references must point at tokens",
                owner,
                fix="point at a token, or at the group's $root token",
            )
        return None

    def _report_cycle(self, chain: list[tuple[Path, Path]]) -> None:
        names = []
        for tok, sub in chain:
            names.append(_dotted(tok) + ("/" + "/".join(sub) if sub else ""))
        text = " → ".join([*names, names[0]])
        for tok, _ in chain:
            self.cyclic.add(tok)
            self.add("dtcg.circular", f"circular reference: {text}", tok)

    def token_value(self, path: Path, stack: list[tuple[Path, Path]]) -> Any:
        if path in self._values:
            return self._values[path]
        key = (path, ())
        if key in stack:
            self._report_cycle(stack[stack.index(key) :])
            return FAIL
        stack.append(key)
        value = self.value(self.raw_value(path), stack, path)
        stack.pop()
        self._values[path] = value
        return value

    def _dep_failed(self, owner: Path, what: str) -> None:
        if owner not in self.cyclic and owner not in self._errored:
            self.add("dtcg.reference", f"cannot resolve {what}", owner)

    def value(self, raw: Any, stack: list[tuple[Path, Path]], owner: Path) -> Any:
        """Deep-resolve aliases and pointers in a raw value."""
        target = _alias_path(raw)
        if target is not None:
            tok = self._target_token(target, owner)
            if tok is None:
                return FAIL
            out = self.token_value(tok, stack)
            if out is FAIL:
                self._dep_failed(owner, "{" + ".".join(target) + "}")
            return out
        if isinstance(raw, str) and ("{" in raw or "}" in raw):
            self.add("dtcg.reference", f"malformed reference {raw!r}; use '{{group.token}}'", owner)
            return FAIL
        if _is_pointer(raw):
            out = self.pointer(raw["$ref"], stack, owner)
            if out is FAIL:
                self._dep_failed(owner, f"$ref {raw['$ref']!r}")
            return out
        if isinstance(raw, dict):
            res: dict[str, Any] = {}
            for k, v in raw.items():
                r = self.value(v, stack, owner)
                if r is FAIL:
                    return FAIL
                res[k] = r
            return res
        if isinstance(raw, list):
            items = []
            for v in raw:
                r = self.value(v, stack, owner)
                if r is FAIL:
                    return FAIL
                items.append(r)
            return items
        return raw

    def pointer_target(self, ptr: Any, owner: Path) -> tuple[Path, list[str]] | None:
        """Split a pointer into (token path, segments inside its $value); report problems."""
        segs = _decode_pointer(ptr)
        if isinstance(segs, str):
            self.add("dtcg.reference", segs, owner)
            return None
        node: Any = self.doc
        for i, seg in enumerate(segs):
            if seg == "$value" and isinstance(node, dict) and tuple(segs[:i]) in self.tokens:
                return tuple(segs[:i]), segs[i + 1 :]
            if not isinstance(node, dict) or seg not in node:
                self.add("dtcg.reference", f"$ref {ptr!r} points at nothing", owner)
                return None
            node = node[seg]
        if tuple(segs) in self.tokens:
            return tuple(segs), []
        self.add("dtcg.reference", f"$ref {ptr!r} points at a group or a property, not a value", owner)
        return None

    def pointer(self, ptr: Any, stack: list[tuple[Path, Path]], owner: Path) -> Any:
        split = self.pointer_target(ptr, owner)
        if split is None:
            return FAIL
        tok, rest = split
        if not rest:
            return self.token_value(tok, stack)
        key = (tok, tuple(rest))
        if key in stack:
            self._report_cycle(stack[stack.index(key) :])
            return FAIL
        stack.append(key)
        try:
            cur: Any = self.raw_value(tok)
            for seg in rest:
                if _alias_path(cur) is not None or _is_pointer(cur):
                    cur = self.value(cur, stack, tok)
                    if cur is FAIL:
                        return FAIL
                if isinstance(cur, dict) and seg in cur:
                    cur = cur[seg]
                elif isinstance(cur, list) and re.fullmatch(r"0|[1-9]\d*", seg) and int(seg) < len(cur):
                    cur = cur[int(seg)]
                else:
                    self.add("dtcg.reference", f"$ref {ptr!r} points at nothing", owner)
                    return FAIL
            return self.value(cur, stack, tok)
        finally:
            stack.pop()

    def type_of(self, path: Path, seen: frozenset[Path] = frozenset()) -> str | None:
        """Own $type, else the referenced token's type, else the nearest group's $type."""
        if path in self._types:
            return self._types[path]
        node = self.tokens[path]
        result: str | None = None
        if "$type" in node:
            result = node["$type"] if node["$type"] in TOKEN_TYPES else None
        else:
            raw = self.raw_value(path)
            target: Path | None = None
            alias = _alias_path(raw)
            if alias is not None and alias in self.tokens:
                target = alias
            elif _is_pointer(raw):
                segs = _decode_pointer(raw["$ref"])
                if not isinstance(segs, str):
                    if tuple(segs) in self.tokens:
                        target = tuple(segs)
                    elif segs and segs[-1] == "$value" and tuple(segs[:-1]) in self.tokens:
                        target = tuple(segs[:-1])
            if target is not None and target not in seen and target != path:
                result = self.type_of(target, seen | {path})
            if result is None:
                result = self.group_types.get(path)
        self._types[path] = result
        return result

    def resolve_all(self) -> dict[Path, Any]:
        out: dict[Path, Any] = {}
        for path in self.tokens:
            out[path] = self.token_value(path, [])
        return out


def _merge_groups(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        b = out.get(k)
        if (
            isinstance(b, dict)
            and isinstance(v, dict)
            and not k.startswith("$")
            and "$value" not in b
            and "$value" not in v
        ):
            out[k] = _merge_groups(b, v)
        else:
            out[k] = v
    return out


# --- value checks ------------------------------------------------------------------------------------------

_COMPONENT_RANGES: dict[str, list[tuple[float, float, bool]]] = {
    # (low, high, high_exclusive); math.inf for unbounded
    **{
        s: [(0, 1, False)] * 3
        for s in (
            "srgb",
            "srgb-linear",
            "display-p3",
            "a98-rgb",
            "prophoto-rgb",
            "rec2020",
            "xyz-d65",
            "xyz-d50",
        )
    },
    "hsl": [(0, 360, True), (0, 100, False), (0, 100, False)],
    "hwb": [(0, 360, True), (0, 100, False), (0, 100, False)],
    "lab": [(0, 100, False), (-math.inf, math.inf, False), (-math.inf, math.inf, False)],
    "lch": [(0, 100, False), (0, math.inf, False), (0, 360, True)],
    "oklab": [(0, 1, False), (-math.inf, math.inf, False), (-math.inf, math.inf, False)],
    "oklch": [(0, 1, False), (0, math.inf, False), (0, 360, True)],
}

_COMPOSITE_FIELDS: dict[str, dict[str, str]] = {
    "border": {"color": "color", "width": "dimension", "style": "strokeStyle"},
    "transition": {"duration": "duration", "delay": "duration", "timingFunction": "cubicBezier"},
    "typography": {
        "fontFamily": "fontFamily",
        "fontSize": "dimension",
        "fontWeight": "fontWeight",
        "letterSpacing": "dimension",
        "lineHeight": "number",
    },
}
_SHADOW_FIELDS = {"color": "color", "offsetX": "dimension", "offsetY": "dimension", "blur": "dimension"}
_SHADOW_FIELDS["spread"] = "dimension"


class _Checker:
    def __init__(self, model: _Model) -> None:
        self.m = model

    def err(self, path: Path, message: str, severity: Severity = "error") -> None:
        source = COLOR_URL if "colour" in message or "color" in message else FORMAT_URL
        self.m.add("dtcg.value", message, path, severity=severity, source=source)

    def at(self, expected: str, raw: Any, path: Path, where: str) -> None:
        """Check one value position that may hold a reference."""
        alias = _alias_path(raw)
        if alias is not None:
            if alias in self.m.tokens:
                actual = self.m.type_of(alias)
                if actual is not None and actual != expected:
                    self.m.add(
                        "dtcg.type",
                        f"{where} references {_dotted(alias)} of type {actual}, expected {expected}",
                        path,
                    )
            else:
                self.m.value(raw, [], path)  # records the reference problem
            return
        if isinstance(raw, str) and ("{" in raw or "}" in raw):
            self.m.value(raw, [], path)
            return
        if _is_pointer(raw):
            resolved = self.m.value(raw, [], path)
            if resolved is FAIL:
                return
            raw = resolved
        self.literal(expected, raw, path, where)

    def number_at(self, raw: Any, path: Path, where: str) -> float | None:
        """A plain number at a position that may hold a JSON Pointer."""
        if _is_pointer(raw):
            raw = self.m.value(raw, [], path)
            if raw is FAIL:
                return None
        if not _is_number(raw):
            self.err(path, f"{where} must be a number, got {raw!r}")
            return None
        return float(raw)

    def literal(self, t: str, v: Any, path: Path, where: str) -> None:
        getattr(self, "_" + t)(v, path, where)

    def _color(self, v: Any, path: Path, where: str) -> None:
        if not isinstance(v, dict):
            self.err(path, f"{where}: a color value must be an object with colorSpace and components")
            return
        space = v.get("colorSpace")
        if space not in COLOR_SPACES:
            self.err(path, f"{where}: colorSpace {space!r} is not one of {', '.join(COLOR_SPACES)}")
        comps = v.get("components")
        if not isinstance(comps, list) or len(comps) != 3:
            self.err(path, f"{where}: color components must be an array of 3 numbers or 'none'")
        else:
            ranges = _COMPONENT_RANGES.get(space) if isinstance(space, str) else None
            for i, comp in enumerate(comps):
                if comp == "none":
                    continue
                num = self.number_at(comp, path, f"{where}: color component {i}")
                if num is None or ranges is None:
                    continue
                low, high, excl = ranges[i]
                if num < low or num > high or (excl and num >= high):
                    bracket = ")" if excl else "]"
                    self.err(
                        path,
                        f"{where}: {space} color component {i} = {num:g} "
                        f"is outside [{low:g}, {high:g}{bracket}",
                    )
        if "alpha" in v:
            a = self.number_at(v["alpha"], path, f"{where}: color alpha")
            if a is not None and not 0 <= a <= 1:
                self.err(path, f"{where}: color alpha {a:g} must be between 0 and 1")
        if "hex" in v and not (isinstance(v["hex"], str) and _HEX6_RE.match(v["hex"])):
            self.err(path, f"{where}: color hex {v['hex']!r} must be 6-digit CSS hex like '#ff00ff'")
        extra = set(v) - {"colorSpace", "components", "alpha", "hex"}
        if extra:
            self.err(path, f"{where}: unknown color properties {sorted(extra)}", "warning")

    def _unit_value(self, v: Any, path: Path, where: str, kind: str, units: tuple[str, ...]) -> None:
        if not isinstance(v, dict):
            self.err(path, f"{where}: a {kind} must be an object {{value, unit}}")
            return
        if "value" not in v:
            self.err(path, f"{where}: {kind} is missing 'value'")
        else:
            self.number_at(v["value"], path, f"{where}: {kind} value")
        unit = v.get("unit")
        if _is_pointer(unit):
            unit = self.m.value(unit, [], path)
            if unit is FAIL:
                return
        if unit not in units:
            self.err(path, f"{where}: {kind} unit {unit!r} must be {' or '.join(repr(u) for u in units)}")
        extra = set(v) - {"value", "unit"}
        if extra:
            self.err(path, f"{where}: unknown {kind} properties {sorted(extra)}")

    def _dimension(self, v: Any, path: Path, where: str) -> None:
        self._unit_value(v, path, where, "dimension", ("px", "rem"))

    def _duration(self, v: Any, path: Path, where: str) -> None:
        self._unit_value(v, path, where, "duration", ("ms", "s"))

    def _fontFamily(self, v: Any, path: Path, where: str) -> None:  # noqa: N802
        if isinstance(v, str) and v:
            return
        if isinstance(v, list) and v and all(isinstance(x, str) and x for x in v):
            return
        self.err(path, f"{where}: fontFamily must be a font name or a non-empty array of names")

    def _fontWeight(self, v: Any, path: Path, where: str) -> None:  # noqa: N802
        if _is_number(v):
            if not 1 <= v <= 1000:
                self.err(path, f"{where}: fontWeight {v} must be between 1 and 1000")
            return
        if v not in FONT_WEIGHTS:
            self.err(path, f"{where}: fontWeight {v!r} must be a number 1-1000 or a named weight like 'bold'")

    def _cubicBezier(self, v: Any, path: Path, where: str) -> None:  # noqa: N802
        if not isinstance(v, list) or len(v) != 4:
            self.err(path, f"{where}: cubicBezier must be an array of 4 numbers")
            return
        nums = [self.number_at(x, path, f"{where}: cubicBezier[{i}]") for i, x in enumerate(v)]
        for i in (0, 2):
            x = nums[i]
            if x is not None and not 0 <= x <= 1:
                self.err(path, f"{where}: cubicBezier x{1 if i == 0 else 2} = {x:g} must be within [0, 1]")

    def _number(self, v: Any, path: Path, where: str) -> None:
        if not _is_number(v):
            self.err(path, f"{where}: must be a number, got {v!r}")

    def _strokeStyle(self, v: Any, path: Path, where: str) -> None:  # noqa: N802
        if isinstance(v, str):
            if v not in STROKE_KEYWORDS:
                self.err(path, f"{where}: strokeStyle {v!r} must be one of {', '.join(STROKE_KEYWORDS)}")
            return
        if not isinstance(v, dict):
            self.err(path, f"{where}: strokeStyle must be a keyword or {{dashArray, lineCap}}")
            return
        dash = v.get("dashArray")
        if not isinstance(dash, list) or not dash:
            self.err(path, f"{where}: strokeStyle dashArray must be a non-empty array of dimensions")
        else:
            for i, d in enumerate(dash):
                self.at("dimension", d, path, f"{where}: dashArray[{i}]")
        if v.get("lineCap") not in LINE_CAPS:
            self.err(path, f"{where}: strokeStyle lineCap must be one of {', '.join(LINE_CAPS)}")
        extra = set(v) - {"dashArray", "lineCap"}
        if extra:
            self.err(path, f"{where}: unknown strokeStyle properties {sorted(extra)}")

    def _fields(self, v: Any, path: Path, where: str, kind: str, fields: Mapping[str, str]) -> bool:
        if not isinstance(v, dict):
            self.err(path, f"{where}: a {kind} value must be an object")
            return False
        for name, sub in fields.items():
            if name not in v:
                self.err(path, f"{where}: {kind} is missing '{name}'")
            else:
                self.at(sub, v[name], path, f"{where}.{name}")
        return True

    def _composite(self, t: str, v: Any, path: Path, where: str) -> None:
        if self._fields(v, path, where, t, _COMPOSITE_FIELDS[t]):
            extra = set(v) - set(_COMPOSITE_FIELDS[t])
            if extra:
                self.err(path, f"{where}: unknown {t} properties {sorted(extra)}")

    def _border(self, v: Any, path: Path, where: str) -> None:
        self._composite("border", v, path, where)

    def _transition(self, v: Any, path: Path, where: str) -> None:
        self._composite("transition", v, path, where)

    def _typography(self, v: Any, path: Path, where: str) -> None:
        self._composite("typography", v, path, where)

    def _shadow(self, v: Any, path: Path, where: str) -> None:
        items = v if isinstance(v, list) else [v]
        if isinstance(v, list) and not v:
            self.err(path, f"{where}: a shadow array must not be empty")
        for i, item in enumerate(items):
            label = f"{where}[{i}]" if isinstance(v, list) else where
            if _alias_path(item) is not None or _is_pointer(item):
                self.at("shadow", item, path, label)
                continue
            if self._fields(item, path, label, "shadow", _SHADOW_FIELDS):
                if "inset" in item and not isinstance(item["inset"], bool):
                    self.err(path, f"{label}: shadow inset must be true or false")
                extra = set(item) - set(_SHADOW_FIELDS) - {"inset"}
                if extra:
                    self.err(path, f"{label}: unknown shadow properties {sorted(extra)}")

    def _gradient(self, v: Any, path: Path, where: str) -> None:
        if not isinstance(v, list) or not v:
            self.err(path, f"{where}: a gradient must be a non-empty array of stops")
            return
        for i, stop in enumerate(v):
            label = f"{where}[{i}]"
            if _alias_path(stop) is not None or _is_pointer(stop):
                self.at("gradient", stop, path, label)
                continue
            if not self._fields(stop, path, label, "gradient stop", {"color": "color"}):
                continue
            if "position" not in stop:
                self.err(path, f"{label}: gradient stop is missing 'position'")
            elif _alias_path(stop["position"]) is not None:
                self.at("number", stop["position"], path, f"{label}.position")
            else:
                pos = self.number_at(stop["position"], path, f"{label}.position")
                if pos is not None and not 0 <= pos <= 1:
                    self.err(
                        path,
                        f"{label}: gradient position {pos:g} is outside [0, 1] and will be clamped",
                        "warning",
                    )
            extra = set(stop) - {"color", "position"}
            if extra:
                self.err(path, f"{label}: unknown gradient stop properties {sorted(extra)}")


# --- public API -----------------------------------------------------------------------------------------


def _model(doc: Any, prefix: str = "") -> tuple[_Model, list[Finding]]:
    m = _Model(doc, prefix)
    m.resolve_all()
    checker = _Checker(m)
    for path, node in m.tokens.items():
        t = m.type_of(path)
        if t is None:
            if path in m.cyclic:
                continue
            m.add(
                "dtcg.type",
                "no $type: set it on the token or a parent group (types are never guessed)",
                path,
                fix="add $type to the token or its group",
            )
            continue
        raw = m.raw_value(path)
        if _alias_path(raw) is not None or _is_pointer(raw):
            if "$type" in node:
                checker.at(t, raw, path, "$value")
            continue
        checker.literal(t, raw, path, "$value")
    return m, m.findings


def validate(doc: Any, where: str = "") -> list[Finding]:
    """Check a DTCG 2025.10 document. Returns findings (empty when valid). ``where`` prefixes locations."""
    _, findings = _model(doc, f"{where}#" if where else "")
    return findings


def _resolved_model(doc: Any) -> _Model:
    m, findings = _model(doc)
    errors = [f for f in findings if f.severity == "error"]
    if errors:
        raise TokenError("; ".join(f"{f.where}: {f.message}" for f in errors[:5]))
    return m


def resolve(doc: Any) -> dict[str, Any]:
    """Flatten a valid document to ``{"group.token": resolved_value}``. Raises :class:`TokenError`."""
    m = _resolved_model(doc)
    return {".".join(p): m.token_value(p, []) for p in m.tokens}


def token_types(doc: Any) -> dict[str, str]:
    """``{"group.token": type}`` for a valid document."""
    m = _resolved_model(doc)
    return {".".join(p): cast(str, m.type_of(p)) for p in m.tokens}


# --- colours from DTCG values ---------------------------------------------------------------------------


def dtcg_to_rgba(value: Any) -> RGBA | None:
    """Convert a DTCG colour value to sRGB when possible (srgb, srgb-linear, hsl, hwb, oklab, oklch, or the
    hex fallback). Returns ``None`` when it cannot be shown in sRGB."""
    if not isinstance(value, dict):
        return None
    space = value.get("colorSpace")
    comps = [0.0 if c == "none" else c for c in value.get("components", [])]
    alpha = value.get("alpha", 1)
    alpha = float(alpha) if _is_number(alpha) else 1.0
    if len(comps) == 3 and all(_is_number(c) for c in comps):
        a, b, c = (float(x) for x in comps)
        if space == "srgb":
            return RGBA(a, b, c, alpha)
        if space == "srgb-linear":
            hexed = parse_color(_linear_to_hex(a, b, c))
            return RGBA(hexed.r, hexed.g, hexed.b, alpha)
        if space == "hsl":
            return parse_color(f"hsl({a} {b}% {c}% / {alpha})")
        if space == "hwb":
            w, bk = b / 100, c / 100
            if w + bk >= 1:
                gray = w / (w + bk)
                return RGBA(gray, gray, gray, alpha)
            base = parse_color(f"hsl({a} 100% 50%)")
            r0, g0, b0 = (ch * (1 - w - bk) + w for ch in base[:3])
            return RGBA(r0, g0, b0, alpha)
        if space == "oklab":
            return from_oklab(a, b, c, alpha)
        if space == "oklch":
            return from_oklch(a, b, c, alpha)
    hexval = value.get("hex")
    if isinstance(hexval, str) and _HEX6_RE.match(hexval):
        c0 = parse_color(hexval)
        return RGBA(c0.r, c0.g, c0.b, alpha)
    return None


def _linear_to_hex(r: float, g: float, b: float) -> str:
    def gam(x: float) -> float:
        x = min(max(x, 0.0), 1.0)
        return x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055

    return to_hex(RGBA(gam(r), gam(g), gam(b)))


def contrast_pairs(
    doc: Any,
    pairs: Iterable[tuple[str, str]] = (),
    auto: bool = True,
    large_text: bool = False,
) -> list[Finding]:
    """WCAG contrast for colour token pairs ``(foreground, background)``.

    Besides the given pairs, every ``on-X`` token is paired with its sibling ``X`` when ``auto`` is true.
    Below 3:1 is an error, below 4.5:1 a warning (for ``large_text`` only below 3:1 counts); passing pairs
    come back as ``info`` findings carrying the ratio.
    """
    m = _resolved_model(doc)
    colors: dict[str, RGBA] = {}
    for p in m.tokens:
        if m.type_of(p) == "color":
            rgba = dtcg_to_rgba(m.token_value(p, []))
            if rgba is not None:
                colors[".".join(p)] = rgba
    wanted: list[tuple[str, str]] = []
    for fg, bg in pairs:
        if (fg, bg) not in wanted:
            wanted.append((fg, bg))
    if auto:
        for name in colors:
            head, _, leaf = name.rpartition(".")
            if leaf.startswith("on-"):
                base = f"{head}.{leaf[3:]}" if head else leaf[3:]
                if base in colors and (name, base) not in wanted:
                    wanted.append((name, base))
    out: list[Finding] = []
    for fg, bg in wanted:
        if fg not in colors or bg not in colors:
            missing = fg if fg not in colors else bg
            out.append(
                Finding(
                    rule="tokens.contrast",
                    severity="error",
                    message=f"{missing} is not a colour token in this document",
                    where=f"{fg} on {bg}",
                    source=WCAG_CONTRAST,
                )
            )
            continue
        ratio = contrast_ratio(colors[fg], colors[bg])
        floor = 3.0 if large_text else 4.5
        severity: Severity = "error" if ratio < 3.0 else "warning" if ratio < floor else "info"
        verdict = "passes AA" if severity == "info" else f"is below {floor:g}:1"
        out.append(
            Finding(
                rule="tokens.contrast",
                severity=severity,
                message=f"{fg} on {bg}: {ratio:.2f}:1 {verdict}",
                where=f"{fg} on {bg}",
                evidence=f"{to_hex(colors[fg])} on {to_hex(colors[bg])}",
                fix=""
                if severity == "info"
                else "darken the text or lighten the background until it reaches 4.5:1",
                source=WCAG_CONTRAST,
            )
        )
    return out


# --- exporters ------------------------------------------------------------------------------------------

_GENERIC_FAMILIES = {
    "serif",
    "sans-serif",
    "monospace",
    "cursive",
    "fantasy",
    "system-ui",
    "ui-serif",
    "ui-sans-serif",
    "ui-monospace",
    "ui-rounded",
    "emoji",
    "math",
    "fangsong",
}


def _fmt(x: Any) -> str:
    n = _num(float(x))
    return str(n)


def css_font_stack(families: Any) -> str:
    """A CSS font-family list, quoting names that need it."""
    names = [families] if isinstance(families, str) else list(families)
    out = []
    for name in names:
        if name in _GENERIC_FAMILIES or re.fullmatch(r"-?[A-Za-z_][A-Za-z0-9_-]*", name):
            out.append(name)
        else:
            out.append('"' + name.replace('"', '\\"') + '"')
    return ", ".join(out)


def _css_color(v: Any) -> str:
    space = v.get("colorSpace")
    comps = v.get("components", [])
    alpha = v.get("alpha", 1)
    if space == "srgb" and all(_is_number(c) for c in comps):
        rgba = RGBA(float(comps[0]), float(comps[1]), float(comps[2]), float(alpha))
        if alpha >= 1:
            return to_hex(rgba)
        r, g, b = (round(min(max(c, 0), 1) * 255) for c in rgba[:3])
        return f"rgb({r} {g} {b} / {_fmt(alpha)})"
    parts = " ".join("none" if c == "none" else _fmt(c) for c in comps)
    a = f" / {_fmt(alpha)}" if alpha != 1 else ""
    if space in ("hsl", "hwb"):
        c0, c1, c2 = ("none" if c == "none" else _fmt(c) for c in comps)
        p1 = c1 if c1 == "none" else c1 + "%"
        p2 = c2 if c2 == "none" else c2 + "%"
        return f"{space}({c0} {p1} {p2}{a})"
    if space in ("lab", "lch", "oklab", "oklch"):
        return f"{space}({parts}{a})"
    return f"color({space} {parts}{a})"


class _CssWriter:
    def __init__(self, model: _Model, namer: Callable[[Path, str], str]) -> None:
        self.m = model
        self.namer = namer

    def ref_or(self, t: str, raw: Any, owner: Path) -> str:
        alias = _alias_path(raw)
        if alias is not None:
            return f"var({self.namer(alias, cast(str, self.m.type_of(alias)))})"
        if _is_pointer(raw):
            split = self.m.pointer_target(raw["$ref"], owner)
            if split is not None and not split[1]:
                tok = split[0]
                return f"var({self.namer(tok, cast(str, self.m.type_of(tok)))})"
            raw = self.m.value(raw, [], owner)
        return self.literal(t, raw, owner)

    def literal(self, t: str, v: Any, owner: Path) -> str:
        v = self.m.value(v, [], owner) if t in ("color", "dimension", "duration", "cubicBezier") else v
        if t == "color":
            return _css_color(v)
        if t in ("dimension", "duration"):
            return f"{_fmt(v['value'])}{v['unit']}"
        if t == "fontFamily":
            return css_font_stack(v)
        if t == "fontWeight":
            return str(FONT_WEIGHTS.get(v, v))
        if t == "cubicBezier":
            return "cubic-bezier(" + ", ".join(_fmt(x) for x in v) + ")"
        if t == "number":
            return _fmt(v)
        if t == "strokeStyle":
            return v if isinstance(v, str) else "dashed"
        if t == "border":
            return (
                " ".join(
                    self.ref_or(sub, v[k], owner)
                    for k, sub in (("width", "dimension"), ("style", "strokeStyle"))
                )
                + " "
                + self.ref_or("color", v["color"], owner)
            )
        if t == "transition":
            return (
                f"{self.ref_or('duration', v['duration'], owner)} "
                f"{self.ref_or('cubicBezier', v['timingFunction'], owner)} "
                f"{self.ref_or('duration', v['delay'], owner)}"
            )
        if t == "shadow":
            items = v if isinstance(v, list) else [v]
            parts = []
            for item in items:
                if _alias_path(item) is not None or _is_pointer(item):
                    parts.append(self.ref_or("shadow", item, owner))
                    continue
                lens = " ".join(
                    self.ref_or("dimension", item[k], owner) for k in ("offsetX", "offsetY", "blur", "spread")
                )
                inset = "inset " if item.get("inset") is True else ""
                parts.append(f"{inset}{lens} {self.ref_or('color', item['color'], owner)}")
            return ", ".join(parts)
        if t == "gradient":
            stops = []
            for stop in v:
                if _alias_path(stop) is not None or _is_pointer(stop):
                    resolved = self.m.value(stop, [], owner)
                    inner = self.literal("gradient", resolved, owner)
                    stops.append(inner[len("linear-gradient(") : -1])
                    continue
                pos = self.m.value(stop["position"], [], owner)
                pct = _fmt(min(max(float(pos), 0.0), 1.0) * 100)
                stops.append(f"{self.ref_or('color', stop['color'], owner)} {pct}%")
            return "linear-gradient(" + ", ".join(stops) + ")"
        raise TokenError(f"cannot write {t} as one CSS value")  # pragma: no cover

    def lines(self) -> list[str]:
        out: list[str] = []
        for path in self.m.tokens:
            t = cast(str, self.m.type_of(path))
            raw = self.m.raw_value(path)
            if t == "typography" and _alias_path(raw) is None and not _is_pointer(raw):
                v = self.m.value(raw, [], path) if not isinstance(raw, dict) else raw
                base = self.namer(path, t)
                for key, sub in _COMPOSITE_FIELDS["typography"].items():
                    css_key = re.sub(r"([A-Z])", lambda mm: "-" + mm.group(1).lower(), key)
                    out.append(f"  {base}-{css_key}: {self.ref_or(sub, v[key], path)};")
                continue
            out.append(f"  {self.namer(path, t)}: {self.ref_or(t, raw, path)};")
        return out


def _clean(seg: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "-", seg)


def _css_namer(prefix: str) -> Callable[[Path, str], str]:
    def name(path: Path, _t: str) -> str:
        segs = [_clean(s) for s in path if s != "$root"]
        head = f"{prefix}-" if prefix else ""
        return "--" + head + "-".join(segs)

    return name


_TW_GROUPS = {
    "color": ("color", "colors", "colour", "colours"),
    "font": ("font", "fonts", "font-family", "fontfamily"),
    "font-weight": ("font-weight", "fontweight", "weight", "weights"),
    "radius": ("radius", "radii", "rounded"),
    "shadow": ("shadow", "shadows", "elevation"),
    "ease": ("ease", "easing", "motion"),
    "spacing": ("spacing", "space", "spaces"),
    "text": ("text", "font-size", "fontsize", "size", "sizes"),
    "tracking": ("tracking", "letter-spacing", "letterspacing"),
    "leading": ("leading", "line-height", "lineheight"),
    "breakpoint": ("breakpoint", "breakpoints", "screen", "screens"),
}


def _tw_namer(path: Path, t: str) -> str:
    segs = [_clean(s) for s in path if s != "$root"]
    first = segs[0].lower()
    ns: str | None = {
        "color": "color",
        "fontFamily": "font",
        "fontWeight": "font-weight",
        "shadow": "shadow",
    }.get(t)
    if t == "cubicBezier":
        ns = "ease"
    elif t == "dimension":
        ns = next(
            (k for k in ("radius", "spacing", "text", "tracking", "breakpoint") if first in _TW_GROUPS[k]),
            None,
        )
    elif t == "number" and first in _TW_GROUPS["leading"]:
        ns = "leading"
    if ns is None:
        return "--" + "-".join(segs)
    rest = segs[1:] if (first in _TW_GROUPS[ns] and len(segs) > 1) else segs
    if rest == [ns]:
        rest = ["default"]
    return f"--{ns}-" + "-".join(rest)


def to_css(doc: Any, prefix: str = "dm", selector: str = ":root") -> str:
    """CSS custom properties for every token, e.g. ``:root { --dm-color-ink: #16150f; }``.

    References stay references (``var(--dm-color-ink)``); shadows, gradients and borders become CSS values,
    cubic Béziers ``cubic-bezier()``, durations keep their unit, font stacks are quoted where needed.
    """
    m = _resolved_model(doc)
    body = _CssWriter(m, _css_namer(prefix)).lines()
    return f"{selector} {{\n" + "\n".join(body) + "\n}\n"


def to_tailwind(doc: Any) -> str:
    """A Tailwind CSS v4 ``@theme`` block (``--color-*``, ``--font-*``, ``--radius-*``, ``--shadow-*``,
    ``--ease-*``; other tokens keep their path as the variable name)."""
    m = _resolved_model(doc)
    body = _CssWriter(m, _tw_namer).lines()
    return "@theme {\n" + "\n".join(body) + "\n}\n"


def to_json(doc: Any) -> str:
    """The DTCG document as pretty JSON (for a ``.tokens.json`` file)."""
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
