"""The chart: a 100% stacked area, dead at the bottom, broke above it, greens on top."""

import xml.etree.ElementTree as ET

import pytest

from rbd.chart import COUPLE, PLOT, WEDGES, stacked_area_svg, _x, _y

SVG = "{http://www.w3.org/2000/svg}"


def three_years():
    return [
        {"dead": 0.10, "broke": 0.00, "below_start": 0.30, "above_start": 0.30, "above_2x": 0.20, "above_5x": 0.10},
        {"dead": 0.30, "broke": 0.10, "below_start": 0.20, "above_start": 0.20, "above_2x": 0.10, "above_5x": 0.10},
        {"dead": 0.60, "broke": 0.20, "below_start": 0.10, "above_start": 0.05, "above_2x": 0.03, "above_5x": 0.02},
    ]


def render(wedges=None):
    svg = stacked_area_svg(years=[2030, 2031, 2032], wedges=wedges or three_years(),
                           title="Test", x_labels=["66/64", "67/65", "68/66"])
    return ET.fromstring(svg)


def polygon_points(root, wedge):
    poly = root.find(f".//{SVG}polygon[@data-wedge='{wedge}']")
    return [tuple(map(float, p.split(","))) for p in poly.get("points").split()]


def thickness_at(root, wedge, x_index):
    """Pixel height of a wedge at one year: upper edge runs left to right, lower edge back."""
    pts = polygon_points(root, wedge)
    n = len(pts) // 2
    upper, lower = pts[x_index], pts[2 * n - 1 - x_index]
    return lower[1] - upper[1]


def test_the_svg_is_well_formed():
    assert render().tag == f"{SVG}svg"


def test_wedges_stack_dead_first_then_broke_then_rising_balances():
    assert WEDGES == ("dead", "broke", "below_start", "above_start", "above_2x", "above_5x")


def test_every_wedge_is_drawn_and_named_in_the_legend():
    root = render()
    text = " ".join(t.text or "" for t in root.iter(f"{SVG}text"))
    for wedge in WEDGES:
        assert root.find(f".//{SVG}polygon[@data-wedge='{wedge}']") is not None
    for label in ("Dead", "Broke", "Bal < start", "Bal > start", "Bal > 2x start", "Bal > 5x start"):
        assert label in text


def test_each_wedge_is_as_thick_as_its_share():
    root = render()
    height = PLOT["bottom"] - PLOT["top"]
    assert thickness_at(root, "broke", 2) == pytest.approx(0.20 * height, abs=0.05)
    assert thickness_at(root, "dead", 1) == pytest.approx(0.30 * height, abs=0.05)


def test_the_stack_reaches_the_top_every_year():
    root = render()
    pts = polygon_points(root, "above_5x")
    for x, y in pts[:3]:
        assert y == pytest.approx(PLOT["top"], abs=0.05)


def test_wedges_that_do_not_fill_the_chart_are_refused():
    bad = three_years()
    bad[0] = dict(bad[0], dead=0.5)
    with pytest.raises(ValueError):
        render(bad)


def test_the_age_line_says_whose_ages_they_are():
    svg = stacked_area_svg(years=[2030, 2031], wedges=three_years()[:2], title="T",
                           x_labels=["66/64", "67/65"], x_caption="Ages: A / B")
    assert "Ages: A / B" in svg


# --- a couple, quarter gridlines and threshold marks ---------------------------

def couple_years():
    return [
        {"both_dead": 0.05, "widowed": 0.15, "broke": 0.00, "below_start": 0.40,
         "above_start": 0.30, "above_2x": 0.10, "above_5x": 0.00},
        {"both_dead": 0.30, "widowed": 0.30, "broke": 0.10, "below_start": 0.20,
         "above_start": 0.10, "above_2x": 0.00, "above_5x": 0.00},
    ]


def test_a_couple_chart_stacks_both_dead_then_widowed_then_broke():
    svg = stacked_area_svg(years=[2030, 2031], wedges=couple_years(), title="T", spec=COUPLE)
    root = ET.fromstring(svg)
    assert [k for k, _, _ in COUPLE][:3] == ["both_dead", "widowed", "broke"]
    for key in ("both_dead", "widowed", "broke"):
        assert root.find(f".//{SVG}polygon[@data-wedge='{key}']") is not None
    text = " ".join(t.text or "" for t in root.iter(f"{SVG}text"))
    assert "Both dead" in text and "Widowed" in text


def test_gridlines_are_drawn_at_each_quarter():
    text = " ".join(t.text or "" for t in render().iter(f"{SVG}text"))
    for label in ("25%", "50%", "75%"):
        assert label in text


def test_a_threshold_mark_sits_on_its_year_and_share_with_its_label():
    svg = stacked_area_svg(years=[2030, 2031, 2032], wedges=three_years(), title="T",
                           marks=[(1, 0.5, "50% at 67/65")])
    root = ET.fromstring(svg)
    dot = root.find(f".//{SVG}circle[@data-mark='0.5']")
    assert float(dot.get("cx")) == pytest.approx(_x(1, 3), abs=0.01)
    assert float(dot.get("cy")) == pytest.approx(_y(0.5), abs=0.01)
    assert "50% at 67/65" in svg


def test_labels_with_markup_characters_are_escaped():
    svg = stacked_area_svg(years=[2030, 2031, 2032], wedges=three_years(), title="T",
                           marks=[(1, 0.5, "<50%> & more")])
    ET.fromstring(svg)
