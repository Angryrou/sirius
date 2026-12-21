#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Plot this run against London per TPC-H scale factor as a two-panel SVG.

    python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/plot_sf_results.py \
      [--results-dir DIR] [--output FILE]

DIR defaults to this study's results/. Reads every *-iteration-sums.csv in the results
directory and London's iteration-sums.csv, from the snapshot publish_results.py compares
with (override with --london-dir), and writes sf-latency.svg there. Both panels share the
scale-factor axis. The left one shows each profile's best Q1–Q22 sum divided by
London's, each point labelled with its ratio.
The right one shows the sums: a line through this run's best, a hollow diamond for
London's on the same x, and a bracket labelled pinned ÷ hot wherever both ran. A divider
in both panels separates scale factors whose cells ran different config recipes, read
from each cell's plan.json. Every axis is logarithmic. Standard library only; the SVG is
static (no scripts or web fonts) so it renders on GitHub, and it follows the viewer's
light or dark colour scheme.
"""
import argparse
from collections import Counter, namedtuple
import csv
import json
import math
from pathlib import Path
import re
from xml.sax.saxutils import escape

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parent  # bench/g7e-6b81163, whose manifest.json pins the engine
LONDON = ROOT.parent / "g7e/results/guide-ktls-20261216"
PROFILES = ("cold", "hot", "pinned")
# Categorical slots 1-3, (light, dark): the only three that stay apart for colour-blind
# readers when every pair can meet, as in a scatter. "key" is the neutral legend ink.
COLOURS = {
    "cold": ("#257de0", "#338ced"),
    "hot": ("#f47230", "#e76624"),
    "pinned": ("#00b894", "#00a888"),
    "key": ("#666666", "#9c9c9c"),
}
# CSS class, property, light, dark. The axes follow seaborn's "ticks" style: no grid,
# a dark left and bottom spine set off from the data, and outward ticks.
ROLES = [
    ("surface", "fill", "#ffffff", "#191919"),
    ("ring", "stroke", "#ffffff", "#191919"),
    ("ink", "fill", "#191919", "#efefef"),
    ("muted", "fill", "#666666", "#9c9c9c"),
    ("tick", "fill", "#262626", "#d0d0d0"),
    ("spine", "stroke", "#262626", "#d0d0d0"),
    ("axis", "stroke", "#c2c2c2", "#474747"),
] + [
    (f"{kind}-{name}", prop, light, dark)
    for name, (light, dark) in COLOURS.items()
    for kind, prop in (("fill", "fill"), ("line", "stroke"))
]
# Half the diamond's diagonal: wide enough that an equal London value frames this run's
# 8px dot instead of hiding behind it.
DIAMOND = 8.5
MARKS = {
    "dot": '<circle cx="{x:.1f}" cy="{y:.1f}" r="5" class="fill-{c}{ring}" stroke-width="2"/>',
    "diamond": '<path d="M{x:.1f} {top:.1f}l{d} {d}l-{d} {d}l-{d}-{d}z" class="{cls}" '
    'fill="none" stroke-width="{w}" stroke-linejoin="round"/>',
}
SOLID = 'stroke-width="2" stroke-linecap="round"'
THIN = 'stroke-width="1.5" stroke-linecap="round"'
DY = ' dy="0.35em"'
FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
# GitHub shows README images about 880px wide; 14px text on this 1100px canvas stays
# above 11px there. CHAR is a generous width per character at that size.
SIZE, CHAR = 14, 7.4
WIDTH, HEIGHT = 1100, 524
TOP, BOTTOM = 172, 452
# The spines sit OFFSET px outside the data area; ticks are TICK px long.
OFFSET, TICK = 8, 6
# The config recipe each scale factor ran, named by its YAML without the profile suffix.
RECIPES = {"cpu-budget": "CPU-budget YAML", "balanced": "balanced YAML"}
# The left and right margin, shared by the header and the panels, and the room between
# the ratio panel's data and the latency panel's tick labels.
MARGIN, GAP = 20, 24
# Room inside each panel between its edges and the outer scale factors.
PAD = 44
# Each scale factor holds a column per profile, so cold and hot stay apart at SF10000.
PROFILE_DODGE = 24
LATENCY_TICKS = [m * 10**e for e in range(-2, 7) for m in (1, 3)]
RATIO_TICKS = (0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8)

Run = namedtuple("Run", "campaign sf profile iteration sum_s selected")


def read(path, campaign):
    """The complete (22-query) iterations in one iteration-sums CSV."""
    with path.open() as stream:
        return [
            Run(
                campaign,
                int(row["scale_factor"]),
                row["profile"],
                int(row["iteration"]),
                float(row["sum_s"]),
                row["selected_iteration"] == "True",
            )
            for row in csv.DictReader(stream)
            if int(row["queries"]) == 22
        ]


def load(results):
    """Every complete iteration in the results directory's campaigns. Only campaigns named
    by date (YYYYMMDD) are the study's runs; controls such as cacheoff-<date> are not.
    """
    runs = []
    for path in sorted(results.glob("*-iteration-sums.csv")):
        if path.name.split("-", 1)[0].isdigit():
            runs += read(path, path.name.split("-", 1)[0])
    return runs


def load_recipes(results):
    """Each scale factor's config recipe, from the config named in each cell's plan.json
    with its profile suffix removed (cpu-budget-hot.yaml is cpu-budget)."""
    found = {}
    for plan in sorted(results.glob("[0-9]*-sf*-*/plan.json")):
        sf = int(re.search(r"-sf(\d+)-", plan.parent.name)[1])
        name = Path(json.loads(plan.read_text())["config"]).stem.rsplit("-", 1)[0]
        found.setdefault(sf, set()).add(name)
    return {sf: "/".join(sorted(names)) for sf, names in found.items()}


def best(runs):
    """Each (SF, profile)'s fastest selected iteration across campaigns."""
    chosen = {}
    for run in runs:
        key = run.sf, run.profile
        if run.selected and (key not in chosen or run.sum_s < chosen[key].sum_s):
            chosen[key] = run
    return chosen


def ratios(chosen, reference):
    """This run's best over London's, for every (SF, profile) both ran."""
    return {
        key: run.sum_s / reference[key].sum_s
        for key, run in chosen.items()
        if key in reference
    }


def coverage(runs, last_sf):
    """How many iterations each best is chosen from, and which profiles stop early."""
    counts = Counter((run.sf, run.profile) for run in runs)
    usual = Counter(counts.values()).most_common(1)[0][0]
    fewer = [
        f"SF{sf} {p} has {n}"
        for (sf, p), n in sorted(
            counts.items(), key=lambda c: (c[0][0], PROFILES.index(c[0][1]))
        )
        if n != usual
    ]
    note = f"best of {usual} complete iterations"
    note += f" ({', '.join(fewer)})" if fewer else ""
    stops = []
    for p in PROFILES:
        have = [sf for sf, profile in counts if profile == p]
        if have and max(have) < last_sf:
            stops.append(f"{p} above SF{max(have)}")
    return note, stops


def css(mode):
    return "".join(f".{role[0]}{{{role[1]}:{role[2 + mode]}}}" for role in ROLES)


def text(x, y, value, cls="muted", size=SIZE, anchor="start", extra=""):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" '
        f'text-anchor="{anchor}"{extra}>{escape(value)}</text>'
    )


def placed_text(spot, value, cls="ink"):
    return text(spot[0], spot[1], value, cls, anchor=spot[2], extra=DY)


def box(x, y, value, anchor="middle"):
    """The estimated box of one line of digits centred vertically on y."""
    width = CHAR * len(value)
    left = {"start": x, "middle": x - width / 2, "end": x - width}[anchor]
    return left, y - 7, left + width, y + 7


def clear(candidate, taken):
    return all(
        candidate[2] <= t[0]
        or t[2] <= candidate[0]
        or candidate[3] <= t[1]
        or t[3] <= candidate[1]
        for t in taken
    )


def crosses(edges, segment, margin=2):
    """Whether a line segment passes within margin of a box (Liang-Barsky clipping)."""
    (ax, ay), (bx, by) = segment
    enter, leave = 0.0, 1.0
    for step, room in (
        (ax - bx, ax - edges[0] + margin),
        (bx - ax, edges[2] + margin - ax),
        (ay - by, ay - edges[1] + margin),
        (by - ay, edges[3] + margin - ay),
    ):
        if step == 0:
            if room < 0:
                return False
        elif step < 0:
            enter = max(enter, room / step)
        else:
            leave = min(leave, room / step)
    return enter <= leave


def free(spots, value, taken, area, lines=()):
    """The first (x, y, anchor) spot whose text box stays inside area, overlaps nothing
    already taken and keeps clear of every line segment, or None. Labels have no
    backing, so a line never stops short at one."""
    for spot in spots:
        edges = box(spot[0], spot[1], value, spot[2])
        if (
            area[0] <= edges[0]
            and edges[2] <= area[2]
            and area[1] <= edges[1]
            and edges[3] <= area[3]
            and clear(edges, taken)
            and not any(crosses(edges, line) for line in lines)
        ):
            return spot
    return None


def segments(points):
    return list(zip(points, points[1:]))


def dot(x, y, colour, ring=True):
    """This run's mark; it carries a surface ring except in the legend, where the ring
    would cut the key's solid line into dashes."""
    return MARKS["dot"].format(x=x, y=y, c=colour, ring=" ring" * ring)


def diamond(x, y, cls, width=1.5):
    return MARKS["diamond"].format(x=x, top=y - DIAMOND, d=DIAMOND, cls=cls, w=width)


def polyline(points, colour, style):
    path = " ".join(f"{a:.1f},{b:.1f}" for a, b in points)
    return (
        f'<polyline points="{path}" class="line-{colour}" fill="none" {style} '
        f'stroke-linejoin="round"/>'
    )


def beam(x, top, bottom):
    """A thin vertical bracket with short caps, measuring from top to bottom."""
    return (
        f'<path d="M{x - 2.5:.1f} {top:.1f}h5M{x:.1f} {top:.1f}V{bottom:.1f}'
        f'M{x - 2.5:.1f} {bottom:.1f}h5" class="line-key" fill="none" stroke-width="1"/>'
    )


def hit(x, y):
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="12" fill="none" pointer-events="all"/>'
    )


def bounds(ticks, low, high):
    return max(t for t in ticks if t <= low), min(t for t in ticks if t >= high)


def gutter(lo, hi, ticks, fmt):
    """The width left of a data area that holds its spine offset, its ticks and its
    widest tick label."""
    widest = max(len(fmt(t)) for t in ticks if lo <= t <= hi)
    return round(OFFSET + TICK + 4 + CHAR * widest)


def layout(ratio_axis, latency_axis):
    """Both panels' data areas, equally wide so the scale factors sit at the same places
    in both, with the plot row flush with the header's left margin: the ratio panel's
    title and widest tick label start at MARGIN."""
    left, right = MARGIN + gutter(*ratio_axis), WIDTH - MARGIN
    width = (right - left - GAP - gutter(*latency_axis)) // 2
    return (left, left + width), (right - width, right)


def frame(out, panel, sfs, lo, hi, ticks, fmt, title, recipes):
    """Draw one panel's title, flush with its tick labels, its spines, ticks and tick
    labels, and a divider with a label over each run of scale factors that share a
    recipe. Return the x and y scales and the divider boxes, which labels must avoid."""
    left, right = panel
    span = math.log10(sfs[-1] / sfs[0]) or 1

    def x(sf, profile=None):
        shift = (PROFILES.index(profile) - 1) * PROFILE_DODGE if profile else 0
        return (
            left
            + PAD
            + math.log10(sf / sfs[0]) / span * (right - left - 2 * PAD)
            + shift
        )

    def y(value):
        return BOTTOM - math.log10(value / lo) / math.log10(hi / lo) * (BOTTOM - TOP)

    out.append(
        text(
            left - gutter(lo, hi, ticks, fmt),
            TOP - 34,
            title,
            "ink",
            15,
            extra=' font-weight="600"',
        )
    )
    names = [recipes.get(sf, "") for sf in sfs]
    splits = [
        x(math.sqrt(a * b))
        for a, b, first, second in zip(sfs, sfs[1:], names, names[1:])
        if first != second
    ]
    edges = [left, *splits, right]
    runs = [name for i, name in enumerate(names) if i == 0 or name != names[i - 1]]
    for name, start, end in zip(runs, edges, edges[1:]):
        if name:
            label = RECIPES.get(name, f"{name} YAML")
            out.append(
                text((start + end) / 2, TOP - 12, label, anchor="middle", extra=DY)
            )
    for split in splits:
        out.append(
            f'<line x1="{split:.1f}" y1="{TOP - 22}" x2="{split:.1f}" y2="{BOTTOM}" '
            f'class="axis"/>'
        )
    # Both spines are trimmed to their outer ticks.
    spine, base = left - OFFSET, BOTTOM + OFFSET
    marks = [f"M{spine} {y(lo):.1f}V{y(hi):.1f}"]
    for t in ticks:
        if lo <= t <= hi:
            marks.append(f"M{spine} {y(t):.1f}h-{TICK}")
            out.append(
                text(spine - TICK - 4, y(t), fmt(t), "tick", anchor="end", extra=DY)
            )
    marks.append(f"M{x(sfs[0]):.1f} {base}H{x(sfs[-1]):.1f}")
    for sf in sfs:
        marks.append(f"M{x(sf):.1f} {base}v{TICK}")
        out.append(
            text(x(sf), base + TICK + 14, f"SF{sf}", "tick", anchor="middle", extra=DY)
        )
    out.append(
        f'<path d="{"".join(marks)}" class="spine" fill="none" stroke-width="1.25" '
        f'stroke-linecap="square"/>'
    )
    return x, y, [(split - 1, TOP, split + 1, BOTTOM) for split in splits]


def plot(runs, london_runs, recipes, engine, instance, region, london, london_region):
    chosen, reference = best(runs), best(london_runs)
    ratio = ratios(chosen, reference)
    sfs = sorted({run.sf for run in runs + london_runs})
    present = [p for p in PROFILES if any(k[1] == p for k in [*chosen, *reference])]
    cells = [
        (sf, p)
        for sf in sfs
        for p in present
        if (sf, p) in chosen or (sf, p) in reference
    ]

    here, there = coverage(runs, sfs[-1]), coverage(london_runs, sfs[-1])
    if here == there:
        note = f"Points are each run's {here[0]}"
        note += f"; neither ran {' or '.join(here[1])}." if here[1] else "."
    else:
        note = f"Dots are {engine}'s {here[0]}; diamonds, London's {there[0]}."
        for who, (_, stops) in ((engine, here), ("London", there)):
            note += f" {who} ran no {' or '.join(stops)}." if stops else ""
    title = f"TPC-H Q1–Q22 latency by scale factor, {instance}"
    subtitle = (
        f"London's results ({london_region}, Sirius {london}) of the guide configs "
        f"reproduced on Sirius {engine} ({region})."
    )

    def compare(sf, p):
        """Both runs' best for one cell, and this run's time over London's."""
        mine, theirs = chosen.get((sf, p)), reference.get((sf, p))
        parts = [f"{engine} {mine.sum_s:,.2f} s" if mine else f"no {engine} run"]
        parts.append(f"London {theirs.sum_s:,.2f} s" if theirs else "no London run")
        if (sf, p) in ratio:
            parts.append(f"{ratio[sf, p]:.2f}× London")
        return ", ".join(parts)

    desc = "Best Q1–Q22 sum per scale factor and profile. " + "; ".join(
        f"SF{sf} {p}: {compare(sf, p)}" for sf, p in cells
    )

    # Each panel's axis: its tick range, its ticks and their format.
    ratio_axis = (
        *bounds(RATIO_TICKS, min([*ratio.values(), 0.75]), max([*ratio.values(), 1.5])),
        RATIO_TICKS,
        lambda t: f"{t:g}×",
    )
    values = [run.sum_s for run in [*chosen.values(), *reference.values()]]
    latency_axis = (
        *bounds(LATENCY_TICKS, min(values), max(values)),
        LATENCY_TICKS,
        lambda t: f"{t:,g}",
    )
    ratio_panel, latency_panel = layout(ratio_axis, latency_axis)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc" '
        f'font-family="{FONT}">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(desc)}.</desc>',
        f"<style>{css(0)}@media (prefers-color-scheme: dark){{{css(1)}}}</style>",
        f'<rect class="surface" width="{WIDTH}" height="{HEIGHT}" rx="6"/>',
        text(MARGIN, 32, title, "ink", 19, extra=' font-weight="600"'),
        text(MARGIN, 56, subtitle),
        text(MARGIN, 76, note),
        text(
            (ratio_panel[0] + latency_panel[1]) / 2,
            BOTTOM + OFFSET + TICK + 42,
            "TPC-H scale factor (log scale)",
            "tick",
            anchor="middle",
            extra=DY,
        ),
    ]

    # One legend for both panels: hue names the profile; the neutral marks name the
    # run in the latency panel.
    left, row = MARGIN, 104
    for p in present:
        out.append(f'<circle cx="{left + 5}" cy="{row}" r="5" class="fill-{p}"/>')
        out.append(text(left + 16, row, p, "ink", extra=DY))
        left += 16 + CHAR * len(p) + 20
    left += 16
    label = f"{engine}, best iteration"
    out.append(polyline([(left, row), (left + 30, row)], "key", SOLID))
    out.append(dot(left + 15, row, "key", ring=False))
    out.append(text(left + 38, row, label, extra=DY))
    left += 38 + CHAR * len(label) + 24
    label = f"London {london}, best iteration"
    out.append(diamond(left + DIAMOND, row, "line-key"))
    out.append(text(left + 2 * DIAMOND + 8, row, label, extra=DY))
    left += 2 * DIAMOND + 8 + CHAR * len(label) + 24
    out.append(beam(left + 3, row - 8, row + 8))
    out.append(text(left + 12, row, "pinned ÷ hot", extra=DY))

    # Ratio panel: London is the 1x baseline, faster below it and slower above it.
    x, y, dividers = frame(
        out,
        ratio_panel,
        sfs,
        *ratio_axis,
        f"Ratio to London {london} (best ÷ best; 1× = London)",
        recipes,
    )
    left, right = ratio_panel
    area, one = (left, TOP, right, BOTTOM), y(1)
    out.append(
        f'<line x1="{left}" y1="{one:.1f}" x2="{right}" y2="{one:.1f}" class="line-key" '
        f'stroke-width="1.25"/>'
    )
    # Labels avoid the dots (with their rings), each other, the dividers, the 1x line
    # and every profile's line.
    taken = [
        (x(sf, p) - 6, y(r) - 6, x(sf, p) + 6, y(r) + 6) for (sf, p), r in ratio.items()
    ]
    taken += [*dividers, (left, one - 0.625, right, one + 0.625)]
    for words, level in (
        ("slower than London", TOP + 12),
        ("faster than London", BOTTOM - 12),
    ):
        out.append(text(left + 8, level, words, extra=DY))
        taken.append(box(left + 8, level, words, "start"))
    lines = []
    for p in present:
        points = [(x(sf, p), y(ratio[sf, p])) for sf in sfs if (sf, p) in ratio]
        if points:
            out.append(polyline(points, p, THIN))
            lines += segments(points)

    # Within each scale factor the labels keep their dots' vertical order: each lies
    # strictly between the dots above and below its own, and below the label above it.
    # The top dot's label never sits below its dot, the bottom dot's never above it, and
    # a label crosses to the other side of 1x only when its own side has no room. A
    # label blocked above or below its dot shifts sideways by up to 8 px, then tries the
    # two diagonals.
    def around(cx, cy, side):
        level = cy + 14 * side
        return [(cx + d, level, "middle") for d in (0, -4, 4, -8, 8)] + [
            (cx - 6, cy + 13 * side, "end"),
            (cx + 6, cy + 13 * side, "start"),
        ]

    for sf in sfs:
        column = sorted(
            (p for p in present if (sf, p) in ratio), key=lambda p: -ratio[sf, p]
        )
        heights = [y(ratio[sf, p]) for p in column]
        previous = -math.inf
        for rank, p in enumerate(column):
            cx, cy, value = x(sf, p), heights[rank], f"{ratio[sf, p]:.2f}×"
            above, below = around(cx, cy, -1), around(cx, cy, 1)
            beside = [(cx + 10, cy, "start"), (cx - 10, cy, "end")]
            spots = (
                [*above, *beside, *below] if rank == 0 else [*below, *above, *beside]
            )
            upper = heights[rank - 1] if rank else -math.inf
            lower = heights[rank + 1] if rank + 1 < len(column) else math.inf
            first, last = rank == 0, rank == len(column) - 1
            spots = [
                s
                for s in spots
                if max(upper, previous) < s[1] < lower
                and (s[1] <= cy or not first)
                and (s[1] >= cy or not last)
            ]
            spots.sort(key=lambda s: s[1] + 7 >= one if cy < one else s[1] - 7 <= one)
            spot = free(spots, value, taken, area, lines)
            if spot is None:
                raise SystemExit(
                    f"No spot for SF{sf} {p}'s label keeps its column's order"
                )
            taken.append(box(spot[0], spot[1], value, spot[2]))
            previous = spot[1]
            out.append(
                f"<g><title>{escape(f'SF{sf} {p}: {compare(sf, p)}')}</title>"
                f"{hit(cx, cy)}{dot(cx, cy, p)}{placed_text(spot, value)}</g>"
            )

    # Latency panel: a line through this run's best, London's best as a hollow diamond
    # on the same x, drawn over the dot.
    x, y, dividers = frame(
        out,
        latency_panel,
        sfs,
        *latency_axis,
        "Latency, Q1–Q22 sum (s, log scale)",
        recipes,
    )
    left, right = latency_panel
    area = left, TOP, right, BOTTOM
    taken = [*dividers]
    for sf, p in cells:
        size = DIAMOND + 1 if (sf, p) in reference else 6
        for run in (chosen.get((sf, p)), reference.get((sf, p))):
            if run:
                taken.append(
                    (
                        x(sf, p) - size,
                        y(run.sum_s) - size,
                        x(sf, p) + size,
                        y(run.sum_s) + size,
                    )
                )
    lines = []
    for p in present:
        points = [(x(sf, p), y(chosen[sf, p].sum_s)) for sf in sfs if (sf, p) in chosen]
        if points:
            out.append(polyline(points, p, SOLID))
            lines += segments(points)
    for sf, p in cells:
        cx = x(sf, p)
        mine, theirs = chosen.get((sf, p)), reference.get((sf, p))
        body = [f"<g><title>{escape(f'SF{sf} {p}: {compare(sf, p)}')}</title>"]
        body += [hit(cx, y(run.sum_s)) for run in (mine, theirs) if run]
        if mine:
            body.append(dot(cx, y(mine.sum_s), p))
        if theirs:
            body.append(diamond(cx, y(theirs.sum_s), f"line-{p}"))
        out.append("".join(body) + "</g>")
    # Pinned keeps the data in host memory, so pinned ÷ hot is the share of the hot
    # time left once reading data is taken out: a bracket between the two dots, its
    # label beside it, clear of every line and mark.
    for sf in sfs:
        hot, pinned = chosen.get((sf, "hot")), chosen.get((sf, "pinned"))
        if not (hot and pinned):
            continue
        bx = (x(sf, "hot") + x(sf, "pinned")) / 2
        upper, lower = y(hot.sum_s), y(pinned.sum_s)
        share = f"{pinned.sum_s / hot.sum_s:.0%}"
        levels = [(upper + lower) / 2 + d for d in (0, -6, 6, -12, 12, -18, 18)]
        spots = [(bx + 6, level, "start") for level in levels]
        spots += [(bx - 6, level, "end") for level in levels]
        spots = [s for s in spots if upper <= s[1] <= lower]
        spot = free(spots, share, taken, area, lines)
        if spot is None:
            raise SystemExit(f"No clear spot for SF{sf}'s pinned ÷ hot label")
        taken.append(box(spot[0], spot[1], share, spot[2]))
        lines.append(((bx, upper), (bx, lower)))
        note = (
            f"SF{sf} pinned ÷ hot: {pinned.sum_s / hot.sum_s:.1%} "
            f"({pinned.sum_s:,.2f} s of {hot.sum_s:,.2f} s)"
        )
        out.append(
            f"<g><title>{escape(note)}</title>{beam(bx, upper, lower)}"
            f"{placed_text(spot, share, 'muted')}</g>"
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=STUDY / "results",
        help="directory holding the campaigns' *-iteration-sums.csv files",
    )
    parser.add_argument(
        "--london-dir",
        type=Path,
        default=LONDON,
        help="London snapshot holding iteration-sums.csv and manifest.json",
    )
    parser.add_argument(
        "--output", type=Path, help="default: <results-dir>/sf-latency.svg"
    )
    args = parser.parse_args()
    runs = load(args.results_dir)
    if not runs:
        raise SystemExit(
            f"No complete iterations in {args.results_dir}/*-iteration-sums.csv"
        )
    # Compare only the scale factors this study ran; London ran more of them.
    ran = {run.sf for run in runs}
    london_runs = [
        run
        for run in read(args.london_dir / "iteration-sums.csv", "London")
        if run.sf in ran
    ]
    manifest = json.loads((ROOT / "manifest.json").read_text())
    london = json.loads((args.london_dir / "manifest.json").read_text())
    provenance = sorted(args.results_dir.glob("*/provenance.json"))[0]
    output = args.output or args.results_dir / "sf-latency.svg"
    output.write_text(
        plot(
            runs,
            london_runs,
            load_recipes(args.results_dir),
            engine=manifest["engine"]["commit"][:8],
            instance=manifest["machine"]["instance_type"],
            region=json.loads(provenance.read_text())["ec2"]["region"],
            london=london["engine_commit"][:8],
            london_region=london["region"],
        )
    )
    print(f"{output}: {len(runs)} iterations, {len(london_runs)} London iterations")


if __name__ == "__main__":
    main()
