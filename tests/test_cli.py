"""CLI end to end, every command, in temporary folders."""

import json
import runpy
import sys
from pathlib import Path

import pytest

from designmaniac import __version__
from designmaniac.cli import build_parser, main
from designmaniac.tokens import dtcg_color

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
BRIEFS = EXAMPLES / "briefs"


def run(capsys, *argv):
    code = main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def write(tmp_path, name, doc):
    path = tmp_path / name
    path.write_text(json.dumps(doc) if not isinstance(doc, str) else doc)
    return str(path)


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_commands():
    sub = next(a for a in build_parser()._actions if a.dest == "command")
    assert set(sub.choices) == {"brief", "direction", "specimen", "lint", "tokens", "contrast", "palette"}


# --- brief ------------------------------------------------------------------------------------------------


def test_brief_init_and_check(capsys, tmp_path):
    target = tmp_path / "design-brief.toml"
    code, out, _ = run(capsys, "brief", "init", "-o", str(target))
    assert code == 0 and "wrote" in out and target.exists()
    code, _, err = run(capsys, "brief", "init", "-o", str(target))
    assert code == 2 and "already exists" in err
    code, out, _ = run(capsys, "brief", "check", str(target), "--today", "2026-12-07")
    assert code == 1  # the empty template has errors until it is filled in
    assert "brief.product" in out and "brief.users" not in out


def test_brief_init_default_name(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run(capsys, "brief", "init")[0] == 0
    assert (tmp_path / "design-brief.toml").exists()


@pytest.mark.parametrize("name", ["habit-tracker", "field-inspections", "retirement-dashboard"])
def test_example_briefs_check_clean(capsys, name):
    code, out, _ = run(capsys, "brief", "check", str(BRIEFS / f"{name}.toml"), "--today", "2026-12-07")
    assert code == 0, out
    code, out, _ = run(
        capsys, "brief", "check", str(BRIEFS / f"{name}.toml"), "--today", "2026-12-07", "--format", "json"
    )
    data = json.loads(out)
    assert data["summary"]["error"] == 0 and data["summary"]["warning"] == 0


def test_brief_check_errors(capsys, tmp_path):
    code, _, err = run(capsys, "brief", "check", str(tmp_path / "missing.toml"))
    assert code == 2 and "cannot read" in err
    broken = write(tmp_path, "broken.toml", "[product\nname = 1")
    code, _, err = run(capsys, "brief", "check", broken)
    assert code == 2 and "not valid TOML" in err
    code, _, err = run(capsys, "brief", "check", str(BRIEFS / "habit-tracker.toml"), "--today", "07/12/2026")
    assert code == 2 and "not a date" in err
    stale = write(tmp_path, "b.json", {"product": {"name": "x", "one_liner": "y"}, "users": [{"who": "z"}]})
    code, out, _ = run(capsys, "brief", "check", stale, "--fail-on", "warning")
    assert code == 1 and "brief.competitors" in out


# --- direction ------------------------------------------------------------------------------------------


def test_direction_writes_everything(capsys, tmp_path):
    out_dir = tmp_path / "dirs"
    code, out, _ = run(capsys, "direction", str(BRIEFS / "field-inspections.toml"), "-o", str(out_dir))
    assert code == 0 and "wrote 3 directions" in out
    names = sorted(p.name for p in out_dir.iterdir())
    expected = ["README.md", "index.html"]
    for slug in ("close-to-category", "differentiate", "stretch"):
        expected += [f"{slug}.tokens.json", f"{slug}.css", f"{slug}.md", f"{slug}.html"]
    assert names == sorted(expected)
    readme = (out_dir / "README.md").read_text()
    assert "| Energy / density / warmth / craft |" in readme
    index = (out_dir / "index.html").read_text()
    for slug in ("close-to-category", "differentiate", "stretch"):
        assert f'href="{slug}.html"' in index
    # everything written lints clean and every tokens file checks clean
    code, lint_out, _ = run(capsys, "lint", str(out_dir), "--fail-on", "warning")
    assert code == 0, lint_out
    code, check_out, _ = run(
        capsys, "tokens", "check", str(out_dir / "stretch.tokens.json"), "--fail-on", "warning"
    )
    assert code == 0, check_out


def test_direction_matches_committed_examples(tmp_path, capsys):
    """examples/directions is the CLI's own output, byte for byte."""
    for name in ("habit-tracker", "field-inspections", "retirement-dashboard"):
        out_dir = tmp_path / name
        assert run(capsys, "direction", str(BRIEFS / f"{name}.toml"), "-o", str(out_dir))[0] == 0
        committed = EXAMPLES / "directions" / name
        assert sorted(p.name for p in committed.iterdir()) == sorted(p.name for p in out_dir.iterdir())
        for path in out_dir.iterdir():
            assert path.read_text() == (committed / path.name).read_text(), f"{name}/{path.name} is stale"


def test_direction_count_and_errors(capsys, tmp_path, monkeypatch):
    out_dir = tmp_path / "one"
    assert (
        run(capsys, "direction", str(BRIEFS / "habit-tracker.toml"), "--count", "1", "-o", str(out_dir))[0]
        == 0
    )
    assert (out_dir / "close-to-category.html").exists() and not (out_dir / "stretch.html").exists()
    code, _, err = run(
        capsys, "direction", str(BRIEFS / "habit-tracker.toml"), "--count", "4", "-o", str(out_dir)
    )
    assert code == 2 and "count" in err
    empty = write(tmp_path, "empty.json", {"product": {"name": "x"}})
    code, out, err = run(capsys, "direction", empty, "-o", str(tmp_path / "x"))
    assert code == 1 and "brief.product" in out and "fix the brief" in err
    monkeypatch.chdir(tmp_path)
    assert run(capsys, "direction", str(BRIEFS / "habit-tracker.toml"))[0] == 0
    assert (tmp_path / "directions" / "index.html").exists()


# --- specimen -------------------------------------------------------------------------------------------


def tokens_doc():
    return {
        "$description": "My tokens",
        "color": {
            "$type": "color",
            "canvas": {"$value": dtcg_color("#fafafa")},
            "ink": {"$value": dtcg_color("#1a1a1a")},
            "primary": {"$value": dtcg_color("#0b6e4f")},
            "on-primary": {"$value": dtcg_color("#ffffff")},
        },
    }


def test_specimen(capsys, tmp_path):
    src = write(tmp_path, "t.tokens.json", tokens_doc())
    code, out, _ = run(capsys, "specimen", src)
    assert code == 0 and out.startswith("<!doctype html>") and "<title>My tokens</title>" in out
    page = tmp_path / "page.html"
    assert run(capsys, "specimen", src, "-o", str(page), "--title", "Mine", "--notes", "Hello")[0] == 0
    html = page.read_text()
    assert "<title>Mine</title>" in html and "<p>Hello</p>" in html
    no_desc = write(tmp_path, "plain.tokens.json", {"c": {"$type": "number", "$value": 1}})
    _, out, _ = run(capsys, "specimen", no_desc)
    assert "<title>plain.tokens</title>" in out
    bad = write(tmp_path, "bad.json", {"a": {"$value": "{b}"}})
    code, _, err = run(capsys, "specimen", bad)
    assert code == 1 and "cannot render" in err
    code, _, err = run(capsys, "specimen", str(tmp_path / "nope.json"))
    assert code == 2


# --- lint -----------------------------------------------------------------------------------------------


def test_lint_exit_codes_and_formats(capsys):
    before = str(EXAMPLES / "before")
    code, out, _ = run(capsys, "lint", before)
    assert code == 1 and "a11y.contrast" in out and out.startswith("# Design Maniac lint")
    code, out, _ = run(capsys, "lint", before, "--fail-on", "never", "--format", "json")
    data = json.loads(out)
    assert code == 0 and data["summary"]["error"] >= 3
    after = str(EXAMPLES / "after")
    assert run(capsys, "lint", after, "--fail-on", "info")[0] == 0


def test_lint_roast_is_deterministic(capsys):
    before = str(EXAMPLES / "before")
    _, first, _ = run(capsys, "lint", before, "--roast")
    _, second, _ = run(capsys, "lint", before, "--roast")
    assert first == second
    assert first.count("Roast:") == first.count("- **")
    _, plain, _ = run(capsys, "lint", before)
    assert "Roast:" not in plain


def test_lint_usage_errors(capsys, tmp_path):
    code, _, err = run(capsys, "lint", str(tmp_path / "missing"))
    assert code == 2 and "no such file" in err
    (tmp_path / "notes.txt").write_text("hi")
    code, _, err = run(capsys, "lint", str(tmp_path))
    assert code == 2 and "no lintable files" in err
    with pytest.raises(SystemExit) as exc:
        main(["lint"])
    assert exc.value.code == 2
    with pytest.raises(SystemExit):
        main(["lint", ".", "--fail-on", "sometimes"])


# --- tokens, contrast, palette --------------------------------------------------------------------------


def test_tokens_check(capsys, tmp_path):
    good = write(tmp_path, "good.tokens.json", tokens_doc())
    code, out, _ = run(capsys, "tokens", "check", good)
    assert code == 0
    assert "color.on-primary on color.primary:" in out and "passes AA" in out
    weak_doc = tokens_doc()
    weak_doc["color"]["on-primary"]["$value"] = dtcg_color("#6a9a8a")
    weak = write(tmp_path, "weak.tokens.json", weak_doc)
    code, out, _ = run(capsys, "tokens", "check", weak, "--fail-on", "warning", "--format", "json")
    assert code == 1
    assert any(f["rule"] == "tokens.contrast" for f in json.loads(out)["findings"])
    bad = write(tmp_path, "bad.tokens.json", {"a": {"$value": "{b}"}})
    code, out, _ = run(capsys, "tokens", "check", bad)
    assert code == 1 and "bad.tokens.json#a" in out and "tokens.contrast" not in out


def test_tokens_check_io_errors(capsys, tmp_path):
    code, _, err = run(capsys, "tokens", "check", str(tmp_path / "nope.json"))
    assert code == 2 and "no such file" in err
    broken = write(tmp_path, "broken.json", "{not json")
    code, _, err = run(capsys, "tokens", "check", broken)
    assert code == 2 and "not valid JSON" in err


def test_tokens_export(capsys, tmp_path):
    src = write(tmp_path, "t.tokens.json", tokens_doc())
    code, out, _ = run(capsys, "tokens", "export", src, "--to", "css", "--prefix", "x")
    assert code == 0 and "--x-color-primary:" in out
    target = tmp_path / "theme.css"
    code, out, _ = run(capsys, "tokens", "export", src, "--to", "tailwind", "-o", str(target))
    assert code == 0 and "@theme {" in target.read_text()
    bad = write(tmp_path, "bad.json", {"a": {"$value": "{b}"}})
    code, _, err = run(capsys, "tokens", "export", bad, "--to", "css")
    assert code == 1 and "cannot export" in err


def test_contrast(capsys):
    code, out, _ = run(capsys, "contrast", "#777", "white")
    assert code == 0
    assert out.splitlines()[0] == "#777 on white: 4.48:1"
    assert "AA normal   fail" in out and "AA large    pass" in out
    code, _, err = run(capsys, "contrast", "#777", "nope")
    assert code == 2 and "not a colour" in err


def test_palette(capsys, tmp_path):
    code, out, _ = run(capsys, "palette", "#2f5bff")
    assert code == 0
    assert out.splitlines()[0].split() == ["step", "hex", "on", "white", "on", "black"]
    assert len(out.splitlines()) == 12
    code, out, _ = run(capsys, "palette", "#2f5bff", "--steps", "5", "--export", "css", "--name", "blue")
    assert code == 0 and "--blue-50:" in out and "--blue-950:" in out
    target = tmp_path / "p.css"
    assert run(capsys, "palette", "teal", "--export", "css", "-o", str(target))[0] == 0
    assert "--brand-500:" in target.read_text()
    assert run(capsys, "palette", "nope")[0] == 2
    assert run(capsys, "palette", "#fff", "--steps", "1")[0] == 2


def test_io_error_on_output(capsys, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    src = write(tmp_path, "t.tokens.json", tokens_doc())
    code, _, err = run(capsys, "tokens", "export", src, "--to", "css", "-o", str(blocker / "sub" / "x.css"))
    assert code == 2 and err


def test_python_dash_m(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["designmaniac", "contrast", "#000", "#fff"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("designmaniac", run_name="__main__")
    assert exc.value.code == 0
    assert "21.00:1" in capsys.readouterr().out
