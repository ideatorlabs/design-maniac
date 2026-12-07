"""The built-in TOML reader used on Python 3.10 (and tested on every version)."""

import datetime as dt
import sys
from pathlib import Path

import pytest

from designmaniac._toml import TomlError, loads
from designmaniac.brief import brief_template

BRIEFS = sorted((Path(__file__).resolve().parent.parent / "examples" / "briefs").glob("*.toml"))

DOC = r'''
# a comment
title = "Basic \"quoted\" \t tab \u00e9 \U0001F600"   # trailing comment
literal = 'C:\path\no-escapes'
"quoted key" = 1
dotted.inner = true
neg = -12
big = 1_000
pi = 3.14
exp = 1e3
off = false
day = 2026-11-20
multi = """
first line
second \
    joined"""
raw = LQ
keep \n as is LQ
empty_arr = []
nested = [[1, 2], ["a"], { x = 1 }]
spread = [
  "a",   # comment inside an array
  "b",
]

[table]
key = "value"
inline = { name = "n", url = "https://example.com", deep = { a = 1 } }
empty_inline = {}

[table.sub]
x = 1

[[items]]
name = "one"

[[items]]
name = "two"

[items.extra]
flag = true
'''.replace("LQ", "'" * 3)


def test_reads_the_subset():
    data = loads(DOC)
    assert data["title"] == 'Basic "quoted" \t tab \u00e9 \U0001f600'
    assert data["literal"] == r"C:\path\no-escapes"
    assert data["quoted key"] == 1
    assert data["dotted"] == {"inner": True}
    assert (data["neg"], data["big"], data["pi"], data["exp"], data["off"]) == (
        -12,
        1000,
        3.14,
        1000.0,
        False,
    )
    assert data["day"] == dt.date(2026, 11, 20)
    assert data["multi"] == "first line\nsecond joined"
    assert data["raw"] == "keep \\n as is "
    assert data["empty_arr"] == []
    assert data["nested"] == [[1, 2], ["a"], {"x": 1}]
    assert data["spread"] == ["a", "b"]
    assert data["table"]["inline"] == {"name": "n", "url": "https://example.com", "deep": {"a": 1}}
    assert data["table"]["empty_inline"] == {}
    assert data["table"]["sub"] == {"x": 1}
    assert data["items"] == [{"name": "one"}, {"name": "two", "extra": {"flag": True}}]


@pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib is 3.11+")
@pytest.mark.parametrize("text", [DOC, brief_template(), *(p.read_text() for p in BRIEFS)])
def test_matches_tomllib(text):
    import tomllib

    assert loads(text) == tomllib.loads(text)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('a = "open', "unterminated string"),
        ("a = 'open", "unterminated string"),
        ('a = """open', "unterminated string"),
        ('a = "bad \\q"', "bad escape"),
        ('a = "\\u12"', "bad unicode escape"),
        ("a = ", "expected a value"),
        ("a = 1\na = 2", "duplicate key"),
        ("a 1", "expected '='"),
        ("= 1", "expected a key"),
        ("[a\nb = 1", "expected ']'"),
        ("[[a]\nb = 1", "expected ']]'"),
        ("a = 1 2", "unexpected '2'"),
        ("a = [1 2]", "expected ',' or ']'"),
        ("a = {b = 1 c = 2}", "expected ',' or '}'"),
        ("a = {b 1}", "expected '=' in inline table"),
        ("a = 2026-13-45", "bad date"),
        ("a = 1\n[a]", "already a value"),
        ("[a]\n[[a]]", "already a table"),
        ("a = 1\n[a.b]", "is not a table"),
        ("a = 1\na.b = 2", "is not a table"),
    ],
)
def test_errors_have_line_numbers(text, message):
    with pytest.raises(TomlError) as exc:
        loads(text)
    assert message in str(exc.value)
    assert str(exc.value).startswith("line ")
