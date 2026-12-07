"""Each lint rule gets a failing and a passing fixture, plus realistic clean and sloppy pages."""

import pytest

from designmaniac.lint import RULES, collect_files, lint, lint_sources, parse_css


def found(sources, rule=None):
    report = lint_sources(sources)
    return [f for f in report.findings if rule is None or f.rule == rule]


def page(css="", body="", head="", script=""):
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8">{head}<style>{css}</style></head>'
        f"<body>{body}<script>{script}</script></body></html>"
    )


CASES = {
    "a11y.contrast": (
        {"a.css": ".note { color: #999; background: #fff; }"},
        {"a.css": ".note { color: #595959; background: #fff; }"},
    ),
    "a11y.focus-hidden": (
        {"a.css": "button:focus { outline: none; }"},
        {"a.css": "button:focus { outline: none; }\nbutton:focus-visible { outline: 2px solid #000; }"},
    ),
    "a11y.target-size": (
        {"a.css": ".btn { height: 20px; }"},
        {"a.css": ".btn { min-height: 44px; }"},
    ),
    "a11y.reduced-motion": (
        {
            "a.css": ".x { animation: spin 1s infinite; }\n"
            "@keyframes spin { to { transform: rotate(1turn); } }"
        },
        {
            "a.css": ".x { animation: spin 1s infinite; }\n"
            "@keyframes spin { to { transform: rotate(1turn); } }\n"
            "@media (prefers-reduced-motion: reduce) { .x { animation: none; } }"
        },
    ),
    "a11y.img-alt": (
        {"a.html": page(body='<img src="a.png">')},
        {"a.html": page(body='<img src="a.png" alt="A cup of tea"><img src="b.png" alt="">')},
    ),
    "a11y.zoom-blocked": (
        {"a.html": page(head='<meta name="viewport" content="width=device-width, user-scalable=no">')},
        {"a.html": page(head='<meta name="viewport" content="width=device-width, initial-scale=1">')},
    ),
    "ux.native-dialog": (
        {"a.js": "button.onclick = () => { if (confirm('Delete?')) remove(); };"},
        {
            "a.js": "// alert('old')\nconst label = 'alert(';\nsheet.confirm('Delete?');\n"
            "function prompt(x) { return x; }"
        },
    ),
    "ux.spinner-only": (
        {"a.css": ".spinner { width: 24px; }"},
        {
            "a.css": ".spinner { width: 24px; }",
            "b.html": page(body='<progress max="5" value="2"></progress>'),
        },
    ),
    "type.too-many-families": (
        {
            "a.css": "h1 { font-family: Anton, sans-serif; }\np { font-family: Lora, serif; }\n"
            ".a { font-family: 'Space Grotesk', sans-serif; }\n.b { font-family: Caveat, cursive; }"
        },
        {
            "a.css": "h1 { font-family: Anton, sans-serif; }\np { font-family: Lora, serif; }\n"
            "code { font-family: 'Space Mono', monospace; }\n.b { font-family: inherit; }"
        },
    ),
    "type.default-face": (
        {"a.css": "body { font-family: Inter, sans-serif; }\nh1 { font-family: 'Inter', sans-serif; }"},
        {"a.css": "body { font-family: Inter, sans-serif; }\nh1 { font-family: Fraunces, serif; }"},
    ),
    "type.caps-eyebrow": (
        {"a.css": ".eyebrow { text-transform: uppercase; letter-spacing: 0.12em; font-size: 12px; }"},
        {"a.css": ".eyebrow { text-transform: uppercase; letter-spacing: 0.02em; font-size: 12px; }"},
    ),
    "slop.purple-gradient": (
        {"a.css": ".hero { background: linear-gradient(135deg, #7068f2, #a855f7); }"},
        {"a.css": ".hero { background: linear-gradient(135deg, #ff4fd8, #7b5cff, #22d3ee); }"},
    ),
    "slop.uniform-radius": (
        {"a.css": "\n".join(f".r{i} {{ border-radius: 12px; }}" for i in range(9))},
        {
            "a.css": "\n".join(f".r{i} {{ border-radius: 12px; }}" for i in range(5))
            + "\n.chip { border-radius: 999px; }\n.input { border-radius: 6px; }\n"
            ".sheet { border-radius: 20px; }"
        },
    ),
    "slop.soft-shadow-everywhere": (
        {"a.css": "\n".join(f".s{i} {{ box-shadow: 0 10px 30px rgba(0,0,0,.1); }}" for i in range(6))},
        {"a.css": "\n".join(f".s{i} {{ box-shadow: 4px 4px 0 0 #000; }}" for i in range(6))},
    ),
    "slop.arrow-cta": (
        {"a.html": page(body="<a href='/start'>Get started →</a>")},
        {"a.html": page(body="<a href='/start'>Start a free trial</a>")},
    ),
    "slop.dot-meta": (
        {"a.html": page(body="<p>Fast · Simple · Secure</p>")},
        {"a.html": page(body="<p>Asha · Admin</p>")},
    ),
    "copy.title-case-button": (
        {"a.html": page(body="<button>Save Your Changes</button>")},
        {"a.html": page(body="<button>Save your changes</button><button>Export PDF report</button>")},
    ),
    "copy.filler": (
        {"a.html": page(body="<p>Profile updated successfully.</p>")},
        {
            "a.html": page(
                body="<p>Profile updated.</p><p>Something went wrong with the sync: retry in 5 minutes.</p>"
            )
        },
    ),
    "copy.emoji-overload": (
        {"a.html": page(body="<h2>Launch day 🚀🔥</h2>")},
        {"a.html": page(body="<h2>Launch day 🚀</h2><p>Big news 🎉🎉🎉</p>")},
    ),
    "css.important": (
        {"a.css": "\n".join(f".i{i} {{ color: red !important; }}" for i in range(11))},
        {"a.css": "\n".join(f".i{i} {{ color: red !important; }}" for i in range(10))},
    ),
    "css.inline-style": (
        {"a.html": page(body="".join(f'<p style="margin:{i}px">x</p>' for i in range(6)))},
        {"a.html": page(body="".join(f'<p style="margin:{i}px">x</p>' for i in range(5)))},
    ),
    "css.hardcoded-colors": (
        {"a.css": "\n".join(f".c{i} {{ color: #{i:02x}{i:02x}{i:02x}; }}" for i in range(13))},
        {
            "a.css": ":root { --ink: #111111; }\n"
            + "\n".join(f".c{i} {{ color: #{i:02x}0000; }}" for i in range(13))
        },
    ),
}


def test_every_rule_has_cases():
    assert set(CASES) == set(RULES)


@pytest.mark.parametrize("rule", sorted(CASES))
def test_rule_fails(rule):
    hits = found(CASES[rule][0], rule)
    assert hits, f"{rule} did not fire"
    f = hits[0]
    assert f.fix and f.source and f.checked == "2026-12-07"
    assert ":" in f.where and f.where.rsplit(":", 1)[1].isdigit()


@pytest.mark.parametrize("rule", sorted(CASES))
def test_rule_passes(rule):
    assert found(CASES[rule][1], rule) == []


def test_rule_sources_are_public():
    """Every rule cites a standard, a public guide, or the anti-slop page; none cite a house style."""
    allowed = (
        "WCAG 2.2 ",
        "NN/g",
        "MDN, ",
        "Microsoft Writing Style Guide",
        "practice (anti-slop) https://ideatorlabs.github.io/design-maniac/anti-slop/#",
    )
    for rule in RULES.values():
        assert rule.source.startswith(allowed), rule.id
        assert "https://" in rule.source
        assert "/rules/#" not in rule.source
        if rule.source.startswith("practice"):
            assert rule.source.endswith(f"#{rule.id}")
    assert "nngroup.com/articles/progress-indicators" in RULES["ux.spinner-only"].source
    assert "ten-usability-heuristics" in RULES["ux.native-dialog"].source
    assert "ux.toast-position" not in RULES


# --- contrast details -----------------------------------------------------------------------------------


def test_contrast_levels_and_large_text():
    css = (
        ".err { color: #aaa; background-color: #fff; }\n"
        ".warn { color: #777; background: #fff; }\n"
        ".large { color: #777; background: #fff; font-size: 24px; }\n"
        ".bold { color: #777; background: #fff; font-size: 19px; font-weight: 700; }\n"
        ".large-fail { color: #bbb; background: #fff; font-size: 32px; }\n"
    )
    hits = {f.where: f.severity for f in found({"a.css": css}, "a11y.contrast")}
    assert hits == {"a.css:1": "error", "a.css:2": "warning", "a.css:5": "error"}


def test_contrast_resolves_custom_properties_and_alpha():
    css = (
        ":root { --ink: #9a9a9a; --paper: #ffffff; }\n"
        ".a { color: var(--ink); background: var(--paper); }\n"
        ".b { --background: #ffffff; color: rgba(0, 0, 0, 0.3); }\n"
        ".c { color: var(--missing); background: #fff; }\n"
        ".d { color: var(--missing, #111); background: #fff; }\n"
        ".e { color: #999; background: rgba(255,255,255,.5); }\n"
        ".f { color: #999; background: url(a.png) #fff; }\n"
        ".g { color: #999; background: #fff linear-gradient(#fff, #eee); }\n"
        ".h { color: currentColor; background: #fff; }\n"
    )
    hits = {f.where for f in found({"a.css": css}, "a11y.contrast")}
    assert hits == {"a.css:2", "a.css:3"}


def test_contrast_in_inline_styles():
    html = page(
        body='<p style="color:#bbb;background:#fff">faint</p><p style="color:#111;background:#fff">ok</p>'
    )
    hits = found({"a.html": html}, "a11y.contrast")
    assert len(hits) == 1 and hits[0].severity == "error"


# --- focus details --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "css",
    [
        "input:focus { outline: none; box-shadow: 0 0 0 3px #2f5bff; }",
        "a:focus { outline: 0; text-decoration: underline; }",
        ":focus:not(:focus-visible) { outline: none; }",
        "button { outline: none; }\n:focus-visible { outline: 2px solid #000; }",
        ".btn:focus { outline-style: none; }\n.btn:focus-visible { outline: 2px solid #000; }",
    ],
)
def test_focus_replaced(css):
    assert found({"a.css": css}, "a11y.focus-hidden") == []


@pytest.mark.parametrize(
    "css",
    [
        "button { outline: none; }",
        "*:focus { outline-width: 0; }",
        ".a:focus { outline: 0 none; }\n.b:focus-visible { outline: 2px solid #000; }",
    ],
)
def test_focus_hidden(css):
    assert found({"a.css": css}, "a11y.focus-hidden")


# --- other details --------------------------------------------------------------------------------------


def test_target_size_levels():
    css = (
        "button { min-height: 36px; }\n.btn-sm { height: 1rem; }\n[role=button] { height: 48px; }\n"
        ".btn .icon { height: 12px; }\nbutton::after { height: 2px; }\n.btn-x { height: calc(1rem + 4px); }"
    )
    hits = {f.where: f.severity for f in found({"a.css": css}, "a11y.target-size")}
    assert hits == {"a.css:1": "info", "a.css:2": "warning"}


def test_reduced_motion_satisfied_from_js():
    files = {
        "a.css": ".x { transition: transform .2s; }",
        "a.js": "const still = matchMedia('(prefers-reduced-motion: reduce)').matches;",
    }
    assert found(files, "a11y.reduced-motion") == []
    assert found({"a.css": ".x { transition: color .2s; }"}, "a11y.reduced-motion") == []


def test_zoom_maximum_scale():
    assert found(
        {"a.html": page(head='<meta name="viewport" content="maximum-scale=1.0">')}, "a11y.zoom-blocked"
    )
    ok = page(head='<meta name="viewport" content="width=device-width, maximum-scale=5">')
    assert not found({"a.html": ok}, "a11y.zoom-blocked")


def test_native_dialog_contexts():
    html = page(
        body="<button onclick=\"return confirm('Sure?')\">Remove</button>",
        script="window.alert('hi'); const o = { confirm(x) { return x; } };\n"
        "type T = { prompt(m: string): void };",
    )
    names = sorted(f.message for f in found({"a.html": html}, "ux.native-dialog"))
    assert names == ["native alert() dialog", "native confirm() dialog"]
    ts = "declare function alert(message?: string): void;\nconst t = `${x ? alert('a') : ''}`;"
    assert [f.where for f in found({"a.ts": ts}, "ux.native-dialog")] == ["a.ts:2"]
    regex = "const re = /alert\\(/g; const s = 'x'; // confirm('no')\n/* prompt('no') */"
    assert found({"a.js": regex}, "ux.native-dialog") == []


def test_json_and_template_scripts_are_not_js():
    html = (
        '<script type="application/json">{"a": "alert(1)"}</script>'
        '<script type="text/template">alert(1)</script>'
    )
    assert found({"a.html": html}, "ux.native-dialog") == []


def test_purple_gradient_tailwind_classes_and_greys():
    html = page(body='<div class="bg-gradient-to-r from-indigo-500 to-purple-600">x</div>')
    assert found({"a.html": html}, "slop.purple-gradient")
    via = page(body='<div class="bg-gradient-to-r from-indigo-500 via-pink-500 to-purple-600">x</div>')
    assert not found({"a.html": via}, "slop.purple-gradient")
    grey = {"a.css": ".x { background: linear-gradient(#7068f2, #ffffff); }"}
    assert not found(grey, "slop.purple-gradient")
    fade = {
        "a.css": ".x { background-image: radial-gradient(circle, #7068f2 0%, transparent 70%, #7c3aed); }"
    }
    assert found(fade, "slop.purple-gradient")
    var = {"a.css": ":root { --a: #4f46e5; }\n.x { background: linear-gradient(var(--a), #8b5cf6); }"}
    assert found(var, "slop.purple-gradient")


def test_spinner_from_markup_class():
    assert found({"a.html": page(body='<div class="loader"></div>')}, "ux.spinner-only")
    with_bar = page(body='<div class="loader" role="progressbar" aria-valuenow="40"></div>')
    assert not found({"a.html": with_bar}, "ux.spinner-only")


def test_default_face_system_stack():
    css = "body { font: 16px/1.5 system-ui, sans-serif; }\ncode { font-family: ui-monospace, monospace; }"
    assert found({"a.css": css}, "type.default-face")


def test_copy_in_attributes_and_js_strings():
    html = page(body='<input placeholder="Please enter your email">', script="toast('Oops, try again');")
    lines = sorted(f.evidence for f in found({"a.html": html}, "copy.filler"))
    assert lines == ["Oops, try again", "Please enter your email"]
    assert found({"a.html": page(body="<a href='#'>Click here</a>")}, "copy.filler")


def test_btn_links_and_jsx():
    jsx = (
        "export function Hero() {\n"
        "  return (<div>\n"
        '    <a className="btn btn-primary" href="/go">Start Your Free Trial</a>\n'
        "    <button onClick={() => alert('hi')}>Go -&gt;</button>\n"
        "    <img src={logo} />\n"
        "    <img {...props} />\n"
        "  </div>);\n"
        "}\n"
    )
    rules = {f.rule for f in found({"Hero.jsx": jsx})}
    assert {"copy.title-case-button", "ux.native-dialog", "slop.arrow-cta", "a11y.img-alt"} <= rules
    imgs = found({"Hero.jsx": jsx}, "a11y.img-alt")
    assert len(imgs) == 1


def test_vue_and_svelte_and_markdown():
    vue = (
        '<template><img src="a.png"></template>\n<style scoped>.x { color: #aaa; background: #fff; }</style>'
    )
    svelte = "<script>let n = 0; alert(n);</script>\n<button>Count</button>"
    md = (
        "# Notes\n\nPlease read this. Something went wrong.\n\n<img src='a.png'>\n\n"
        "```html\n<img src='code.png'>\n```\n"
    )
    rules = [(f.rule, f.where) for f in found({"a.vue": vue, "b.svelte": svelte, "c.md": md})]
    assert ("a11y.img-alt", "a.vue:1") in rules
    assert ("a11y.contrast", "a.vue:2") in rules
    assert ("ux.native-dialog", "b.svelte:1") in rules
    assert ("a11y.img-alt", "c.md:5") in rules
    assert not any(r == "copy.filler" and w.startswith("c.md") for r, w in rules)
    assert not any(w == "c.md:8" for _, w in rules)


def test_scss_nesting_and_media():
    scss = (
        "// a line comment with url(http://x)\n"
        ".card {\n"
        "  .title { color: #aaa; background: #fff; }\n"
        "  &:focus { outline: none; }\n"
        "  @media (min-width: 600px) { .meta { color: #bbb; background: #fff; } }\n"
        "}\n"
    )
    sheet = parse_css(scss, "a.scss", scss=True)
    selectors = {r.selector for r in sheet.rules}
    assert {".card .title", ".card:focus", ".card .meta"} <= selectors
    rules = {(f.rule, f.where) for f in found({"a.scss": scss})}
    assert ("a11y.contrast", "a.scss:3") in rules
    assert ("a11y.focus-hidden", "a.scss:4") in rules
    assert ("a11y.contrast", "a.scss:5") in rules


def test_css_parser_tolerates_odd_input():
    css = (
        "@import url('x.css');\n@charset 'utf-8';\n@font-face { font-family: X; src: url(a;b.woff); }\n"
        ".a { content: '}'; color: #fff; background: #fff }\n.b { color }\n@page { margin: 1cm; }\n"
        ".c { background: url(data:image/png;base64,AAA=) } .d { color: red"
    )
    sheet = parse_css(css, "x.css")
    assert any(r.selector == ".a" for r in sheet.rules)
    assert found({"x.css": css}, "a11y.contrast")


def test_where_and_counts():
    report = lint_sources({"a.css": "\n\n.note { color: #999; background: #fff; }", "skip.txt": "alert(1)"})
    assert report.files == 1
    assert report.findings[0].where == "a.css:3"


# --- realistic pages: low false positives ----------------------------------------------------------------

CLEAN_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Orders</title>
<style>
:root { --ink: #1d1d1f; --muted: #5f6368; --paper: #ffffff; --canvas: #f6f6f4; --line: #dcdcdc;
  --brand: #0b6e4f; --on-brand: #ffffff; --radius-s: 6px; --radius-l: 14px; }
body { margin: 0; font-family: "Source Sans 3", "Segoe UI", sans-serif; background: var(--canvas);
  color: var(--ink); }
h1, h2 { font-family: Fraunces, Georgia, serif; }
code, .num { font-family: "JetBrains Mono", monospace; }
a { color: var(--brand); }
a:hover { text-decoration: underline; }
:focus-visible { outline: 3px solid var(--brand); outline-offset: 2px; }
.card { background: var(--paper); color: var(--ink); border: 1px solid var(--line);
  border-radius: var(--radius-l); padding: 20px; }
.label { color: var(--muted); font-size: 14px; }
.btn { min-height: 44px; padding: 0 18px; border-radius: var(--radius-s); border: 0; font: inherit;
  transition: background-color .15s ease, transform .15s ease; }
.btn-primary { background: var(--brand); color: var(--on-brand); }
.btn-primary:active { transform: translateY(1px); }
.chip { border-radius: 999px; padding: 2px 10px; background: #e6f2ec; color: #0b4d38; }
.toast { position: fixed; top: 16px; left: 50%; transform: translateX(-50%); background: var(--ink);
  color: var(--paper); border-radius: var(--radius-s); padding: 10px 16px; }
input { min-height: 44px; border: 1px solid #8a8f98; border-radius: var(--radius-s); background: var(--paper);
  color: var(--ink); padding: 0 10px; }
input:focus { outline: none; box-shadow: 0 0 0 3px #9fd3bf; }
.sync { animation: pulse 2s ease-in-out infinite; }
@keyframes pulse { 50% { opacity: 0.6; } }
@media (prefers-reduced-motion: reduce) { .sync, .btn { animation: none; transition: none; } }
</style>
</head>
<body>
<main>
  <h1>Orders</h1>
  <p class="label">Updated 2 minutes ago</p>
  <div class="card">
    <img src="trend.png" alt="Orders per day for the last two weeks, rising on weekends">
    <h2>Today</h2>
    <p><span class="num">128</span> orders, 12% more than last Tuesday.</p>
    <span class="chip">On track</span>
    <label for="note">Note for the team</label>
    <input id="note" type="text" placeholder="Add a note">
    <button class="btn btn-primary" type="button" id="save">Save note</button>
    <a href="/orders">See all orders</a>
    <p class="sync" role="status">Syncing <progress max="4" value="1">1 of 4</progress></p>
  </div>
  <div class="toast" role="status" hidden>Note saved</div>
</main>
<script>
// A themed sheet handles confirmation; no alert() here.
document.getElementById("save").addEventListener("click", () => {
  document.querySelector(".toast").hidden = false;
});
</script>
</body>
</html>
"""


def test_realistic_clean_page_has_no_findings():
    report = lint_sources({"orders.html": CLEAN_PAGE})
    assert report.findings == [], report.to_markdown()


SLOPPY_PAGE = """<!doctype html>
<html><head>
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<style>
* { font-family: Inter, sans-serif; }
.hero { background: linear-gradient(to right, #4f46e5, #7c3aed); color: white; }
.kicker { text-transform: uppercase; font-size: 11px; letter-spacing: .2em; }
.muted { color: #b0b0b0; background: #ffffff; }
a:focus, button:focus { outline: none; }
.btn { height: 22px; transition: all .3s, transform .3s; }
.snackbar { position: fixed; bottom: 16px; left: 16px; }
.loading-spinner { animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style></head>
<body>
<div class="hero"><p class="kicker">AI-powered · Lightning fast · Secure</p>
<h1>Unlock Your Potential ✨🚀</h1>
<a class="btn cta" href="/signup">Start Building Today →</a></div>
<p class="muted">Oops! Please try again.</p>
<img src="hero.png">
<div class="loading-spinner"></div>
<div class="snackbar">Saved successfully</div>
<script>function remove() { if (confirm("Are you sure?")) { alert("Deleted"); } }</script>
</body></html>
"""


def test_realistic_sloppy_page_finds_the_tells():
    report = lint_sources({"landing.html": SLOPPY_PAGE})
    rules = {f.rule for f in report.findings}
    expected = {
        "a11y.zoom-blocked",
        "a11y.contrast",
        "a11y.focus-hidden",
        "a11y.target-size",
        "a11y.reduced-motion",
        "a11y.img-alt",
        "ux.native-dialog",
        "ux.spinner-only",
        "type.default-face",
        "type.caps-eyebrow",
        "slop.purple-gradient",
        "slop.arrow-cta",
        "slop.dot-meta",
        "copy.title-case-button",
        "copy.filler",
        "copy.emoji-overload",
    }
    assert expected <= rules, expected - rules
    assert report.exit_code("error") == 1


# --- files ----------------------------------------------------------------------------------------------


def test_collect_files_skips_vendor_and_minified(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.css").write_text(".a { color: #999; background: #fff; }")
    (tmp_path / "src" / "app.min.css").write_text(".a { color: #999; background: #fff; }")
    (tmp_path / "src" / "notes.txt").write_text("alert(1)")
    for skip in ("node_modules", ".git", "dist", "build", ".venv-313"):
        (tmp_path / skip).mkdir()
        (tmp_path / skip / "x.css").write_text(".a { color: #999; background: #fff; }")
    files = collect_files([tmp_path, tmp_path / "src" / "app.css"])
    assert [f.name for f in files] == ["app.css"]
    report = lint([tmp_path])
    assert report.files == 1 and report.findings[0].where.endswith("app.css:1")
    with pytest.raises(FileNotFoundError):
        collect_files([tmp_path / "missing"])


def test_pages_do_not_leak_into_each_other():
    a = page(
        css=":root { --bg: #ffffff; }\nh1 { font-family: Anton, sans-serif; }\n"
        ".x { color: #111; background: var(--bg); }"
    )
    b = page(
        css=":root { --bg: #111111; }\nh1 { font-family: Lora, serif; } p { font-family: Caveat, cursive; }"
    )
    c = page(css="h1 { font-family: Oswald, sans-serif; }")
    report = lint_sources({"a.html": a, "b.html": b, "c.html": c})
    assert report.findings == []
    shared = {"site.css": ".x { color: #999; background: #fff; }", "a.html": a, "b.html": b}
    hits = [f for f in lint_sources(shared).findings if f.rule == "a11y.contrast"]
    assert [f.where for f in hits] == ["site.css:1"]  # reported once, not once per page


def test_focus_shown_only_by_colour_is_a_note_not_an_error():
    # Seen on a real site: the outline goes, but the focused item gets a background.
    css = ".item:focus { background: #f4f5f7; outline: none; }\n.field input { outline: 0; }\n"
    report = lint_sources({"app.css": css, "index.html": "<html lang=en><body><p>x</p></body></html>"})
    focus = [f for f in report.findings if f.rule == "a11y.focus-hidden"]
    by_sev = {f.severity: f for f in focus}
    assert set(by_sev) == {"info", "error"}
    assert ".item:focus" in by_sev["info"].message and "colour change" in by_sev["info"].message
    assert ".field input" in by_sev["error"].message


def test_repeated_info_notes_collapse_but_errors_never_do():
    links = "\n".join(f'<a href="/p{i}">Read more →</a>' for i in range(9))
    page = f'<html lang="en"><body><p>{links}</p>\n<img src="a.png">\n<img src="b.png"></body></html>'
    report = lint_sources({"index.html": page})
    arrows = [f for f in report.findings if f.rule == "slop.arrow-cta"]
    assert len(arrows) == 1 and arrows[0].message.startswith("9 places: ")
    assert arrows[0].evidence.startswith("e.g. ")
    assert len([f for f in report.findings if f.rule == "a11y.img-alt"]) == 2
