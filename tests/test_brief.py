"""Brief parsing, every check, the research nudges and the user needs they imply."""

import datetime as dt
import json
from pathlib import Path

import pytest

from designmaniac._toml import loads
from designmaniac.brief import (
    BriefError,
    brief_template,
    check_brief,
    load_brief,
    parse_brief,
    user_needs,
)

BRIEFS = Path(__file__).resolve().parent.parent / "examples" / "briefs"
TODAY = dt.date(2026, 12, 7)


def full(**overrides):
    """A complete, clean brief as a dict (fictional)."""
    data = {
        "product": {"name": "Sample", "one_liner": "Does one thing.", "platforms": ["web"], "stage": "beta"},
        "market": {
            "competitors": [
                {"name": f"Rival {i} (fictional)", "url": f"https://example.com/{i}"} for i in range(3)
            ],
        },
        "users": [
            {"who": "people at a desk", "context": "desk", "frequency": "weekly", "session": "minutes"}
        ],
        "tone": {"humor": 2, "formality": 3, "respect": 2, "enthusiasm": 3},
        "feel": {"energy": 3, "density": 3, "warmth": 3, "craft": 2},
        "trends": [{"name": "t", "fit": "f", "source": "https://example.com/t", "checked": "2026-11-30"}],
        "evidence": [{"claim": "c", "source": "interview, 3 users", "checked": "2026-12-01"}],
    }
    for key, value in overrides.items():
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
    return data


def rules(data, today=TODAY):
    return [(f.rule, f.severity) for f in check_brief(parse_brief(data, "b.toml"), today)]


def test_clean_brief_has_no_findings():
    assert check_brief(parse_brief(full(), "b.toml"), TODAY) == []


@pytest.mark.parametrize("path", sorted(BRIEFS.glob("*.toml")), ids=lambda p: p.stem)
def test_example_briefs_have_no_errors_or_warnings(path):
    brief = load_brief(path)
    found = check_brief(brief, TODAY)
    assert [f for f in found if f.severity != "info"] == []
    assert brief.product.name and brief.users and len(brief.market.competitors) == 3
    for c in brief.market.competitors:
        assert c.url.startswith("https://example.com/") and "fictional" in c.name


def test_loading_toml_and_json(tmp_path):
    habit = load_brief(BRIEFS / "habit-tracker.toml")
    assert habit.users[0].min_age == 18
    assert habit.tone == {"humor": 4, "formality": 1, "respect": 2, "enthusiasm": 4}
    assert habit.label == "habit-tracker.toml"
    as_json = tmp_path / "brief.json"
    as_json.write_text(json.dumps(loads((BRIEFS / "habit-tracker.toml").read_text())))
    again = load_brief(as_json)
    assert again.users == habit.users and again.feel == habit.feel


def test_dates_and_single_tables(tmp_path):
    text = (
        '[product]\nname = "x"\none_liner = "y"\n[users]\nwho = "a"\n'
        '[[trends]]\nname = "t"\nsource = "s"\nchecked = 2026-11-30\n[constraints]\nitems = "one"\n'
    )
    path = tmp_path / "b.toml"
    path.write_text(text)
    brief = load_brief(path)
    assert brief.trends[0].checked == "2026-11-30"  # a TOML date becomes text
    assert len(brief.users) == 1 and brief.constraints == ["one"]


def test_template_parses_and_needs_filling():
    brief = parse_brief(loads(brief_template()), "design-brief.toml")
    assert brief.tone and brief.feel and len(brief.users) == 1
    found = {(f.rule, f.severity) for f in check_brief(brief, TODAY)}
    assert ("brief.product", "error") in found
    assert ("brief.user", "warning") in found
    assert "e.g." in brief_template() and "required" in brief_template()


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"product": "x"},
        {"users": "x"},
        {"users": [1]},
        {"product": {"name": ["a"]}},
        {"product": {"name": True}},
        {"tone": {"humor": "high"}},
        {"tone": {"humor": True}},
        {"market": {"regions": 5}},
    ],
)
def test_wrong_shapes(data):
    with pytest.raises(BriefError):
        parse_brief(data)


def test_load_errors(tmp_path):
    with pytest.raises(BriefError, match="cannot read"):
        load_brief(tmp_path / "missing.toml")
    bad = tmp_path / "bad.json"
    bad.write_text("{nope")
    with pytest.raises(BriefError, match="not valid JSON"):
        load_brief(bad)


# --- checks -----------------------------------------------------------------------------------------------


def test_required_fields():
    assert ("brief.product", "error") in rules(full(product={"name": "x"}))
    assert ("brief.users", "error") in rules(full(users=None))


def test_competitors():
    found = rules(full(market={"competitors": [{"name": "a"}]}))
    assert found.count(("brief.competitors", "warning")) == 2  # fewer than three, and one without a URL


@pytest.mark.parametrize(
    ("trend", "expected"),
    [
        ({"name": "t"}, [("brief.sources", "warning"), ("brief.sources", "warning")]),
        ({"name": "t", "source": "s", "checked": "2026-01-01"}, [("brief.sources", "warning")]),
        ({"name": "t", "source": "s", "checked": "2026-10-20"}, [("brief.sources", "info")]),
        ({"name": "t", "source": "s", "checked": "last week"}, [("brief.sources", "warning")]),
        ({"name": "t", "source": "s", "checked": "2026-12-01"}, []),
    ],
)
def test_source_age(trend, expected):
    assert rules(full(trends=[trend])) == expected


def test_evidence_needs_sources_too():
    assert rules(full(evidence=[{"claim": "c"}])) == [("brief.sources", "warning")] * 2


def test_tone_and_feel():
    assert ("brief.tone", "warning") in rules(full(tone=None))
    assert ("brief.feel", "warning") in rules(full(feel=None))
    assert rules(full(tone={"humor": 2})) == [("brief.tone", "warning")] * 3
    assert (
        rules(full(feel={"energy": 6, "density": 0, "warmth": 3, "craft": 2}))
        == [("brief.range", "error")] * 2
    )


def test_users_and_values():
    users = [
        {"who": "a", "frequency": "hourly", "session": "days", "tech_comfort": "expert", "context": "desk"}
    ]
    assert rules(full(users=users)).count(("brief.value", "warning")) == 3
    assert ("brief.user", "warning") in rules(full(users=[{"who": "a"}]))
    product = {"name": "x", "one_liner": "y", "stage": "growth", "platforms": ["tv"]}
    assert rules(full(product=product)) == [("brief.value", "warning")] * 2
    assert rules({**full(), "moodboard": {}}) == [("brief.unknown", "warning")]


# --- nudges and needs -------------------------------------------------------------------------------------


def nudge(user, **extra):
    data = full(users=[{"context": "desk", "frequency": "weekly", **user}], **extra)
    found = check_brief(parse_brief(data, "b.toml"), TODAY)
    return {f.rule: f for f in found if f.rule.startswith("brief.nudge.")}


def test_each_nudge_has_a_public_source():
    cases = {
        "calm-daily": (
            {"frequency": "many times a day"},
            {"feel": {"energy": 4, "density": 3, "warmth": 3, "craft": 2}},
        ),
        "large-text": ({"age_range": "65-80"}, {}),
        "outdoors": ({"context": "outdoors on site"}, {}),
        "motor": ({"accessibility": ["motor (tremor)"]}, {}),
        "colour-blind": ({"accessibility": ["color blindness"]}, {}),
        "cognitive": ({"accessibility": ["cognitive load"]}, {}),
        "familiar": ({"tech_comfort": "low"}, {}),
        "glance": ({"session": "seconds"}, {}),
    }
    for name, (user, extra) in cases.items():
        found = nudge(user, **extra)
        assert f"brief.nudge.{name}" in found, name
        f = found[f"brief.nudge.{name}"]
        assert f.severity == "info" and "https://" in f.source
    assert "brief.nudge.large-text" in nudge({"accessibility": ["low vision"]})
    assert "brief.nudge.calm-daily" not in nudge({"frequency": "daily"})  # energy 3 is fine
    assert "feel.density is 3" in nudge({"session": "seconds"})["brief.nudge.glance"].message


def test_user_needs():
    calm = user_needs(parse_brief(full()))
    assert (calm.aaa, calm.text_px, calm.target_px, calm.max_energy, calm.floor) == (False, 16, 44, 5, 4.5)
    assert "no special context" in calm.why("target")
    field = user_needs(load_brief(BRIEFS / "field-inspections.toml"))
    assert field.aaa and field.target_px == 48 and field.max_energy == 3 and field.not_colour_alone
    assert field.floor == 7.0
    assert "users[0].context" in field.why("aaa")
    older = user_needs(load_brief(BRIEFS / "retirement-dashboard.toml"))
    assert older.text_px == 18 and older.max_density == 3 and older.familiar and older.max_craft == 3
    assert older.plain_language and "60+" in older.why("text")
    habit = user_needs(load_brief(BRIEFS / "habit-tracker.toml"))
    assert habit.text_px == 17 and habit.max_energy == 3 and not habit.aaa
    gloves = user_needs(parse_brief(full(users=[{"who": "a", "pains": ["thick gloves"]}])))
    assert gloves.target_px == 48
