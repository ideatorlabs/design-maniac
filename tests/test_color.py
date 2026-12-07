import math

import pytest

from designmaniac.color import (
    NAMED_COLORS,
    RGBA,
    blend,
    contrast_ratio,
    from_oklab,
    from_oklch,
    in_gamut,
    palette,
    parse_color,
    relative_luminance,
    to_hex,
    to_oklab,
    to_oklch,
    try_parse_color,
    wcag_levels,
)


def test_black_on_white_is_21():
    assert contrast_ratio("#000", "#fff") == pytest.approx(21.0)
    assert contrast_ratio("#fff", "#000") == pytest.approx(21.0)


def test_same_colour_is_1():
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("fg", "bg", "ratio"),
    [
        ("#777777", "#ffffff", 4.48),  # the classic "just fails AA" grey
        ("#767676", "#ffffff", 4.54),  # the lightest grey that passes AA on white
        ("#595959", "#ffffff", 7.0),  # about the AAA threshold
        ("#ff0000", "#ffffff", 4.0),
        ("#0000ff", "#ffffff", 8.59),
        ("#008000", "#ffffff", 5.14),
    ],
)
def test_known_wcag_pairs(fg, bg, ratio):
    assert contrast_ratio(fg, bg) == pytest.approx(ratio, abs=0.01)


def test_relative_luminance_endpoints():
    assert relative_luminance("#000000") == 0
    assert relative_luminance("#ffffff") == pytest.approx(1.0)
    # mid grey: linearised 0.5 sRGB
    assert relative_luminance(RGBA(0.5, 0.5, 0.5)) == pytest.approx(0.21404, abs=1e-5)


def test_wcag_levels():
    levels = wcag_levels(4.48)
    assert levels == {"AA normal": False, "AA large": True, "AAA normal": False, "AAA large": False}
    assert all(wcag_levels(7.1).values())


def test_named_colours_full_list():
    assert len(NAMED_COLORS) == 148
    assert parse_color("rebeccapurple").hex == "#663399"
    assert parse_color("LightGoldenRodYellow").hex == "#fafad2"
    assert parse_color("grey") == parse_color("gray")
    assert parse_color("transparent").a == 0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("#abc", RGBA(0xAA / 255, 0xBB / 255, 0xCC / 255, 1.0)),
        ("#AABBCC", RGBA(0xAA / 255, 0xBB / 255, 0xCC / 255, 1.0)),
        ("#aabbcc80", RGBA(0xAA / 255, 0xBB / 255, 0xCC / 255, 0x80 / 255)),
        ("#abc8", RGBA(0xAA / 255, 0xBB / 255, 0xCC / 255, 0x88 / 255)),
        ("rgb(255, 0, 0)", RGBA(1.0, 0.0, 0.0, 1.0)),
        ("rgba(255,0,0,0.5)", RGBA(1.0, 0.0, 0.0, 0.5)),
        ("rgb(255 0 0 / 50%)", RGBA(1.0, 0.0, 0.0, 0.5)),
        ("rgb(100% 0% 0%)", RGBA(1.0, 0.0, 0.0, 1.0)),
        ("hsl(120, 100%, 25%)", RGBA(0.0, 0.5, 0.0, 1.0)),
        ("hsl(0.5turn 100% 50%)", RGBA(0.0, 1.0, 1.0, 1.0)),
        ("hsla(240deg 100% 50% / 0.25)", RGBA(0.0, 0.0, 1.0, 0.25)),
    ],
)
def test_parse_formats(text, expected):
    got = parse_color(text)
    for a, b in zip(got, expected, strict=True):
        assert a == pytest.approx(b, abs=1e-9)


def test_hsl_rad_and_grad_units():
    assert parse_color(f"hsl({math.pi}rad 100% 50%)").hex == "#00ffff"
    assert parse_color("hsl(200grad 100% 50%)").hex == "#00ffff"


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "#12",
        "#12345",
        "rgb(1,2)",
        "rgb(1px 2 3)",
        "hsl(10 20 30 40 50)",
        "hsl(10px 50% 50%)",
        "nope",
        "rgb(1 2 3 / 2px)",
        "hsl(10 5px 5%)",
    ],
)
def test_parse_rejects(bad):
    with pytest.raises(ValueError):
        parse_color(bad)
    assert try_parse_color(bad) is None


def test_alpha_blending():
    # 50% black over white is mid grey
    mixed = blend("rgba(0,0,0,0.5)", "#ffffff")
    assert to_hex(mixed) == "#808080"
    assert mixed.a == 1
    # translucent text is blended before measuring
    assert contrast_ratio("rgba(0,0,0,0.5)", "#ffffff") == pytest.approx(
        contrast_ratio(RGBA(0.5, 0.5, 0.5), "#ffffff")
    )
    # a translucent background is painted over the backdrop first
    assert contrast_ratio("#000", "rgba(255,255,255,0.5)", backdrop="#000") == pytest.approx(
        contrast_ratio("#000", RGBA(0.5, 0.5, 0.5))
    )
    assert blend(RGBA(0, 0, 0, 0), RGBA(0, 0, 0, 0)).a == 0
    # translucent backdrop falls back over white
    assert contrast_ratio("#000", "#fff", backdrop="rgba(0,0,0,0)") == pytest.approx(21)


def test_oklab_reference_values():
    # Published OKLab values: white L=1, black L=0, sRGB red ~ (0.628, 0.225, 0.126)
    assert to_oklab("#ffffff")[0] == pytest.approx(1.0, abs=1e-4)
    assert to_oklab("#000000") == pytest.approx((0, 0, 0), abs=1e-9)
    assert to_oklab("#ff0000") == pytest.approx((0.62796, 0.22486, 0.12585), abs=1e-4)
    lch = to_oklch("#ff0000")
    assert lch[2] == pytest.approx(29.23, abs=0.05)


@pytest.mark.parametrize(
    "hexval", ["#16150f", "#c6f432", "#2f5bff", "#ff4d2e", "#7047eb", "#808080", "#0e0b1a"]
)
def test_oklch_round_trip(hexval):
    c = parse_color(hexval)
    back = from_oklch(*to_oklch(c))
    for a, b in zip(c[:3], back[:3], strict=True):
        assert a == pytest.approx(b, abs=1e-3)
    back2 = from_oklab(*to_oklab(c))
    assert to_hex(back2) == hexval


def test_gamut():
    assert in_gamut(*to_oklch("#2f5bff"))
    assert not in_gamut(0.5, 0.4, 150)


def test_palette_scale():
    scale = palette("#2f5bff")
    assert list(scale) == ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"]
    lightness = [to_oklch(v)[0] for v in scale.values()]
    steps = [a - b for a, b in zip(lightness[:-1], lightness[1:], strict=True)]
    assert all(s > 0 for s in steps)  # light to dark
    assert max(steps) - min(steps) < 0.01  # even steps
    hue = to_oklch("#2f5bff")[2]
    for v in list(scale.values())[1:9]:
        assert to_oklch(v)[2] == pytest.approx(hue, abs=3)  # hue kept, chroma clipped
    for v in scale.values():
        assert parse_color(v).a == 1


def test_palette_other_steps_and_errors():
    five = palette("tomato", steps=5)
    assert list(five) == ["50", "280", "500", "720", "950"]
    with pytest.raises(ValueError):
        palette("#fff", steps=1)
    with pytest.raises(ValueError):
        palette("not a colour")
