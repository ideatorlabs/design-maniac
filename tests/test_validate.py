"""DTCG 2025.10 validator: hand-written valid and invalid documents."""

import copy

import pytest

from designmaniac.tokens import TokenError, resolve, to_json, token_types, validate

BLUE = {"colorSpace": "srgb", "components": [0, 0, 1]}
PX = {"value": 4, "unit": "px"}


def rules(doc):
    return [(f.rule, f.where, f.severity) for f in validate(doc)]


def errors(doc):
    return [f for f in validate(doc) if f.severity == "error"]


def messages(doc):
    return " | ".join(f.message for f in validate(doc))


# --- valid documents ----------------------------------------------------------------------------------------


def test_valid_document_with_every_feature():
    doc = {
        "$schema": "https://www.designtokens.org/schemas/2025.10/format.json",
        "$description": "sample",
        "$extensions": {"org.example.tool": {"anything": [1, 2, {"x": None}]}},
        "color": {
            "$type": "color",
            "$description": "colours",
            "$deprecated": False,
            "blue": {"$value": BLUE, "$deprecated": "use brand"},
            "brand": {
                "$root": {"$value": "{color.blue}"},
                "light": {"$value": {"colorSpace": "oklch", "components": [0.9, 0.05, 260], "alpha": 1}},
            },
            "link": {"$value": "{color.brand.$root}", "$extensions": {"org.example": True}},
            "first": {"$type": "number", "$ref": "#/color/blue/$value/components/2"},
        },
        "size": {
            "$type": "dimension",
            "s": {"$value": {"value": {"$ref": "#/space/base/$value/value"}, "unit": "px"}},
        },
        "space": {"base": {"$type": "dimension", "$value": PX}},
        "copy": {"$ref": "#/space/base"},
        "a/b~c": {"$type": "number", "$value": 7},
        "slash": {"$ref": "#/a~1b~0c"},
        "weights": {
            "$type": "fontWeight",
            **{name: {"$value": name} for name in ("thin", "regular", "semi-bold", "extra-black")},
            "n": {"$value": 1000},
        },
    }
    before = copy.deepcopy(doc)
    assert validate(doc) == []
    assert doc == before  # validation never changes the document
    flat = resolve(doc)
    assert flat["color.link"] == BLUE
    assert flat["color.first"] == 1
    assert flat["size.s"] == {"value": 4, "unit": "px"}
    assert flat["copy"] == PX
    assert flat["slash"] == 7
    assert "org.example.tool" in to_json(doc)  # unknown extensions kept as they are
    types = token_types(doc)
    assert types["copy"] == "dimension"
    assert types["slash"] == "number"
    assert types["color.brand.$root"] == "color"


def test_type_resolution_order():
    doc = {
        "c": {"$type": "color", "blue": {"$value": BLUE}},
        "d": {
            "$type": "dimension",
            "own": {"$type": "number", "$value": 3},
            "aliased": {"$value": "{c.blue}"},  # the referenced token's type beats the group type
            "plain": {"$value": PX},
        },
    }
    assert validate(doc) == []
    types = token_types(doc)
    assert types == {"c.blue": "color", "d.own": "number", "d.aliased": "color", "d.plain": "dimension"}


def test_extends_inherits_and_overrides():
    doc = {
        "button": {
            "$type": "color",
            "bg": {"$value": BLUE},
            "text": {"$value": {"colorSpace": "srgb", "components": [1, 1, 1]}},
            "inner": {"edge": {"$value": BLUE}},
        },
        "button-primary": {
            "$extends": "{button}",
            "bg": {"$value": {"colorSpace": "srgb", "components": [1, 0, 0]}},
            "inner": {"glow": {"$value": BLUE}},
        },
        "via-ref": {"$ref": "#/button"},
    }
    assert validate(doc) == []
    flat = resolve(doc)
    assert flat["button-primary.text"]["components"] == [1, 1, 1]
    assert flat["button-primary.bg"]["components"] == [1, 0, 0]
    assert "button-primary.inner.edge" in flat and "button-primary.inner.glow" in flat
    assert "via-ref.bg" in flat


# --- structure and names ---------------------------------------------------------------------------------


def test_document_must_be_object():
    assert rules([1, 2]) == [("dtcg.structure", "(root)", "error")]


def test_token_with_children_is_an_error():
    doc = {"c": {"$type": "color", "blue": {"$value": BLUE, "light": {"$value": BLUE}}}}
    found = errors(doc)
    assert any(f.rule == "dtcg.structure" and f.where == "c.blue" and "light" in f.message for f in found)


def test_non_object_child():
    assert ("dtcg.structure", "c.x", "error") in rules({"c": {"$type": "color", "x": "#fff"}})


@pytest.mark.parametrize("name", ["a.b", "{a}", "x}y"])
def test_bad_names(name):
    found = errors({"n": {"$type": "number", name: {"$value": 1}}})
    assert any(f.rule == "dtcg.name" for f in found)


def test_dollar_names_and_unknown_properties():
    found = validate(
        {"n": {"$type": "number", "$weird": {"$value": 1}, "$note": "x", "ok": {"$value": 1, "$x": 1}}}
    )
    by = {(f.rule, f.severity) for f in found}
    assert ("dtcg.name", "error") in by  # a token named $weird
    assert ("dtcg.property", "warning") in by  # unknown $note / $x


def test_case_only_names_warn():
    found = validate({"n": {"$type": "number", "Size": {"$value": 1}, "size": {"$value": 2}}})
    assert [(f.rule, f.severity) for f in found] == [("dtcg.name", "warning")]


def test_bad_common_properties():
    doc = {
        "g": {
            "$type": "sparkle",
            "$description": 3,
            "$deprecated": 1,
            "$extensions": [],
            "t": {"$type": "number", "$value": 1},
        }
    }
    msgs = messages(doc)
    assert "unknown $type 'sparkle'" in msgs
    assert "$description must be a string" in msgs
    assert "$deprecated" in msgs
    assert "$extensions must be an object" in msgs


def test_root_must_be_token():
    assert any(f.rule == "dtcg.structure" for f in errors({"g": {"$type": "number", "$root": {"a": 1}}}))


def test_value_and_ref_together():
    doc = {"a": {"$type": "number", "$value": 1}, "b": {"$type": "number", "$value": 1, "$ref": "#/a"}}
    assert any("either $value or $ref" in f.message for f in errors(doc))


# --- types ----------------------------------------------------------------------------------------------


def test_missing_type_is_an_error_never_guessed():
    found = errors({"spacing": {"s": {"$value": PX}}, "c": {"x": {"$value": BLUE}}})
    assert {f.where for f in found if f.rule == "dtcg.type"} == {"spacing.s", "c.x"}


def test_alias_to_unknown_type_falls_back_to_group():
    doc = {"g": {"$type": "number", "a": {"$value": "{missing.token}"}}}
    found = errors(doc)
    assert [f.rule for f in found] == ["dtcg.reference"]


# --- references -----------------------------------------------------------------------------------------


def test_alias_to_group_is_an_error():
    doc = {"c": {"$type": "color", "brand": {"light": {"$value": BLUE}}, "link": {"$value": "{c.brand}"}}}
    found = errors(doc)
    assert any("points at a group" in f.message and f.where == "c.link" for f in found)


def test_alias_to_missing_and_malformed():
    doc = {"n": {"$type": "number", "a": {"$value": "{n.zzz}"}, "b": {"$value": "{n.a} + 1"}}}
    msgs = messages(doc)
    assert "points at nothing" in msgs
    assert "malformed reference" in msgs


def test_circular_chain_reports_every_token():
    doc = {
        "n": {
            "$type": "number",
            "a": {"$value": "{n.b}"},
            "b": {"$value": "{n.c}"},
            "c": {"$value": "{n.a}"},
            "d": {"$value": "{n.a}"},  # depends on the cycle but is not part of it
        }
    }
    found = errors(doc)
    circular = {f.where for f in found if f.rule == "dtcg.circular"}
    assert circular == {"n.a", "n.b", "n.c"}
    assert any(f.where == "n.d" and f.rule == "dtcg.reference" for f in found)
    with pytest.raises(TokenError):
        resolve(doc)


def test_self_reference_and_untyped_cycle():
    found = errors({"a": {"$value": "{a}"}, "x": {"$value": "{y}"}, "y": {"$value": "{x}"}})
    assert {f.where for f in found if f.rule == "dtcg.circular"} == {"a", "x", "y"}
    assert not any(f.rule == "dtcg.type" for f in found)


def test_circular_through_json_pointer():
    doc = {
        "n": {
            "$type": "number",
            "a": {"$ref": "#/n/b/$value"},
            "b": {"$value": "{n.a}"},
        }
    }
    assert {f.where for f in errors(doc) if f.rule == "dtcg.circular"} == {"n.a", "n.b"}


def test_pointer_into_own_value_is_not_a_cycle():
    doc = {
        "c": {
            "$type": "color",
            "x": {
                "$value": {
                    "colorSpace": "srgb",
                    "components": [{"$ref": "#/c/x/$value/components/1"}, 0.5, 0.2],
                }
            },
        }
    }
    assert validate(doc) == []
    assert resolve(doc)["c.x"]["components"] == [0.5, 0.5, 0.2]


@pytest.mark.parametrize(
    ("pointer", "text"),
    [
        ("/n/a", "must be a JSON Pointer fragment"),
        ("#", "whole document"),
        ("#n/a", "must start with '#/'"),
        ("#/n/a~2", "invalid '~' escape"),
        ("#/n/zzz", "points at nothing"),
        ("#/n/a/$value/9", "points at nothing"),
        ("#/n", "circular group inheritance"),
        ("#/n/a/$type", "points at a group or a property"),
        (5, "must be a string"),
    ],
)
def test_bad_pointers(pointer, text):
    doc = {"n": {"$type": "number", "a": {"$type": "number", "$value": 1}, "b": {"$ref": pointer}}}
    assert text in messages(doc)


def test_pointer_percent_encoding_and_array_index():
    doc = {
        "list": {"$type": "cubicBezier", "$value": [0.1, 0.2, 0.3, 0.4]},
        "x 1": {"$type": "number", "$value": 2},
        "pick": {"$type": "number", "$ref": "#/list/$value/3"},
        "spaced": {"$ref": "#/x%201"},
        "bad-index": {"$type": "number", "$ref": "#/list/$value/01"},
    }
    found = validate(doc)
    assert [f.where for f in found] == ["bad-index"]
    del doc["bad-index"]
    flat = resolve(doc)
    assert flat["pick"] == 0.4 and flat["spaced"] == 2


def test_pointer_through_alias_inside_value():
    doc = {
        "c": {"$type": "color", "ink": {"$value": BLUE}},
        "s": {
            "$type": "shadow",
            "x": {"$value": {"color": "{c.ink}", "offsetX": PX, "offsetY": PX, "blur": PX, "spread": PX}},
        },
        "blue-part": {"$type": "number", "$ref": "#/s/x/$value/color/components/2"},
    }
    assert validate(doc) == []
    assert resolve(doc)["blue-part"] == 1


def test_sub_value_reference_type_mismatch():
    doc = {
        "c": {"$type": "color", "ink": {"$value": BLUE}},
        "d": {"$type": "dimension", "four": {"$value": PX}},
        "border": {
            "$type": "border",
            "x": {"$value": {"color": "{d.four}", "width": "{c.ink}", "style": "solid"}},
        },
        "wrong": {"$type": "dimension", "$value": "{c.ink}"},
    }
    found = [f for f in errors(doc) if f.rule == "dtcg.type"]
    assert len(found) == 3


def test_extends_errors():
    doc = {
        "t": {"$type": "number", "$value": 1},
        "a": {"$extends": "{t}"},
        "b": {"$extends": "button"},
        "c": {"$extends": "{nothing}"},
        "d": {"$extends": "{e}", "x": {"$type": "number", "$value": 1}},
        "e": {"$extends": "{d}"},
        "f": {"$ref": "#/~2"},
    }
    msgs = messages(doc)
    assert "a group can only extend a group" in msgs
    assert "$extends must be a reference" in msgs
    assert "does not exist" in msgs
    assert "circular group inheritance" in msgs


# --- per-type values ------------------------------------------------------------------------------------


def one(t, value):
    return {"x": {"$type": t, "$value": value}}


@pytest.mark.parametrize(
    ("t", "value", "text"),
    [
        ("color", "#ff0000", "must be an object"),
        ("color", {"colorSpace": "cmyk", "components": [0, 0, 0]}, "colorSpace 'cmyk'"),
        ("color", {"colorSpace": "srgb", "components": [0, 0]}, "array of 3"),
        ("color", {"colorSpace": "srgb", "components": [0, 0, 2]}, "outside [0, 1]"),
        ("color", {"colorSpace": "srgb", "components": [0, "x", 0]}, "must be a number"),
        ("color", {"colorSpace": "hsl", "components": [360, 50, 50]}, "outside [0, 360)"),
        ("color", {"colorSpace": "oklch", "components": [0.5, -1, 20]}, "outside [0, inf]"),
        ("color", {"colorSpace": "srgb", "components": [0, 0, 0], "alpha": 1.5}, "alpha 1.5"),
        ("color", {"colorSpace": "srgb", "components": [0, 0, 0], "hex": "#fff"}, "6-digit"),
        ("dimension", {"value": 4, "unit": "em"}, "unit 'em'"),
        ("dimension", {"unit": "px"}, "missing 'value'"),
        ("dimension", {"value": "4", "unit": "px"}, "must be a number"),
        ("dimension", {"value": 4, "unit": "px", "x": 1}, "unknown dimension properties"),
        ("dimension", "4px", "must be an object"),
        ("duration", {"value": 1, "unit": "min"}, "unit 'min'"),
        ("fontFamily", [], "fontFamily must be"),
        ("fontFamily", ["Inter", 3], "fontFamily must be"),
        ("fontWeight", 0, "between 1 and 1000"),
        ("fontWeight", 1001, "between 1 and 1000"),
        ("fontWeight", "Bold", "named weight"),
        ("cubicBezier", [0, 0, 1], "array of 4"),
        ("cubicBezier", [1.2, 0, 0.5, 1], "x1 = 1.2"),
        ("cubicBezier", [0.5, 0, -0.1, 1], "x2 = -0.1"),
        ("number", "1", "must be a number"),
        ("number", True, "must be a number"),
        ("strokeStyle", "wavy", "strokeStyle 'wavy'"),
        ("strokeStyle", 3, "a keyword or"),
        ("strokeStyle", {"dashArray": [], "lineCap": "round"}, "non-empty array"),
        ("strokeStyle", {"dashArray": [PX], "lineCap": "flat"}, "lineCap"),
        ("strokeStyle", {"dashArray": [PX], "lineCap": "butt", "x": 1}, "unknown strokeStyle"),
        ("border", {"color": BLUE, "width": PX}, "missing 'style'"),
        ("border", "1px solid", "must be an object"),
        (
            "transition",
            {"duration": {"value": 1, "unit": "s"}, "timingFunction": [0, 0, 1, 1]},
            "missing 'delay'",
        ),
        (
            "typography",
            {"fontFamily": "Inter", "fontSize": PX, "fontWeight": 400, "letterSpacing": PX},
            "missing 'lineHeight'",
        ),
        (
            "typography",
            {
                "fontFamily": "Inter",
                "fontSize": PX,
                "fontWeight": 400,
                "letterSpacing": PX,
                "lineHeight": 1,
                "x": 1,
            },
            "unknown typography",
        ),
        ("shadow", {"color": BLUE, "offsetX": PX, "offsetY": PX, "blur": PX}, "missing 'spread'"),
        (
            "shadow",
            {"color": BLUE, "offsetX": PX, "offsetY": PX, "blur": PX, "spread": PX, "inset": "yes"},
            "inset must be",
        ),
        (
            "shadow",
            {"color": BLUE, "offsetX": PX, "offsetY": PX, "blur": PX, "spread": PX, "x": 0},
            "unknown shadow",
        ),
        ("shadow", [], "must not be empty"),
        ("gradient", [], "non-empty array"),
        ("gradient", [{"color": BLUE}], "missing 'position'"),
        ("gradient", [{"color": BLUE, "position": 0, "x": 1}], "unknown gradient stop"),
        ("gradient", [{"position": 0}], "missing 'color'"),
    ],
)
def test_invalid_values(t, value, text):
    found = validate(one(t, value))
    assert found, f"no findings for {t} {value!r}"
    assert text in " | ".join(f.message for f in found)


def test_gradient_position_out_of_range_is_clamped_warning():
    found = validate(one("gradient", [{"color": BLUE, "position": 1.5}, {"color": BLUE, "position": 0}]))
    assert [(f.rule, f.severity) for f in found] == [("dtcg.value", "warning")]
    assert "clamped" in found[0].message


def test_unknown_color_property_warns():
    found = validate(one("color", {"colorSpace": "srgb", "components": [0, 0, 0], "note": "x"}))
    assert [f.severity for f in found] == ["warning"]


@pytest.mark.parametrize(
    "value",
    [
        {"colorSpace": "lab", "components": [50, -200, 300]},
        {"colorSpace": "xyz-d65", "components": [0.1, 0.2, 0.3]},
        {"colorSpace": "hwb", "components": ["none", 0, 100]},
    ],
)
def test_valid_colour_spaces(value):
    assert validate(one("color", value)) == []


def test_valid_composites_with_references():
    doc = {
        "base": {
            "w": {"$type": "dimension", "$value": PX},
            "pos": {"$type": "number", "$value": 0.5},
            "ink": {"$type": "color", "$value": BLUE},
            "shadow": {
                "$type": "shadow",
                "$value": {"color": "{base.ink}", "offsetX": PX, "offsetY": PX, "blur": PX, "spread": PX},
            },
        },
        "stroke": {"$type": "strokeStyle", "$value": {"dashArray": ["{base.w}", PX], "lineCap": "square"}},
        "fade": {"$type": "gradient", "$value": [{"color": "{base.ink}", "position": "{base.pos}"}]},
        "layered": {"$type": "shadow", "$value": ["{base.shadow}", {"$ref": "#/base/shadow/$value"}]},
    }
    assert validate(doc) == []


def test_where_prefix():
    found = validate(one("number", "x"), where="theme.tokens.json")
    assert found[0].where == "theme.tokens.json#x"
    assert found[0].source.startswith("DTCG 2025.10 ")
