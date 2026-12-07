"""A deterministic design linter for front-end files.

It scans HTML, CSS/SCSS, JS/TS (including JSX), Vue, Svelte and Markdown files with regular expressions and
a small CSS block parser; no browser is involved. Rules look for accessibility problems, product-UI mistakes
and the tells of generated "AI slop" design. Every finding carries a fix and the source of the rule.

Rules that need the whole picture (focus styles, reduced motion, font families, radius, shadows, spinners)
look at each page (an HTML-like or Markdown file) together with every shared CSS/SCSS/JS file scanned, so lint
a page with its stylesheets. With no pages, all files form one set.
"""

from __future__ import annotations

import bisect
import html
import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from .color import RGBA, blend, contrast_ratio, to_hex, to_oklch, try_parse_color
from .findings import Finding, Report, Severity

__all__ = ["EXTENSIONS", "RULES", "Rule", "collect_files", "lint", "lint_sources"]

EXTENSIONS = (".html", ".htm", ".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".md")
SKIP_DIRS = {"node_modules", ".git", "dist", "build"}

_WCAG = "https://www.w3.org/TR/WCAG22/"


@dataclass(frozen=True)
class Rule:
    """A lint rule: id, default severity, what it checks, the fix, and where the rule comes from."""

    id: str
    severity: Severity
    title: str
    fix: str
    source: str


_ANTI_SLOP = "https://ideatorlabs.github.io/design-maniac/anti-slop/"
_NNG_HEURISTICS = "https://www.nngroup.com/articles/ten-usability-heuristics/"


def _slop(rule_id: str) -> str:
    """Generated-design tells, collected on the anti-slop page (which cites its public sources)."""
    return f"practice (anti-slop) {_ANTI_SLOP}#{rule_id}"


_RULE_LIST = [
    Rule(
        "a11y.contrast",
        "error",
        "Text colour against its background is below WCAG AA",
        "darken the text or lighten the background until the ratio is at least 4.5:1 (3:1 for large text)",
        f"WCAG 2.2 SC 1.4.3 Contrast (Minimum) {_WCAG}#contrast-minimum",
    ),
    Rule(
        "a11y.focus-hidden",
        "error",
        "The focus outline is removed with no :focus-visible style to replace it",
        "keep the outline, or add a clear :focus-visible style (outline or ring) for keyboard users",
        f"WCAG 2.2 SC 2.4.7 Focus Visible {_WCAG}#focus-visible",
    ),
    Rule(
        "a11y.target-size",
        "warning",
        "A button-like target is smaller than 24px tall (44px is the comfortable size)",
        "give buttons a min-height of at least 24px; 44px is the comfortable touch size",
        f"WCAG 2.2 SC 2.5.8 Target Size (Minimum) {_WCAG}#target-size-minimum",
    ),
    Rule(
        "a11y.reduced-motion",
        "warning",
        "Animations or movement with no prefers-reduced-motion fallback",
        "add @media (prefers-reduced-motion: reduce) and stop or shorten the movement there",
        f"WCAG 2.2 SC 2.3.3 Animation from Interactions {_WCAG}#animation-from-interactions",
    ),
    Rule(
        "a11y.img-alt",
        "warning",
        "An image has no alt attribute",
        'describe the image in alt="…", or use alt="" when it is decoration',
        f"WCAG 2.2 SC 1.1.1 Non-text Content {_WCAG}#non-text-content",
    ),
    Rule(
        "a11y.zoom-blocked",
        "error",
        "The viewport meta tag blocks pinch zoom",
        "remove user-scalable=no and maximum-scale from the viewport meta tag",
        f"WCAG 2.2 SC 1.4.4 Resize Text {_WCAG}#resize-text",
    ),
    Rule(
        "ux.native-dialog",
        "warning",
        "A native alert(), confirm() or prompt() call",
        "use a themed sheet or dialog that matches the product and can be styled and tested",
        "NN/g usability heuristics 4 and 3: consistency and standards, user control and freedom "
        f"{_NNG_HEURISTICS}",
    ),
    Rule(
        "ux.spinner-only",
        "info",
        "A spinner or loader with no progress shown anywhere",
        "long work shows progress: a <progress> bar or aria-valuenow with steps people can follow",
        "NN/g, progress indicators https://www.nngroup.com/articles/progress-indicators/",
    ),
    Rule(
        "type.too-many-families",
        "warning",
        "More than three font families",
        "pick a display face and a body face (a code face is fine on top) and drop the rest",
        _slop("type.too-many-families"),
    ),
    Rule(
        "type.default-face",
        "info",
        "The only typeface is a default one",
        "a default face; choose one for this brand",
        _slop("type.default-face"),
    ),
    Rule(
        "type.caps-eyebrow",
        "info",
        "Small uppercase text with wide letter-spacing (the generated-eyebrow look)",
        "use sentence case or a plain label; save tracked caps for one deliberate spot",
        _slop("type.caps-eyebrow"),
    ),
    Rule(
        "slop.purple-gradient",
        "info",
        "A gradient whose stops all sit in the purple-to-blue band",
        "the default AI gradient; use a flat brand colour or a gradient that comes from this brand",
        _slop("slop.purple-gradient"),
    ),
    Rule(
        "slop.uniform-radius",
        "info",
        "One border-radius used almost everywhere",
        "radius should follow hierarchy: small for controls, larger for cards and sheets, pill for chips",
        _slop("slop.uniform-radius"),
    ),
    Rule(
        "slop.soft-shadow-everywhere",
        "info",
        "The same soft shadow on many components",
        "keep elevation for things that float (menus, sheets, toasts); flat cards can use a hairline",
        _slop("slop.soft-shadow-everywhere"),
    ),
    Rule(
        "slop.arrow-cta",
        "info",
        "Button or link text ending in an arrow",
        "say what happens in plain words; an arrow is decoration, not a label",
        _slop("slop.arrow-cta"),
    ),
    Rule(
        "slop.dot-meta",
        "info",
        "A line of text strung together with · separators",
        "use real structure (a list, a table, labelled fields) instead of dot-separated fragments",
        _slop("slop.dot-meta"),
    ),
    Rule(
        "copy.title-case-button",
        "info",
        "Button text in Title Case",
        "use sentence case: 'Save changes', not 'Save Your Changes'",
        "Microsoft Writing Style Guide, capitalization https://learn.microsoft.com/en-us/style-guide/capitalization",
    ),
    Rule(
        "copy.filler",
        "info",
        "Filler words in UI copy",
        "cut the filler: say what happened and what to do next ('Saved', 'Could not save: retry')",
        "Microsoft Writing Style Guide, top 10 tips https://learn.microsoft.com/en-us/style-guide/top-10-tips-style-voice",
    ),
    Rule(
        "copy.emoji-overload",
        "info",
        "More than one emoji in a single button, label or heading",
        "keep one emoji at most, or none",
        _slop("copy.emoji-overload"),
    ),
    Rule(
        "css.important",
        "info",
        "More than 10 !important in one file",
        "fix the specificity instead: flatter selectors, layers, or tokens",
        "MDN, !important https://developer.mozilla.org/en-US/docs/Web/CSS/important",
    ),
    Rule(
        "css.inline-style",
        "info",
        "More than 5 inline style attributes in one file",
        "move inline styles into classes so the design stays in one place",
        "MDN, the style attribute https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/style",
    ),
    Rule(
        "css.hardcoded-colors",
        "info",
        "Many hard-coded hex colours and no custom properties",
        "move colours into tokens (CSS custom properties) and use var() everywhere",
        "MDN, CSS custom properties https://developer.mozilla.org/en-US/docs/Web/CSS/Using_CSS_custom_properties",
    ),
]
RULES: dict[str, Rule] = {r.id: r for r in _RULE_LIST}


def _finding(
    rule_id: str,
    message: str,
    where: str,
    evidence: str = "",
    severity: Severity | None = None,
    source: str | None = None,
) -> Finding:
    rule = RULES[rule_id]
    return Finding(
        rule=rule_id,
        severity=severity or rule.severity,
        message=message,
        where=where,
        evidence=evidence[:160],
        fix=rule.fix,
        source=source or rule.source,
    )


# --- text helpers ---------------------------------------------------------------------------------------


class _Lines:
    """Offset → line number for one file."""

    def __init__(self, text: str) -> None:
        self.starts = [m.end() for m in re.finditer(r"\n", text)]

    def line(self, offset: int) -> int:
        return bisect.bisect_right(self.starts, offset) + 1


def _blank(text: str, start: int, end: int) -> str:
    """Replace text[start:end] with spaces, keeping newlines (so offsets and lines stay put)."""
    return text[:start] + re.sub(r"[^\n]", " ", text[start:end]) + text[end:]


def _blank_matches(text: str, pattern: re.Pattern[str], group: int = 0) -> str:
    out = text
    for m in pattern.finditer(text):
        out = _blank(out, m.start(group), m.end(group))
    return out


# --- CSS ------------------------------------------------------------------------------------------------


@dataclass
class Decl:
    prop: str
    value: str
    line: int
    important: bool = False


@dataclass
class CssRule:
    selector: str
    decls: list[Decl]
    line: int
    file: str
    media: tuple[str, ...] = ()

    def get(self, prop: str) -> Decl | None:
        found = None
        for d in self.decls:
            if d.prop == prop:
                found = d
        return found

    def selectors(self) -> list[str]:
        return [s.strip() for s in _split_top(self.selector, ",") if s.strip()]


def _split_top(text: str, sep: str) -> list[str]:
    """Split on ``sep`` outside parentheses, brackets and quotes."""
    parts, depth, quote, buf = [], 0, "", []
    for ch in text:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        elif ch == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    parts.append("".join(buf))
    return parts


_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_SCSS_LINE_COMMENT = re.compile(r"(?<![:\"'\\])//[^\n]*")


@dataclass
class _Node:
    kind: str  # "decl" or "block"
    text: str
    pos: int
    children: list[_Node] = field(default_factory=list)


def _skip_string(text: str, i: int) -> int:
    quote, i = text[i], i + 1
    while i < len(text) and text[i] != quote and text[i] != "\n":
        i += 2 if text[i] == "\\" else 1
    return i + 1


def _skip_parens(text: str, i: int) -> int:
    depth, j = 0, i
    while j < len(text):
        ch = text[j]
        if ch in "\"'":
            j = _skip_string(text, j)
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return j + 1
        elif ch in "{}":
            break
        j += 1
    return i + 1


def _parse_blocks(text: str, i: int = 0) -> tuple[list[_Node], int]:
    nodes: list[_Node] = []
    start = i
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in "\"'":
            i = _skip_string(text, i)
            continue
        if ch == "(":
            i = _skip_parens(text, i)
            continue
        if ch == "{":
            prelude = text[start:i]
            pos = start + len(prelude) - len(prelude.lstrip())
            children, i = _parse_blocks(text, i + 1)
            nodes.append(_Node("block", prelude.strip(), pos, children))
            start = i
            continue
        if ch in ";}":
            seg = text[start:i]
            if seg.strip():
                nodes.append(_Node("decl", seg.strip(), start + len(seg) - len(seg.lstrip())))
            i += 1
            if ch == "}":
                return nodes, i
            start = i
            continue
        i += 1
    seg = text[start:n]
    if seg.strip():
        nodes.append(_Node("decl", seg.strip(), start + len(seg) - len(seg.lstrip())))
    return nodes, n


def _decl(node: _Node, lines: _Lines, base: int) -> Decl | None:
    prop, sep, value = node.text.partition(":")
    if not sep or not re.fullmatch(r"\s*-{0,2}[A-Za-z_][\w-]*\s*", prop):
        return None
    important = bool(re.search(r"!\s*important\s*$", value, re.I))
    value = re.sub(r"!\s*important\s*$", "", value, flags=re.I).strip()
    name = prop.strip()
    if not name.startswith("--"):
        name = name.lower()
    return Decl(name, value, lines.line(base + node.pos), important)


def _combine(parents: list[str], child: str) -> str:
    if not parents:
        return child
    out = []
    for p in parents:
        for c in _split_top(child, ","):
            c = c.strip()
            out.append(c.replace("&", p) if "&" in c else f"{p} {c}")
    return ", ".join(out)


@dataclass
class _Sheet:
    rules: list[CssRule] = field(default_factory=list)
    keyframes: list[int] = field(default_factory=list)  # lines
    reduced_motion: bool = False
    important: list[int] = field(default_factory=list)


def _walk_css(
    nodes: list[_Node],
    sheet: _Sheet,
    file: str,
    lines: _Lines,
    base: int,
    parents: list[str],
    media: tuple[str, ...],
) -> None:
    decls: list[Decl] = []
    for node in nodes:
        if node.kind == "decl":
            if node.text.startswith("@"):
                continue
            d = _decl(node, lines, base)
            if d:
                decls.append(d)
                if d.important:
                    sheet.important.append(d.line)
            continue
        prelude = node.text
        if prelude.startswith("@"):
            name = re.match(r"@([\w-]+)", prelude)
            at = name.group(1).lower() if name else ""
            if at.endswith("keyframes"):
                sheet.keyframes.append(lines.line(base + node.pos))
                continue
            if at == "media" and "prefers-reduced-motion" in prelude.lower():
                sheet.reduced_motion = True
            if at in ("media", "supports", "container", "layer", "scope", "document", "starting-style"):
                _walk_css(node.children, sheet, file, lines, base, parents, (*media, prelude))
            continue
        selector = _combine(parents, " ".join(prelude.split()))
        _walk_css(
            node.children, sheet, file, lines, base, [s.strip() for s in _split_top(selector, ",")], media
        )
    if decls and parents:
        sheet.rules.append(CssRule(", ".join(parents), decls, decls[0].line, file, media))


def parse_css(
    text: str, file: str = "<css>", lines: _Lines | None = None, base: int = 0, scss: bool = False
) -> _Sheet:
    """Parse CSS (or SCSS with nesting) into rules. ``base`` is the offset of ``text`` in its file."""
    clean = _blank_matches(text, _CSS_COMMENT)
    if scss:
        clean = _blank_matches(clean, _SCSS_LINE_COMMENT)
    nodes, _ = _parse_blocks(clean)
    sheet = _Sheet()
    _walk_css(nodes, sheet, file, lines or _Lines(text), base, [], ())
    return sheet


# --- JS -------------------------------------------------------------------------------------------------

_REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^") | {""}


def _scan_js(code: str) -> tuple[str, list[tuple[str, int]]]:
    """Blank comments and string literals out of JS/TS, keeping offsets. Returns (code, strings)."""
    out = list(code)
    strings: list[tuple[str, int]] = []
    i, n = 0, len(code)
    prev = ""
    brace_stack: list[str] = []  # tracks ``${`` inside template literals

    def blank(a: int, b: int) -> None:
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    def template(i: int) -> int:
        start = i
        i += 1
        buf_start = i
        while i < n:
            ch = code[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "`":
                strings.append((code[buf_start:i], buf_start))
                blank(start, i + 1)
                return i + 1
            if ch == "$" and i + 1 < n and code[i + 1] == "{":
                strings.append((code[buf_start:i], buf_start))
                blank(start, i + 2)
                brace_stack.append("tpl")
                return i + 2
            i += 1
        blank(start, n)
        return n

    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            j = code.find("\n", i)
            j = n if j < 0 else j
            blank(i, j)
            i = j
            continue
        if ch == "/" and nxt == "*":
            j = code.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(i, j)
            i = j
            continue
        if ch in "\"'":
            j = i + 1
            while j < n and code[j] != ch and code[j] != "\n":
                j += 2 if code[j] == "\\" else 1
            strings.append((code[i + 1 : j], i + 1))
            blank(i, j + 1)
            i = j + 1
            prev = "s"
            continue
        if ch == "`":
            i = template(i)
            prev = "s"
            continue
        if ch == "/" and prev in _REGEX_PREV:
            j, in_class = i + 1, False
            while j < n and code[j] != "\n":
                c = code[j]
                if c == "\\":
                    j += 2
                    continue
                if c == "[":
                    in_class = True
                elif c == "]":
                    in_class = False
                elif c == "/" and not in_class:
                    break
                j += 1
            if j < n and code[j] == "/":
                blank(i, j + 1)
                i = j + 1
                prev = "s"
                continue
        if ch == "{":
            brace_stack.append("{")
        elif ch == "}" and brace_stack and brace_stack.pop() == "tpl":
            i = template(i)
            continue
        if not ch.isspace():
            prev = ch if not (ch.isalnum() or ch in "_$") else "w"
        i += 1
    return "".join(out), strings


_DIALOG_RE = re.compile(r"(?<![\w$.])(?:(?:window|globalThis|self)\.)?(alert|confirm|prompt)\s*\(")


def _native_dialogs(code: str) -> list[tuple[str, int, int]]:
    """Calls of alert/confirm/prompt in blanked JS: returns (name, start, end)."""
    found = []
    for m in _DIALOG_RE.finditer(code):
        before = code[max(0, m.start() - 12) : m.start()]
        if re.search(r"(function|def|async)\s+$", before):
            continue
        end = _skip_parens(code, m.end() - 1)
        after = code[end : end + 20].lstrip()
        if after.startswith("{") or (after.startswith(":") and not before.rstrip().endswith("?")):
            continue  # a method definition or a type signature, not a call
        found.append((m.group(1), m.start(), end))
    return found


# --- files ----------------------------------------------------------------------------------------------

_STYLE_RE = re.compile(r"(<style\b[^>]*>)(.*?)</style\s*>", re.S | re.I)
_SCRIPT_RE = re.compile(r"(<script\b([^>]*)>)(.*?)</script\s*>", re.S | re.I)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_STYLE_ATTR_RE = re.compile(r"""\sstyle\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
_EVENT_ATTR_RE = re.compile(r"""\son[a-z]+\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
_TAG_RE = re.compile(r"<[^<>]*>")

MARKUP_EXT = {".html", ".htm", ".vue", ".svelte"}
JS_EXT = {".js", ".jsx", ".ts", ".tsx"}
CSS_EXT = {".css", ".scss"}


@dataclass
class _File:
    name: str
    text: str
    ext: str
    lines: _Lines
    sheet: _Sheet = field(default_factory=_Sheet)
    css_text: str = ""  # all CSS in the file, for colour counting
    js: list[tuple[str, int]] = field(default_factory=list)  # (blanked code, base offset)
    strings: list[tuple[str, int]] = field(default_factory=list)  # (text, offset)
    markup: str = ""  # markup with style/script/comments blanked
    inline_styles: int = 0

    def where(self, offset: int) -> str:
        return f"{self.name}:{self.lines.line(offset)}"

    def at(self, line: int) -> str:
        return f"{self.name}:{line}"


def _merge_sheet(into: _Sheet, other: _Sheet) -> None:
    into.rules.extend(other.rules)
    into.keyframes.extend(other.keyframes)
    into.important.extend(other.important)
    into.reduced_motion = into.reduced_motion or other.reduced_motion


def _load(name: str, text: str) -> _File:
    ext = os.path.splitext(name)[1].lower()
    f = _File(name, text, ext, _Lines(text))
    if ext in CSS_EXT:
        f.sheet = parse_css(text, name, f.lines, 0, scss=ext == ".scss")
        f.css_text = text
        return f
    if ext in JS_EXT:
        code, strings = _scan_js(text)
        f.js.append((code, 0))
        f.strings = strings
        f.markup = _blank_matches(text, _HTML_COMMENT_RE)
        return f
    markup = _blank_matches(text, _HTML_COMMENT_RE)
    for m in _STYLE_RE.finditer(markup):
        _merge_sheet(f.sheet, parse_css(m.group(2), name, f.lines, m.start(2)))
        f.css_text += m.group(2) + "\n"
    for m in _SCRIPT_RE.finditer(markup):
        attrs = m.group(2).lower()
        if re.search(r"type\s*=\s*[\"']?(application/(ld\+)?json|text/(template|html|x-template))", attrs):
            continue
        code, strings = _scan_js(m.group(3))
        f.js.append((code, m.start(3)))
        f.strings.extend((s, m.start(3) + off) for s, off in strings)
    markup = _blank_matches(markup, _STYLE_RE, 2)
    markup = _blank_matches(markup, _SCRIPT_RE, 3)
    if ext == ".md":
        # Markdown: only embedded HTML tags matter; drop fenced code blocks.
        markup = _blank_matches(markup, re.compile(r"```.*?```", re.S))
    f.markup = markup
    for m in _EVENT_ATTR_RE.finditer(markup):
        group = 1 if m.group(1) is not None else 2
        code, strings = _scan_js(html.unescape(m.group(group)))
        f.js.append((code, m.start(group)))
        f.strings.extend((s, m.start(group) + off) for s, off in strings)
    for m in _STYLE_ATTR_RE.finditer(markup):
        group = 1 if m.group(1) is not None else 2
        f.inline_styles += 1
        tag = re.search(r"<\s*([\w-]+)[^<]*$", markup[: m.start()])
        body = html.unescape(m.group(group))
        nodes, _ = _parse_blocks(body)
        decls = [d for d in (_decl(nd, f.lines, m.start(group)) for nd in nodes if nd.kind == "decl") if d]
        for d in decls:
            if d.important:
                f.sheet.important.append(d.line)
        if decls:
            selector = f"{tag.group(1).lower() if tag else 'element'}[style]"
            f.sheet.rules.append(CssRule(selector, decls, decls[0].line, name))
        f.css_text += body + "\n"
    return f


# --- the linter -----------------------------------------------------------------------------------------

_VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)")
_COLOR_TOKEN_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|(?:rgba?|hsla?)\([^()]*\)|\b[a-zA-Z]+\b")
_GRADIENT_RE = re.compile(r"(?:repeating-)?(?:linear|radial|conic)-gradient\(", re.I)
_PX_RE = re.compile(r"^(-?\d*\.?\d+)(px|rem|em)?$")
_GENERIC = {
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
    "-apple-system",
    "blinkmacsystemfont",
}
_CSS_WIDE = {"inherit", "initial", "unset", "revert", "revert-layer"}
_DEFAULT_FACES = {
    "inter",
    "roboto",
    "arial",
    "system-ui",
    "-apple-system",
    "blinkmacsystemfont",
    "ui-sans-serif",
}
_BUTTON_SEL = re.compile(
    r"(^|[\s>+~])button\b|\.btn\b|\.btn-[\w-]+|\.button\b|\.button-[\w-]+|\[role=[\"']?button[\"']?\]|"
    r"input\[type=[\"']?(submit|button|reset)[\"']?\]",
    re.I,
)
_SPINNER_RE = re.compile(r"spinner|loader\b|loading-indicator", re.I)
_EMOJI_RE = re.compile(
    "[\U0001f000-\U0001faff\u2600-\u26ff\u2705\u270a\u270b\u2728\u274c\u274e\u2753-\u2755\u2757"
    "\u2763\u2764\u2795-\u2797\u27b0\u27bf\u2b50\u2b55\u2b1b\u2b1c]"
)
_FILLER = [
    (re.compile(r"\bsuccessfully\b", re.I), "successfully"),
    (re.compile(r"\bplease\s", re.I), "please"),
    (re.compile(r"\boops\b", re.I), "oops"),
    (re.compile(r"something went wrong[\s.!…]*$", re.I), "something went wrong"),
    (re.compile(r"\bclick here\b", re.I), "click here"),
]
_SMALL_WORDS = {"a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "at", "by", "as", "vs"}

# OKLCH hue band for "purple to blue". Blue starts near 230; Tailwind-style purples reach ~305.
PURPLE_BLUE_HUES = (230.0, 310.0)
_TW_PURPLE_BLUE = r"(?:sky|blue|indigo|violet|purple)"


class _Linter:
    def __init__(self, files: list[_File]) -> None:
        self.files = files
        self.out: list[Finding] = []
        self.rules = [r for f in files for r in f.sheet.rules]
        self.root_vars: dict[str, str] = {}
        for r in self.rules:
            if not r.media and r.selector.strip() in (":root", "html", ":host", ":root, :host"):
                for d in r.decls:
                    if d.prop.startswith("--"):
                        self.root_vars[d.prop] = d.value

    def add(self, *args: object, **kwargs: object) -> None:
        self.out.append(_finding(*args, **kwargs))  # type: ignore[arg-type]

    # helpers --------------------------------------------------------------------------------------------

    def resolve(self, value: str, local: Mapping[str, str] | None = None, depth: int = 0) -> str | None:
        """Substitute var(--x) from the rule itself, then :root. ``None`` when a var is unknown."""
        if "var(" not in value:
            return value
        if depth > 8:
            return None
        failed = False

        def sub(m: re.Match[str]) -> str:
            nonlocal failed
            name, fallback = m.group(1), m.group(2)
            raw = (local or {}).get(name, self.root_vars.get(name))
            if raw is None:
                raw = fallback
            if raw is None:
                failed = True
                return ""
            res = self.resolve(raw.strip(), local, depth + 1)
            if res is None:
                failed = True
                return ""
            return res

        out = _VAR_RE.sub(sub, value)
        return None if failed else out

    def color_of(self, value: str, local: Mapping[str, str]) -> RGBA | None:
        res = self.resolve(value, local)
        return try_parse_color(res) if res else None

    def background_of(self, rule: CssRule, local: Mapping[str, str]) -> tuple[RGBA, str] | None:
        decl = None
        for d in rule.decls:
            if d.prop in ("background", "background-color"):
                decl = d
        if decl is None:
            for name, value in local.items():
                if re.fullmatch(r"--(?:[\w-]+-)?(?:background|bg)", name):
                    c = self.color_of(value, local)
                    return (c, value) if c else None
            return None
        res = self.resolve(decl.value, local)
        if not res or re.search(r"gradient\(|url\(|image\(", res, re.I):
            return None
        if decl.prop == "background-color":
            c = try_parse_color(res)
            return (c, decl.value) if c else None
        colors = [c for c in (try_parse_color(t) for t in _COLOR_TOKEN_RE.findall(res)) if c]
        return (colors[0], decl.value) if len(colors) == 1 else None

    @staticmethod
    def px(value: str | None, font_px: float = 16.0) -> float | None:
        if value is None:
            return None
        m = _PX_RE.match(value.strip().lower())
        if not m:
            return None
        num, unit = float(m.group(1)), m.group(2) or "px"
        if unit == "px":
            return num if (num == 0 or m.group(2)) else None
        return num * (16.0 if unit == "rem" else font_px)

    def font_stacks(self) -> list[tuple[list[str], str]]:
        """(families, where) for each font-family or font declaration."""
        stacks = []
        for r in self.rules:
            local = {d.prop: d.value for d in r.decls if d.prop.startswith("--")}
            for d in r.decls:
                value: str | None = None
                if d.prop == "font-family" or (d.prop.startswith("--") and re.search(r"font|family", d.prop)):
                    value = d.value if d.prop == "font-family" else None
                elif d.prop == "font":
                    m = re.search(r"\d[\w.%]*(?:\s*/\s*[\w.%]+)?\s+(.+)$", d.value)
                    value = m.group(1) if m else None
                if not value:
                    continue
                res = self.resolve(value, local)
                if not res:
                    continue
                fams = [p.strip().strip("\"'").strip().lower() for p in _split_top(res, ",") if p.strip()]
                if fams and fams[0] not in _CSS_WIDE:
                    stacks.append((fams, f"{r.file}:{d.line}"))
        return stacks

    # rules ----------------------------------------------------------------------------------------------

    def contrast(self) -> None:
        for r in self.rules:
            fg_decl = r.get("color")
            if fg_decl is None:
                continue
            local = {d.prop: d.value for d in r.decls if d.prop.startswith("--")}
            fg = self.color_of(fg_decl.value, local)
            bg_found = self.background_of(r, local)
            if fg is None or bg_found is None:
                continue
            bg, bg_raw = bg_found
            if bg.a < 1:
                continue  # the real backdrop is unknown
            if fg.a < 1:
                fg = blend(fg, bg)
            ratio = contrast_ratio(fg, bg)
            fs = r.get("font-size")
            size = self.px(self.resolve(fs.value, local) if fs else None)
            weight = r.get("font-weight")
            bold = bool(weight and re.match(r"^(bold|bolder|[7-9]00)$", weight.value.strip()))
            large = size is not None and (size >= 24 or (bold and size >= 18.66))
            evidence = f"color: {fg_decl.value} ({to_hex(fg)}) on {bg_raw} ({to_hex(bg)})"
            if ratio < 3:
                self.add(
                    "a11y.contrast",
                    f"text contrast {ratio:.2f}:1 is below 3:1",
                    r.file + f":{fg_decl.line}",
                    evidence,
                    "error",
                )
            elif ratio < 4.5 and not large:
                self.add(
                    "a11y.contrast",
                    f"text contrast {ratio:.2f}:1 is below 4.5:1",
                    r.file + f":{fg_decl.line}",
                    evidence,
                    "warning",
                )

    def focus(self) -> None:
        bases_visible: set[str] = set()
        global_visible = False
        for r in self.rules:
            for sel in r.selectors():
                if ":focus-visible" in sel and ":not(:focus-visible)" not in sel:
                    base = _focus_base(sel)
                    bases_visible.add(base)
                    if base in ("", "*", "html", "body", ":root"):
                        global_visible = True
        if global_visible:
            return
        for r in self.rules:
            for d in r.decls:
                if not _removes_outline(d):
                    continue
                if _has_replacement(r):
                    continue
                sels = [s for s in r.selectors() if ":focus-visible" not in s]
                if not sels or all(_focus_base(s) in bases_visible for s in sels):
                    continue
                if _fill_only_replacement(r):
                    self.add(
                        "a11y.focus-hidden",
                        f"`{d.prop}: {d.value}` on `{r.selector}`: focus is shown only by a colour change; "
                        "check it is clearly visible (3:1 against the unfocused state)",
                        f"{r.file}:{d.line}",
                        f"{r.selector} {{ {d.prop}: {d.value} }}",
                        "info",
                    )
                    continue
                self.add(
                    "a11y.focus-hidden",
                    f"`{d.prop}: {d.value}` on `{r.selector}` hides focus and nothing replaces it",
                    f"{r.file}:{d.line}",
                    f"{r.selector} {{ {d.prop}: {d.value} }}",
                )

    def target_size(self) -> None:
        for r in self.rules:
            sels = [s for s in r.selectors() if "::" not in s and _BUTTON_SEL.search(_last_compound(s))]
            if not sels:
                continue
            local = {d.prop: d.value for d in r.decls if d.prop.startswith("--")}
            sizes = []
            for prop in ("height", "min-height"):
                d = r.get(prop)
                if d:
                    v = self.px(self.resolve(d.value, local))
                    if v is not None:
                        sizes.append((v, d))
            if not sizes:
                continue
            size, decl = max(sizes, key=lambda t: t[0])
            where = f"{r.file}:{decl.line}"
            evidence = f"{r.selector} {{ {decl.prop}: {decl.value} }}"
            if size < 24:
                self.add(
                    "a11y.target-size",
                    f"`{sels[0]}` is {size:g}px tall; the minimum is 24px",
                    where,
                    evidence,
                )
            elif size < 44:
                self.add(
                    "a11y.target-size",
                    f"`{sels[0]}` is {size:g}px tall; 44px is the comfortable touch size",
                    where,
                    evidence,
                    "info",
                    f"WCAG 2.2 SC 2.5.5 Target Size (Enhanced, AAA) {_WCAG}#target-size-enhanced",
                )

    def reduced_motion(self) -> None:
        if any(f.sheet.reduced_motion for f in self.files):
            return
        if any("prefers-reduced-motion" in s for f in self.files for s, _ in f.strings):
            return
        for f in self.files:
            lines: list[tuple[int, str]] = [(ln, "@keyframes") for ln in f.sheet.keyframes]
            for r in f.sheet.rules:
                for d in r.decls:
                    v = d.value.lower()
                    if (
                        d.prop in ("animation", "animation-name")
                        and v not in ("none", "")
                        and not v.startswith("none ")
                        or d.prop in ("transition", "transition-property")
                        and re.search(r"\b(transform|opacity|translate|scale|rotate)\b", v)
                    ):
                        lines.append((d.line, f"{d.prop}: {d.value}"))
            if lines:
                line, evidence = min(lines)
                self.add(
                    "a11y.reduced-motion",
                    f"{len(lines)} animation{'s' if len(lines) != 1 else ''} or movement transitions and no "
                    "prefers-reduced-motion block",
                    f.at(line),
                    evidence,
                )

    def markup_rules(self) -> None:
        for f in self.files:
            if f.ext in CSS_EXT or not f.markup:
                continue
            m_text = f.markup
            for m in re.finditer(r"<img\b([^>]*)>", m_text, re.I):
                attrs = m.group(1)
                if re.search(r"(^|\s)alt(\s*=|\s|/|$)", attrs, re.I) or "{..." in attrs:
                    continue
                self.add("a11y.img-alt", "image without an alt attribute", f.where(m.start()), m.group(0))
            for m in re.finditer(r"<meta\b[^>]*name\s*=\s*[\"']viewport[\"'][^>]*>", m_text, re.I):
                content = m.group(0).lower()
                blocked = re.search(r"user-scalable\s*=\s*(no|0)\b", content)
                scale = re.search(r"maximum-scale\s*=\s*([\d.]+)", content)
                if blocked or (scale and float(scale.group(1)) < 2):
                    self.add(
                        "a11y.zoom-blocked",
                        "the viewport stops people zooming in",
                        f.where(m.start()),
                        m.group(0),
                    )
            if f.ext == ".md":
                continue
            self._element_text_rules(f)
            self._text_rules(f)
            if f.ext in MARKUP_EXT and f.inline_styles > 5:
                first = _STYLE_ATTR_RE.search(f.markup)
                self.add(
                    "css.inline-style",
                    f"{f.inline_styles} inline style attributes in one file",
                    f.where(first.start() if first else 0),
                )

    def _element_text_rules(self, f: _File) -> None:
        pattern = re.compile(r"<(button|a|label|h[1-6])\b([^>]*)>(.*?)</\1\s*>", re.S | re.I)
        for m in pattern.finditer(f.markup):
            tag, attrs, inner = m.group(1).lower(), m.group(2), m.group(3)
            text = _text_of(inner)
            if not text:
                continue
            where = f.where(m.start())
            classes = " ".join(re.findall(r"class(?:Name)?\s*=\s*[\"']([^\"']*)[\"']", attrs))
            is_button = (
                tag == "button"
                or (tag == "a" and re.search(r"\b(btn|button|cta)\b|\bbtn-", classes) is not None)
                or re.search(r"role\s*=\s*[\"']button", attrs) is not None
            )
            if tag in ("button", "a") and re.search(r"(→|->|⟶|➔|➜)\s*$", text):
                self.add("slop.arrow-cta", f"`{text}` ends in an arrow", where, text)
            if is_button and _is_title_case(text):
                self.add("copy.title-case-button", f"`{text}` is in Title Case", where, text)
            if tag != "a" or is_button:
                emojis = _EMOJI_RE.findall(text)
                if len(emojis) > 1:
                    self.add("copy.emoji-overload", f"{len(emojis)} emoji in one {tag}", where, text)

    def _text_rules(self, f: _File) -> None:
        reported: set[tuple[int, str]] = set()
        if f.ext in MARKUP_EXT:
            chunks = [(m.group(1), m.start(1)) for m in re.finditer(r">([^<>]+)<", f.markup)]
        else:
            chunks = [(m.group(1), m.start(1)) for m in re.finditer(r">([^<>{}=;]+)</", f.markup)]
        for m in re.finditer(
            r"""\s(?:aria-label|title|placeholder)\s*=\s*(?:"([^"]*)"|'([^']*)')""", f.markup
        ):
            val = m.group(1) if m.group(1) is not None else m.group(2)
            chunks.append((val, m.start()))
        chunks += f.strings
        for text, offset in chunks:
            clean = " ".join(html.unescape(text).split())
            if not clean:
                continue
            line = f.lines.line(offset)
            for pattern, word in _FILLER:
                if pattern.search(clean) and (line, clean) not in reported:
                    reported.add((line, clean))
                    self.add("copy.filler", f"UI copy says '{word}'", f.at(line), clean)
        if f.ext in MARKUP_EXT or f.ext in (".jsx", ".tsx"):
            for i, raw_line in enumerate(f.markup.split("\n"), start=1):
                if raw_line.count("·") < 2 and raw_line.count("&middot;") < 2:
                    continue
                text = html.unescape(_TAG_RE.sub(" ", raw_line))
                if text.count(" · ") >= 2:
                    self.add(
                        "slop.dot-meta", "a line strung together with · separators", f.at(i), text.strip()
                    )

    def js_rules(self) -> None:
        for f in self.files:
            for code, base in f.js:
                for name, start, end in _native_dialogs(code):
                    call = " ".join(f.text[base + start : base + end].split())
                    self.add("ux.native-dialog", f"native {name}() dialog", f.where(base + start), call)

    def css_rules(self) -> None:
        self._caps()
        self._gradients()
        self._radius()
        self._shadows()
        for f in self.files:
            if len(f.sheet.important) > 10:
                self.add(
                    "css.important",
                    f"{len(f.sheet.important)} uses of !important",
                    f.at(f.sheet.important[0]),
                )
            if f.css_text and not re.search(r"--[\w-]+\s*:", f.css_text):
                hexes = {_norm_hex(h) for h in re.findall(r"#[0-9a-fA-F]{3,8}\b", f.css_text)}
                if len(hexes) > 12:
                    self.add(
                        "css.hardcoded-colors",
                        f"{len(hexes)} distinct hex colours and no custom properties",
                        f.at(f.sheet.rules[0].line if f.sheet.rules else 1),
                        ", ".join(sorted(hexes)[:8]) + " …",
                    )

    def _caps(self) -> None:
        for r in self.rules:
            tt = r.get("text-transform")
            ls = r.get("letter-spacing")
            fs = r.get("font-size")
            if not (tt and ls and fs) or tt.value.strip().lower() != "uppercase":
                continue
            local = {d.prop: d.value for d in r.decls if d.prop.startswith("--")}
            size = self.px(self.resolve(fs.value, local))
            spacing_raw = (self.resolve(ls.value, local) or "").strip().lower()
            if size is None or size > 13:
                continue
            m = _PX_RE.match(spacing_raw)
            if not m:
                continue
            num, unit = float(m.group(1)), m.group(2) or "px"
            em = num if unit == "em" else (num * 16 if unit == "rem" else num) / size if size else 0
            if em >= 0.08:
                self.add(
                    "type.caps-eyebrow",
                    f"`{r.selector}`: {size:g}px uppercase with {ls.value} tracking",
                    f"{r.file}:{tt.line}",
                    f"text-transform: uppercase; letter-spacing: {ls.value}; font-size: {fs.value}",
                )

    def _gradients(self) -> None:
        for r in self.rules:
            local = {d.prop: d.value for d in r.decls if d.prop.startswith("--")}
            for d in r.decls:
                if "gradient(" not in d.value.lower() and "var(" not in d.value:
                    continue
                value = self.resolve(d.value, local)
                if not value:
                    continue
                for m in _GRADIENT_RE.finditer(value):
                    end = _skip_parens(value, m.end() - 1)
                    args = value[m.end() : end - 1]
                    if _purple_blue(args):
                        self.add(
                            "slop.purple-gradient",
                            "a purple-to-blue gradient",
                            f"{r.file}:{d.line}",
                            value[m.start() : end],
                        )
                        break
        tw = re.compile(
            rf"class(?:Name)?\s*=\s*[\"'][^\"']*\bfrom-{_TW_PURPLE_BLUE}-\d+[^\"']*\bto-{_TW_PURPLE_BLUE}-\d+"
            rf"|class(?:Name)?\s*=\s*[\"'][^\"']*\bto-{_TW_PURPLE_BLUE}-\d+[^\"']*\bfrom-{_TW_PURPLE_BLUE}-\d+"
        )
        for f in self.files:
            for m in tw.finditer(f.markup):
                if re.search(rf"\bvia-(?!{_TW_PURPLE_BLUE}-)", m.group(0)):
                    continue
                self.add(
                    "slop.purple-gradient",
                    "a purple-to-blue gradient (utility classes)",
                    f.where(m.start()),
                    m.group(0),
                )

    def _radius(self) -> None:
        values: list[tuple[str, str]] = []
        for r in self.rules:
            d = r.get("border-radius")
            if d:
                local = {x.prop: x.value for x in r.decls if x.prop.startswith("--")}
                v = " ".join((self.resolve(d.value, local) or d.value).lower().split())
                values.append((v, f"{r.file}:{d.line}"))
        if len(values) < 8:
            return
        tally: dict[str, int] = {}
        for v, _ in values:
            if not re.fullmatch(r"0(px|rem|em|%)?", v):
                tally[v] = tally.get(v, 0) + 1
        if not tally:
            return
        top, count = max(tally.items(), key=lambda kv: kv[1])
        if count / len(values) >= 0.85:
            where = next(w for v, w in values if v == top)
            self.add(
                "slop.uniform-radius",
                f"border-radius {top} on {count} of {len(values)} rules",
                where,
                f"border-radius: {top}",
            )

    def _shadows(self) -> None:
        seen: dict[str, tuple[set[str], str]] = {}
        for r in self.rules:
            d = r.get("box-shadow")
            if not d:
                continue
            local = {x.prop: x.value for x in r.decls if x.prop.startswith("--")}
            v = " ".join((self.resolve(d.value, local) or d.value).lower().split())
            if v == "none" or not _soft(v):
                continue
            sels, where = seen.setdefault(v, (set(), f"{r.file}:{d.line}"))
            sels.update(s for s in r.selectors() if not re.search(r":(hover|focus|active)", s))
        for v, (sels, where) in seen.items():
            if len(sels) >= 6:
                self.add(
                    "slop.soft-shadow-everywhere",
                    f"the same soft shadow on {len(sels)} selectors",
                    where,
                    f"box-shadow: {v}",
                )

    def fonts(self) -> None:
        stacks = [
            (fams, w) for fams, w in self.font_stacks() if not ({"monospace", "ui-monospace"} & set(fams))
        ]
        real: dict[str, str] = {}
        firsts: dict[str, str] = {}
        for fams, where in stacks:
            first = fams[0]
            if "icon" in first or "awesome" in first:
                continue
            firsts.setdefault(first, where)
            if first not in _GENERIC:
                real.setdefault(first, where)
        if len(real) > 3:
            names = list(real)
            self.add(
                "type.too-many-families",
                f"{len(real)} font families: {', '.join(names)}",
                real[names[3]],
                ", ".join(names),
            )
        if len(firsts) == 1:
            only, where = next(iter(firsts.items()))
            if only in _DEFAULT_FACES:
                self.add("type.default-face", f"every font stack starts with {only}", where, only)

    def spinners(self) -> None:
        first: str | None = None
        for r in self.rules:
            if any(_SPINNER_RE.search(s) for s in r.selectors()):
                first = f"{r.file}:{r.line}"
                break
        if first is None:
            for f in self.files:
                m = re.search(r"class(?:Name)?\s*=\s*[\"'][^\"']*(spinner|loader\b)", f.markup, re.I)
                if m and f.ext not in CSS_EXT:
                    first = f.where(m.start())
                    break
        if first is None:
            return
        if any(re.search(r"progress|aria-valuenow", f.text, re.I) for f in self.files):
            return
        self.add("ux.spinner-only", "a spinner with no progress anywhere", first)

    def run(self) -> list[Finding]:
        self.contrast()
        self.focus()
        self.target_size()
        self.reduced_motion()
        self.markup_rules()
        self.js_rules()
        self.css_rules()
        self.fonts()
        self.spinners()
        return self.out


def _norm_hex(h: str) -> str:
    h = h.lower()
    if len(h) in (4, 5):
        h = "#" + "".join(c * 2 for c in h[1:])
    return h


def _last_compound(selector: str) -> str:
    parts = re.split(r"\s*[\s>+~]\s*", selector.strip())
    return parts[-1] if parts else selector


def _focus_base(selector: str) -> str:
    s = re.sub(r":not\([^()]*\)", "", selector)
    s = re.sub(r":(focus-visible|focus-within|focus|hover|active)\b", "", s)
    return " ".join(s.split())


def _removes_outline(d: Decl) -> bool:
    v = d.value.strip().lower()
    if d.prop == "outline":
        return v in ("none", "0", "0px", "0 none", "none 0")
    if d.prop == "outline-style":
        return v == "none"
    if d.prop == "outline-width":
        return v in ("0", "0px")
    return False


def _fill_only_replacement(r: CssRule) -> bool:
    """A focus rule that changes only a background or text colour: visible to some, faint to others."""
    if not any(":focus" in s for s in r.selectors()):
        return False
    return any(
        d.prop in ("background", "background-color", "color")
        and d.value.strip().lower() not in ("none", "inherit")
        for d in r.decls
    )


def _has_replacement(r: CssRule) -> bool:
    """A focus rule that swaps the outline for a ring, border or underline still shows focus."""
    if not any(":focus" in s for s in r.selectors()):
        return False
    for d in r.decls:
        v = d.value.strip().lower()
        if d.prop == "box-shadow" and v != "none":
            return True
        if d.prop in ("border", "border-color", "border-bottom", "border-bottom-color") and v not in (
            "none",
            "0",
        ):
            return True
        if d.prop == "text-decoration" and "underline" in v:
            return True
    return False


def _soft(shadow: str) -> bool:
    """True when the first shadow has a blur radius above 0."""
    first = _split_top(shadow, ",")[0]
    lengths = [t for t in first.split() if re.fullmatch(r"-?\d*\.?\d+(px|rem|em)?", t)]
    if len(lengths) < 3:
        return False
    m = re.match(r"-?\d*\.?\d+", lengths[2])
    return bool(m and float(m.group(0)) > 0)


def _purple_blue(args: str) -> bool:
    stops = []
    for part in _split_top(args, ","):
        for tok in _COLOR_TOKEN_RE.findall(part):
            c = try_parse_color(tok)
            if c is not None:
                stops.append(c)
                break
    stops = [c for c in stops if c.a > 0]
    if len(stops) < 2:
        return False
    low, high = PURPLE_BLUE_HUES
    for c in stops:
        _, chroma, hue = to_oklch(c)
        if chroma < 0.05 or not low <= hue <= high:
            return False
    return True


def _text_of(inner: str) -> str:
    text = _TAG_RE.sub(" ", inner)
    text = re.sub(r"\{[^{}]*\}", " ", text)
    return " ".join(html.unescape(text).split())


def _is_title_case(text: str) -> bool:
    words = re.findall(r"[A-Za-z][A-Za-z'’-]*", text)
    if len(words) < 3:
        return False
    capitalised = 0
    for i, w in enumerate(words):
        if w.isupper() and len(w) > 1:
            continue  # acronym
        if i > 0 and w.lower() in _SMALL_WORDS:
            continue
        if not w[0].isupper():
            return False
        if i > 0:
            capitalised += 1
    return capitalised >= 2


# --- public API -----------------------------------------------------------------------------------------


def collect_files(paths: Iterable[str | os.PathLike[str]]) -> list[Path]:
    """Files to lint under ``paths`` (files or folders). Skips dependency/build folders and minified files.

    Raises :class:`FileNotFoundError` for a path that does not exist."""
    out: list[Path] = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            raise FileNotFoundError(str(path))
        if path.is_file():
            out.append(path)
            continue
        for root, dirs, files in os.walk(path):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".venv"))
            for name in sorted(files):
                if name.lower().endswith(EXTENSIONS) and ".min." not in name:
                    out.append(Path(root) / name)
    seen: set[Path] = set()
    unique = []
    for f in out:
        if f not in seen:
            seen.add(f)
            unique.append(f)
    return unique


def lint_sources(sources: Mapping[str, str], roast: bool = False) -> Report:
    """Lint in-memory files: ``{"page.html": "<html>…", "app.css": "…"}``."""
    files = [_load(name, text) for name, text in sources.items() if name.lower().endswith(EXTENSIONS)]
    # Each page (HTML-like or Markdown file) is linted together with the shared stylesheets and scripts, so
    # custom properties and set-wide rules (fonts, radius, focus styles) never leak from one page to another.
    pages = [f for f in files if f.ext in MARKUP_EXT or f.ext == ".md"]
    shared = [f for f in files if f.ext not in MARKUP_EXT and f.ext != ".md"]
    scopes = [[page, *shared] for page in pages] if pages else [files]
    findings: list[Finding] = []
    seen: set[tuple[str, str, str]] = set()
    for scope in scopes:
        for finding in _Linter(scope).run():
            key = (finding.rule, finding.where, finding.message)
            if key not in seen:
                seen.add(key)
                findings.append(finding)
    findings = collapse_repeats(findings)
    if roast:
        from .roast import roast_for

        findings = [f.with_roast(roast_for(f)) for f in findings]
    return Report(findings, files=len(files), title="Design Maniac lint")


#: An info-level rule seen more often than this in one run is reported once, with a count and examples.
COLLAPSE_AFTER = 5


def collapse_repeats(findings: list[Finding], limit: int = COLLAPSE_AFTER) -> list[Finding]:
    """Errors and warnings always stay one per place. Repeated info notes become one finding per rule."""
    groups: dict[str, list[Finding]] = {}
    for f in findings:
        if f.severity == "info":
            groups.setdefault(f.rule, []).append(f)
    out: list[Finding] = []
    done: set[str] = set()
    for f in findings:
        items = groups.get(f.rule, []) if f.severity == "info" else []
        if len(items) <= limit:
            out.append(f)
            continue
        if f.rule in done:
            continue
        done.add(f.rule)
        examples = ", ".join(i.where for i in items[:3])
        out.append(replace(f, message=f"{len(items)} places: {f.message}", evidence=f"e.g. {examples}"))
    return out


def lint(paths: Iterable[str | os.PathLike[str]], roast: bool = False) -> Report:
    """Lint files and folders. Each page is checked with the shared CSS/JS files found alongside it."""
    sources = {}
    for f in collect_files(paths):
        sources[str(f)] = f.read_text(encoding="utf-8", errors="replace")
    return lint_sources(sources, roast=roast)
