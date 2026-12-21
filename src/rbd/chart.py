"""The rich/broke/dead chart as a standalone SVG.

A 100% stacked area by plan year. For one person: dead at the bottom, then alive
and out of money, then the living whose money lasts, in four balance bands from
"below where we started" to "over five times it". For a couple: both dead, then
widowed with money left, then broke, then the bands for a couple still together,
so the top of the red is the chance of "broke, or either partner dead". Plain
SVG, written with the standard library, so it diffs in git and renders anywhere
an image does.

Colour carries meaning, not identity: greys for death, darker for both, red for
broke, and the balances as one green ramp, light to dark. A white gap separates
the wedges and each is named in the legend and, where it is wide enough, at the
right edge. Gridlines sit at each quarter; marks can flag where a curve crosses
one.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

_BANDS = (("broke", "Broke", "#d6453d"),
          ("below_start", "Bal < start", "#c7e9c0"),
          ("above_start", "Bal > start", "#74c476"),
          ("above_2x", "Bal > 2x start", "#31a354"),
          ("above_5x", "Bal > 5x start", "#006d2c"))

# Each wedge, bottom to top: (key, label, colour).
SINGLE = (("dead", "Dead", "#525252"),) + _BANDS
COUPLE = (("both_dead", "Both dead", "#525252"), ("widowed", "Widowed", "#bdbdbd")) + _BANDS

WEDGES = tuple(k for k, _, _ in SINGLE)

WIDTH, HEIGHT = 780, 440
PLOT = {"left": 56, "right": 690, "top": 70, "bottom": 370}

INK = "#333333"
MUTED = "#767676"
GRID = "#e6e6e6"
FONT = "font-family='Helvetica, Arial, sans-serif'"


def _x(i: int, n: int) -> float:
    return PLOT["left"] + i * (PLOT["right"] - PLOT["left"]) / (n - 1)


def _y(share: float) -> float:
    return PLOT["bottom"] - share * (PLOT["bottom"] - PLOT["top"])


def _check(wedges: list[dict[str, float]], keys) -> None:
    if len(wedges) < 2:
        raise ValueError("the chart needs at least two years")
    for i, year in enumerate(wedges):
        total = sum(year[w] for w in keys)
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"year {i}: wedges add to {total:.4f}, not 1")


def stacked_area_svg(years: list[int], wedges: list[dict[str, float]], title: str,
                     x_labels: list[str] | None = None, subtitle: str = "",
                     note: str = "", x_caption: str = "", spec=SINGLE,
                     marks: list[tuple[int, float, str]] | None = None) -> str:
    """Draw the chart.

    x_labels, if given, is a second line under each year tick (ages). `spec` lists
    the wedges bottom to top. Each mark is (year index, share, label): a dot on
    the chart at that point, labelled to its left.
    """
    keys = [k for k, _, _ in spec]
    labels = {k: label for k, label, _ in spec}
    colours = {k: colour for k, _, colour in spec}
    _check(wedges, keys)
    n = len(wedges)
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{WIDTH}' height='{HEIGHT}' "
           f"viewBox='0 0 {WIDTH} {HEIGHT}' {FONT}>",
           f"<rect width='{WIDTH}' height='{HEIGHT}' fill='#ffffff'/>",
           f"<text x='{PLOT['left']}' y='24' font-size='16' font-weight='bold' fill='{INK}'>"
           f"{escape(title)}</text>"]
    if subtitle:
        out.append(f"<text x='{PLOT['left']}' y='42' font-size='12' fill='{MUTED}'>"
                   f"{escape(subtitle)}</text>")

    # Legend, top band to bottom so it reads in the same order as the chart.
    lx = PLOT["left"]
    for w in reversed(keys):
        out.append(f"<rect x='{lx}' y='52' width='12' height='10' fill='{colours[w]}'/>")
        out.append(f"<text x='{lx + 16}' y='61' font-size='11' fill='{INK}'>{escape(labels[w])}</text>")
        lx += 16 + round(6.2 * len(labels[w])) + 18

    # Grid and y axis, recessive.
    for pct in range(0, 101, 25):
        y = _y(pct / 100)
        out.append(f"<line x1='{PLOT['left']}' x2='{PLOT['right']}' y1='{y:.2f}' y2='{y:.2f}' "
                   f"stroke='{GRID}' stroke-width='1'/>")
        out.append(f"<text x='{PLOT['left'] - 6}' y='{y + 4:.2f}' font-size='11' "
                   f"text-anchor='end' fill='{MUTED}'>{pct}%</text>")

    # The wedges.
    lower = [0.0] * n
    for w in keys:
        upper = [lower[i] + wedges[i][w] for i in range(n)]
        top_edge = [f"{_x(i, n):.2f},{_y(upper[i]):.2f}" for i in range(n)]
        bottom_edge = [f"{_x(i, n):.2f},{_y(lower[i]):.2f}" for i in reversed(range(n))]
        out.append(f"<polygon data-wedge='{w}' points='{' '.join(top_edge + bottom_edge)}' "
                   f"fill='{colours[w]}' stroke='#ffffff' stroke-width='1' "
                   f"stroke-linejoin='round'/>")
        # Direct label at the right edge where the wedge is wide enough to hold it.
        thickness = _y(lower[-1]) - _y(upper[-1])
        if thickness >= 13:
            mid = (_y(lower[-1]) + _y(upper[-1])) / 2
            out.append(f"<text x='{PLOT['right'] + 6}' y='{mid + 4:.2f}' font-size='11' "
                       f"fill='{INK}'>{escape(labels[w])} {wedges[-1][w] * 100:.0f}%</text>")
        lower = upper

    # Threshold marks: a dot on the curve, labelled to its left over a white halo.
    for i, share, label in marks or []:
        x, y = _x(i, n), _y(share)
        out.append(f"<circle data-mark='{share:g}' cx='{x:.2f}' cy='{y:.2f}' r='4' "
                   f"fill='{INK}' stroke='#ffffff' stroke-width='1.5'/>")
        out.append(f"<text x='{x - 7:.2f}' y='{y - 6:.2f}' font-size='11' text-anchor='end' "
                   f"fill='{INK}' stroke='#ffffff' stroke-width='3' paint-order='stroke'>"
                   f"{escape(label)}</text>")

    # X axis: a tick every five years, plus the first and last.
    ticks = sorted({0, n - 1} | {i for i in range(n) if years[i] % 5 == 0})
    for i in ticks:
        if 0 < i < n - 1 and min(abs(i - 0), abs(n - 1 - i)) < 2:
            continue
        x = _x(i, n)
        out.append(f"<line x1='{x:.2f}' x2='{x:.2f}' y1='{PLOT['bottom']}' "
                   f"y2='{PLOT['bottom'] + 4}' stroke='{MUTED}'/>")
        out.append(f"<text x='{x:.2f}' y='{PLOT['bottom'] + 17}' font-size='11' "
                   f"text-anchor='middle' fill='{INK}'>{years[i]}</text>")
        if x_labels:
            out.append(f"<text x='{x:.2f}' y='{PLOT['bottom'] + 30}' font-size='10' "
                       f"text-anchor='middle' fill='{MUTED}'>{escape(x_labels[i])}</text>")
    if x_caption:
        out.append(f"<text x='{PLOT['right']}' y='{PLOT['bottom'] + 44}' font-size='10' "
                   f"text-anchor='end' fill='{MUTED}'>{escape(x_caption)}</text>")
    if note:
        out.append(f"<text x='{PLOT['left']}' y='{HEIGHT - 8}' font-size='10' "
                   f"fill='{MUTED}'>{escape(note)}</text>")
    out.append("</svg>")
    return "\n".join(out) + "\n"
