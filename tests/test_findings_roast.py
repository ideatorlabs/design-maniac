import json

import pytest

from designmaniac import ROASTS, RULES, Finding, Report, lint_sources, roast_for
from designmaniac.findings import rule_url
from designmaniac.roast import _FALLBACK

EMOJI_RANGES = [(0x1F000, 0x1FAFF), (0x2600, 0x27BF)]


def emoji_count(text: str) -> int:
    return sum(any(lo <= ord(ch) <= hi for lo, hi in EMOJI_RANGES) for ch in text)


def test_every_rule_has_two_or_three_kind_short_lines():
    assert set(ROASTS) == set(RULES)
    for rule, lines in ROASTS.items():
        assert 2 <= len(lines) <= 3, rule
        for line in lines:
            assert len(line) <= 90, line
            assert emoji_count(line) <= 1, line
            assert "you " not in line.lower() and "your " not in line.lower(), line


def test_roast_is_deterministic():
    f = Finding("slop.purple-gradient", "info", "x", "a.css:3")
    assert roast_for(f) == roast_for(Finding("slop.purple-gradient", "info", "y", "a.css:3"))
    assert roast_for(f) in ROASTS["slop.purple-gradient"]
    assert roast_for(Finding("dtcg.value", "error", "x", "t")) in _FALLBACK


def test_roast_only_when_asked():
    src = {"a.css": ".n { color: #999; background: #fff; }"}
    plain = lint_sources(src)
    assert all(f.roast == "" for f in plain.findings)
    assert "Roast:" not in plain.to_markdown()
    assert "roast" not in json.loads(plain.to_json())["findings"][0]
    roasted = lint_sources(src, roast=True)
    assert roasted.findings[0].roast in ROASTS["a11y.contrast"]
    assert "Roast:" in roasted.to_markdown()
    assert roasted.to_markdown() == lint_sources(src, roast=True).to_markdown()


def test_report_markdown_json_and_exit_codes():
    findings = [
        Finding("b", "info", "minor", "z.css:10"),
        Finding("a", "error", "broken", "a.css:2", evidence="x", fix="do y", source="WCAG 2.2"),
        Finding("c", "warning", "meh", "a.css:12"),
        Finding("d", "warning", "doc level", "tokens"),
    ]
    report = Report(findings, files=2)
    assert [f.rule for f in report.findings] == ["a", "c", "d", "b"]
    assert report.counts() == {"error": 1, "warning": 2, "info": 1}
    md = report.to_markdown()
    assert "Checked 2 files: 1 error, 2 warnings, 1 info." in md
    assert "- **error** `a` at `a.css:2`: broken" in md
    assert "Fix: do y" in md and "Source: WCAG 2.2 (checked 2026-12-07)" in md
    data = json.loads(report.to_json())
    assert data["summary"] == {"files": 2, "error": 1, "warning": 2, "info": 1}
    assert data["findings"][0]["checked"] == "2026-12-07"
    assert report.exit_code("error") == 1
    assert report.exit_code("never") == 0
    assert Report([findings[0]]).exit_code("warning") == 0
    assert Report([findings[0]]).exit_code("info") == 1
    with pytest.raises(ValueError):
        report.exit_code("sometimes")
    empty = Report()
    assert "Nothing to report." in empty.to_markdown()
    assert empty.summary() == "0 errors, 0 warnings, 0 info."
    empty.extend([findings[0]])
    assert empty.counts()["info"] == 1
    assert rule_url("a11y.contrast").endswith("/rules/#a11y.contrast")
