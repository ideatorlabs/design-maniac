"""The Agent Skill follows the spec (https://agentskills.io/specification, checked 2026-12-07) and only uses
commands the CLI has. The README is checked by the coordinator's own tests once it is rewritten."""

from __future__ import annotations

import re
from pathlib import Path

from designmaniac.cli import build_parser

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "design-maniac"


def frontmatter() -> tuple[dict[str, str], str]:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    head, body = text[4:].split("\n---\n", 1)
    fields = {}
    for line in head.splitlines():
        if line and not line.startswith(" ") and ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields, body


def test_skill_frontmatter_follows_the_spec() -> None:
    fields, body = frontmatter()
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fields["name"]) and fields["name"] == SKILL.name
    assert 1 <= len(fields["description"]) <= 1024
    assert len(fields.get("compatibility", "")) <= 500
    assert set(fields) <= {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    assert len(body.splitlines()) < 500


def test_skill_references_exist() -> None:
    _, body = frontmatter()
    refs = set(re.findall(r"`(references/[a-z0-9-]+\.md)`", body))
    for ref in refs:
        assert (SKILL / ref).is_file(), ref


def test_skill_commands_exist() -> None:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for ref in (SKILL / "references").glob("*.md"):
        text += ref.read_text(encoding="utf-8")
    sub = next(a for a in build_parser()._actions if a.dest == "command")
    used = set(re.findall(r"\bdesignmaniac ([a-z]+)\b", text))
    assert used, "the skill should show at least one command"
    assert used <= set(sub.choices), used - set(sub.choices)  # type: ignore[union-attr]


def test_readme_python_blocks_run(capsys, monkeypatch) -> None:
    import re as _re
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    monkeypatch.chdir(root)
    blocks = _re.findall(
        r"```python\n(.*?)```", (root / "README.md").read_text(encoding="utf-8"), flags=_re.S
    )
    assert len(blocks) == 2
    for block in blocks:
        exec(compile(block, "README.md", "exec"), {"__name__": "readme"})
    out = capsys.readouterr().out
    assert "close to category" in out and "Atkinson Hyperlegible" in out
    assert "warning  ux.native-dialog" in out and "jump scare" in out
