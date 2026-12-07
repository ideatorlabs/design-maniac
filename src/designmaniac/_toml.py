"""A small TOML reader for design briefs on Python 3.10 (3.11+ uses the standard library's ``tomllib``).

It covers what briefs need: comments, ``[tables]``, ``[[arrays of tables]]``, dotted and quoted keys,
basic and literal strings (single and multi-line), integers, floats, booleans, local dates, arrays (across
lines) and inline tables. Anything else raises :class:`TomlError` with a line number.
"""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any

__all__ = ["TomlError", "loads"]


class TomlError(ValueError):
    """The text is not TOML this reader understands."""


_BARE_KEY = re.compile(r"[A-Za-z0-9_-]+")
_NUMBER = re.compile(r"[+-]?(?:0|[1-9](?:_?\d)*)(?:\.\d(?:_?\d)*)?(?:[eE][+-]?\d(?:_?\d)*)?")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?![\dT:])")
_ESCAPES = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", '"': '"', "\\": "\\"}


class _Parser:
    def __init__(self, text: str) -> None:
        self.s = text.replace("\r\n", "\n")
        self.i = 0

    # low-level ------------------------------------------------------------------------------------------

    def error(self, msg: str) -> TomlError:
        line = self.s.count("\n", 0, self.i) + 1
        return TomlError(f"line {line}: {msg}")

    def peek(self, n: int = 1) -> str:
        return self.s[self.i : self.i + n]

    def skip_ws(self) -> None:
        while self.i < len(self.s) and self.s[self.i] in " \t":
            self.i += 1

    def skip_comment(self) -> None:
        if self.peek() == "#":
            while self.i < len(self.s) and self.s[self.i] != "\n":
                self.i += 1

    def skip_blank(self) -> None:
        """Whitespace, newlines and comments (inside arrays)."""
        while self.i < len(self.s):
            self.skip_ws()
            self.skip_comment()
            if self.peek() == "\n":
                self.i += 1
            else:
                return

    def end_of_line(self) -> None:
        self.skip_ws()
        self.skip_comment()
        if self.i < len(self.s):
            if self.peek() != "\n":
                raise self.error(f"unexpected {self.peek()!r}")
            self.i += 1

    # keys -----------------------------------------------------------------------------------------------

    def key(self) -> list[str]:
        parts = []
        while True:
            self.skip_ws()
            ch = self.peek()
            if ch == '"':
                parts.append(self.basic_string())
            elif ch == "'":
                parts.append(self.literal_string())
            else:
                m = _BARE_KEY.match(self.s, self.i)
                if not m:
                    raise self.error("expected a key")
                parts.append(m.group(0))
                self.i = m.end()
            self.skip_ws()
            if self.peek() != ".":
                return parts
            self.i += 1

    # values ---------------------------------------------------------------------------------------------

    def value(self) -> Any:
        self.skip_ws()
        ch = self.peek()
        if self.peek(3) == '"""':
            return self.multiline('"""')
        if self.peek(3) == "'''":
            return self.multiline("'''")
        if ch == '"':
            return self.basic_string()
        if ch == "'":
            return self.literal_string()
        if ch == "[":
            return self.array()
        if ch == "{":
            return self.inline_table()
        for word, val in (("true", True), ("false", False)):
            if self.s.startswith(word, self.i):
                self.i += len(word)
                return val
        m = _DATE.match(self.s, self.i)
        if m:
            self.i = m.end()
            try:
                return _dt.date.fromisoformat(m.group(0))
            except ValueError as exc:
                raise self.error(f"bad date {m.group(0)!r}") from exc
        m = _NUMBER.match(self.s, self.i)
        if m and m.group(0):
            self.i = m.end()
            text = m.group(0).replace("_", "")
            return float(text) if any(c in text for c in ".eE") else int(text)
        raise self.error("expected a value")

    def basic_string(self) -> str:
        self.i += 1
        out: list[str] = []
        while True:
            if self.i >= len(self.s) or self.peek() == "\n":
                raise self.error("unterminated string")
            ch = self.s[self.i]
            if ch == '"':
                self.i += 1
                return "".join(out)
            if ch == "\\":
                out.append(self.escape())
                continue
            out.append(ch)
            self.i += 1

    def escape(self) -> str:
        code = self.s[self.i + 1 : self.i + 2]
        if code in _ESCAPES:
            self.i += 2
            return _ESCAPES[code]
        if code in ("u", "U"):
            size = 4 if code == "u" else 8
            digits = self.s[self.i + 2 : self.i + 2 + size]
            if not re.fullmatch(f"[0-9a-fA-F]{{{size}}}", digits):
                raise self.error("bad unicode escape")
            self.i += 2 + size
            return chr(int(digits, 16))
        raise self.error(f"bad escape \\{code}")

    def literal_string(self) -> str:
        end = self.s.find("'", self.i + 1)
        nl = self.s.find("\n", self.i + 1)
        if end < 0 or (0 <= nl < end):
            raise self.error("unterminated string")
        text = self.s[self.i + 1 : end]
        self.i = end + 1
        return text

    def multiline(self, quote: str) -> str:
        self.i += 3
        if self.peek() == "\n":
            self.i += 1
        out: list[str] = []
        while True:
            if self.i >= len(self.s):
                raise self.error("unterminated string")
            if self.s.startswith(quote, self.i):
                self.i += 3
                return "".join(out)
            ch = self.s[self.i]
            if quote == '"""' and ch == "\\":
                if self.s[self.i + 1 : self.i + 2] == "\n":  # line-ending backslash trims whitespace
                    self.i += 2
                    while self.i < len(self.s) and self.s[self.i] in " \t\n":
                        self.i += 1
                    continue
                out.append(self.escape())
                continue
            out.append(ch)
            self.i += 1

    def array(self) -> list[Any]:
        self.i += 1
        items: list[Any] = []
        while True:
            self.skip_blank()
            if self.peek() == "]":
                self.i += 1
                return items
            items.append(self.value())
            self.skip_blank()
            if self.peek() == ",":
                self.i += 1
            elif self.peek() == "]":
                self.i += 1
                return items
            else:
                raise self.error("expected ',' or ']' in array")

    def inline_table(self) -> dict[str, Any]:
        self.i += 1
        table: dict[str, Any] = {}
        self.skip_ws()
        if self.peek() == "}":
            self.i += 1
            return table
        while True:
            keys = self.key()
            self.skip_ws()
            if self.peek() != "=":
                raise self.error("expected '=' in inline table")
            self.i += 1
            self.assign(table, keys, self.value())
            self.skip_ws()
            if self.peek() == ",":
                self.i += 1
                continue
            if self.peek() == "}":
                self.i += 1
                return table
            raise self.error("expected ',' or '}' in inline table")

    # structure ------------------------------------------------------------------------------------------

    def assign(self, table: dict[str, Any], keys: list[str], value: Any) -> None:
        for k in keys[:-1]:
            table = table.setdefault(k, {})
            if not isinstance(table, dict):
                raise self.error(f"key {k!r} is not a table")
        if keys[-1] in table:
            raise self.error(f"duplicate key {'.'.join(keys)!r}")
        table[keys[-1]] = value

    def walk(self, root: dict[str, Any], keys: list[str], array: bool) -> dict[str, Any]:
        node: Any = root
        for k in keys[:-1]:
            node = node.setdefault(k, {})
            if isinstance(node, list):
                node = node[-1]
            if not isinstance(node, dict):
                raise self.error(f"key {k!r} is not a table")
        last = keys[-1]
        if array:
            arr = node.setdefault(last, [])
            if not isinstance(arr, list):
                raise self.error(f"{last!r} is already a table")
            arr.append({})
            return arr[-1]
        if last in node and not isinstance(node[last], dict):
            raise self.error(f"{last!r} is already a value")
        return node.setdefault(last, {})

    def parse(self) -> dict[str, Any]:
        root: dict[str, Any] = {}
        current = root
        while True:
            self.skip_blank()
            if self.i >= len(self.s):
                return root
            if self.peek(2) == "[[":
                self.i += 2
                keys = self.key()
                if self.peek(2) != "]]":
                    raise self.error("expected ']]'")
                self.i += 2
                current = self.walk(root, keys, array=True)
            elif self.peek() == "[":
                self.i += 1
                keys = self.key()
                if self.peek() != "]":
                    raise self.error("expected ']'")
                self.i += 1
                current = self.walk(root, keys, array=False)
            else:
                keys = self.key()
                self.skip_ws()
                if self.peek() != "=":
                    raise self.error("expected '='")
                self.i += 1
                self.assign(current, keys, self.value())
            self.end_of_line()


def loads(text: str) -> dict[str, Any]:
    """Parse TOML text into a dict (the subset described in the module docstring)."""
    return _Parser(text).parse()
