"""Findings and reports shared by the linter and the token validator.

A finding says what is wrong, where, the evidence, how to fix it, and the source the rule comes from.
There are no scores.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, replace
from typing import Literal

__all__ = ["CHECKED", "RULES_URL", "SEVERITIES", "Finding", "Report", "Severity", "rule_url"]

Severity = Literal["error", "warning", "info"]
SEVERITIES: dict[str, int] = {"info": 0, "warning": 1, "error": 2}
FAIL_ON = ("error", "warning", "info", "never")

RULES_URL = "https://ideatorlabs.github.io/design-maniac/rules/"
CHECKED = "2026-12-07"


def rule_url(rule: str) -> str:
    """Documentation link for a rule id."""
    return f"{RULES_URL}#{rule}"


@dataclass(frozen=True)
class Finding:
    """One problem found in a file or a token document."""

    rule: str
    severity: Severity
    message: str
    where: str = ""
    evidence: str = ""
    fix: str = ""
    source: str = ""
    checked: str = CHECKED
    roast: str = ""

    def with_roast(self, line: str) -> Finding:
        return replace(self, roast=line)

    def to_dict(self) -> dict[str, str]:
        data = asdict(self)
        if not self.roast:
            data.pop("roast")
        return data


def _sort_key(f: Finding) -> tuple[int, str, int, str]:
    path, _, line = f.where.rpartition(":")
    if path and line.isdigit():
        return (-SEVERITIES[f.severity], path, int(line), f.rule)
    return (-SEVERITIES[f.severity], f.where, 0, f.rule)


@dataclass
class Report:
    """A list of findings plus how many files were looked at."""

    findings: list[Finding] = field(default_factory=list)
    files: int = 0
    title: str = "Design Maniac"

    def __post_init__(self) -> None:
        self.findings = sorted(self.findings, key=_sort_key)

    def extend(self, findings: Iterable[Finding]) -> None:
        self.findings = sorted([*self.findings, *findings], key=_sort_key)

    def counts(self) -> dict[str, int]:
        out = {"error": 0, "warning": 0, "info": 0}
        for f in self.findings:
            out[f.severity] += 1
        return out

    def at_or_above(self, severity: str) -> list[Finding]:
        level = SEVERITIES[severity]
        return [f for f in self.findings if SEVERITIES[f.severity] >= level]

    def exit_code(self, fail_on: str = "error") -> int:
        """1 when any finding is at or above ``fail_on`` (``never`` always gives 0), else 0."""
        if fail_on not in FAIL_ON:
            raise ValueError(f"fail_on must be one of {', '.join(FAIL_ON)}")
        if fail_on == "never":
            return 0
        return 1 if self.at_or_above(fail_on) else 0

    def summary(self) -> str:
        c = self.counts()

        def plural(n: int, word: str) -> str:
            return f"{n} {word}{'' if n == 1 else 's'}"

        files = f"Checked {plural(self.files, 'file')}: " if self.files else ""
        return f"{files}{plural(c['error'], 'error')}, {plural(c['warning'], 'warning')}, {c['info']} info."

    def to_markdown(self) -> str:
        lines = [f"# {self.title}", "", self.summary(), ""]
        if not self.findings:
            lines.append("Nothing to report.")
        for f in self.findings:
            where = f" at `{f.where}`" if f.where else ""
            lines.append(f"- **{f.severity}** `{f.rule}`{where}: {f.message}")
            if f.evidence:
                lines.append(f"  - Evidence: `{f.evidence}`")
            if f.fix:
                lines.append(f"  - Fix: {f.fix}")
            if f.source:
                lines.append(f"  - Source: {f.source} (checked {f.checked})")
            if f.roast:
                lines.append(f"  - Roast: {f.roast}")
        return "\n".join(lines) + "\n"

    def to_json(self) -> str:
        data = {
            "summary": {"files": self.files, **self.counts()},
            "findings": [f.to_dict() for f in self.findings],
        }
        return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
