#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Plot every Q1–Q22 iteration of the variance cells in execution order as an SVG.

    python3 bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba/scripts/plot_variance.py \
      [--data FILE] [--output FILE]

FILE defaults to results/variance-20261210/iteration-sums.csv, and the SVG goes beside
it as iterations.svg. One panel per scale factor, each with its own linear axis of
seconds from 0. The x axis holds a slot per iteration in execution order within a cell:
cold 1-5, a divider, then hot 1-5. Colour is the profile, as in sf-latency.svg. The
20261210 campaign is a dot per iteration, joined within each profile; 20261208 is a
hollow circle and London a hollow diamond, set to either side of the slot. Each SF's
20261210 cold iteration 1 carries its ratio to the median of cold iterations 2-5 when a
clear spot exists. Every mark has a <title> with its value. The palette and drawing
helpers are shared with plot_sf_results.py. Standard library only; the SVG is static (no
scripts or web fonts) so it renders on GitHub, and it follows the viewer's light or dark
colour scheme.
"""
import argparse
import csv
import json
from pathlib import Path
import statistics
from xml.sax.saxutils import escape

from plot_sf_results import (
    CHAR,
    DIAMOND,
    DY,
    FONT,
    GAP,
    MARGIN,
    OFFSET,
    ROLES,
    SOLID,
    TICK,
    box,
    diamond,
    dot,
    free,
    polyline,
    segments,
    text,
)

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parent  # bench/g7e-ee5c1d40, whose manifest.json pins the machine
DATA = STUDY / "results/variance-20261210/iteration-sums.csv"
PROFILES = ("cold", "hot")
# The campaign whose iterations are joined by a line; it sits on the slot.
MAIN = "20261210"
# Each campaign's mark and side of the slot. London's diamond goes left: hot iteration 1
# has no line to its left, and the line falling from hot 1 to hot 2 would run through a
# diamond on the right.
CAMPAIGNS = {
    "20261210": ("dot", 0),
    "20261208": ("circle", 1),
    "london-20261123": ("diamond", -1),
}
# How far the side marks sit from the slot: enough that an equal 20261208 value clears
# the dot.
DODGE = 11.5
CIRCLE = 4.5
# Half the width of each mark, its stroke or ring included.
REACH = {"dot": 6, "circle": CIRCLE + 0.75, "diamond": DIAMOND + 0.75}
# The room kept between the divider and the marks either side of it.
CLEAR = 5
WIDTH, HEIGHT = 1100, 524
TOP, BOTTOM = 172, 452
# Linear tick steps, tried in order until a panel's top fits in MAX_STEPS of them.
STEPS = [m * 10**e for e in range(0, 5) for m in (1, 2, 5)]
MAX_STEPS = 7
COLOURS_USED = ("cold", "hot", "key")
ROLES_USED = [
    role
    for role in ROLES
    if "-" not in role[0] or role[0].split("-", 1)[1] in COLOURS_USED
]


def css(mode):
    return "".join(f".{role[0]}{{{role[1]}:{role[2 + mode]}}}" for role in ROLES_USED)


def load(path):
    """Each (campaign, SF, profile)'s complete (22-query) iterations, and each
    campaign's engine."""
    runs, engines = {}, {}
    with path.open() as stream:
        for row in csv.DictReader(stream):
            if int(row["queries"]) != 22:
                continue
            key = row["campaign"], int(row["scale_factor"]), row["profile"]
            runs.setdefault(key, {})[int(row["iteration"])] = float(row["sum_s"])
            engines[row["campaign"]] = row["engine"]
    return runs, engines


def label(campaign, engines):
    if campaign.startswith("london-"):
        return f"London {engines[campaign]}"
    return f"{engines[campaign]} {campaign}"


def ticks(values):
    """Ticks from 0 at the first step that covers the largest value in MAX_STEPS."""
    top = max(values)
    step = next(s for s in STEPS if top <= s * MAX_STEPS)
    count = -(-top // step)
    return [step * i for i in range(int(count) + 1)]


def gutter(axis):
    return round(OFFSET + TICK + 4 + CHAR * max(len(f"{t:,g}") for t in axis))


def circle(x, y, cls):
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{CIRCLE}" class="{cls}" fill="none" '
        f'stroke-width="1.5"/>'
    )


def mark(kind, x, y, profile):
    if kind == "dot":
        return dot(x, y, profile)
    if kind == "circle":
        return circle(x, y, f"line-{profile}")
    return diamond(x, y, f"line-{profile}")


def hit(x, y):
    """A hover target as wide as the dodge, so neighbouring marks' targets meet without
    overlapping."""
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{DODGE / 2:g}" fill="none" '
        f'pointer-events="all"/>'
    )


def plot(runs, engines, instance):
    """The SVG, and a note for each ratio label left out for want of a clear spot."""
    unknown = sorted({c for c, _, _ in runs} - set(CAMPAIGNS))
    if unknown:
        raise SystemExit(f"No mark for campaign {', '.join(unknown)}")
    order = [c for c in CAMPAIGNS if any(key[0] == c for key in runs)]
    sfs = sorted({sf for _, sf, _ in runs})
    per = max(i for key, its in runs.items() if key[0] == MAIN for i in its)
    slots = len(PROFILES) * per

    def slot(profile, iteration):
        return PROFILES.index(profile) * per + iteration - 1

    # Which campaigns reach each slot in any panel, and so how far its marks spread.
    present = {}
    for (campaign, _, profile), its in runs.items():
        for i in its:
            present.setdefault(slot(profile, i), set()).add(campaign)

    def spread(s):
        reach = [
            (CAMPAIGNS[c][1] * DODGE, REACH[CAMPAIGNS[c][0]])
            for c in present.get(s, [])
        ]
        return min(o - r for o, r in reach), max(o + r for o, r in reach)

    axes = {
        sf: ticks(
            [v for key, its in runs.items() if key[1] == sf for v in its.values()]
        )
        for sf in sfs
    }
    gutters = [gutter(axes[sf]) for sf in sfs]
    first, right = MARGIN + gutters[0], WIDTH - MARGIN
    width = (right - first - sum(GAP + g for g in gutters[1:])) // len(sfs)
    lefts = [first]
    for g in gutters[1:]:
        lefts.append(lefts[-1] + width + GAP + g)
    # The data area holds the outer marks 4px in from its edges, and the divider keeps
    # CLEAR from the last cold slot's marks and the first hot slot's.
    pad_left, pad_right = 4 - spread(0)[0], spread(slots - 1)[1] + 4
    split = spread(per - 1)[1] - spread(per)[0] + 2 * CLEAR
    step = (width - pad_left - pad_right - split) / (slots - 2)
    if split < step:
        split = step = (width - pad_left - pad_right) / (slots - 1)

    def offset(s):
        return pad_left + s * step + (split - step if s >= per else 0)

    # The divider sits midway across the free space between the two sides' marks.
    divider = (offset(per - 1) + spread(per - 1)[1] + offset(per) + spread(per)[0]) / 2

    title = f"TPC-H Q1–Q22 sum per iteration, {instance}"
    subtitle = (
        "x is execution order within each cell. A slot is an iteration's position in "
        "its cell, not the same moment across campaigns."
    )
    note = (
        "In each panel a campaign's cold and hot cells read the same S3 prefix. Hot "
        f"iteration 1 reads S3; hot 2–{per} are served from a host cache."
    )

    def tip(campaign, sf, profile, i, value):
        return (
            f"{campaign} ({engines[campaign]}), SF{sf} {profile}, iteration {i}: "
            f"{value:,.2f} s"
        )

    desc = "; ".join(
        f"SF{sf} {p}: "
        + ", ".join(
            f"{label(c, engines)} "
            + " / ".join(f"{v:,.2f}" for _, v in sorted(runs[c, sf, p].items()))
            + " s"
            for c in order
            if (c, sf, p) in runs
        )
        for sf in sfs
        for p in PROFILES
    )
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc" '
        f'font-family="{FONT}">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">Q1–Q22 sum per iteration in execution order. '
        f"{escape(desc)}.</desc>",
        f"<style>{css(0)}@media (prefers-color-scheme: dark){{{css(1)}}}</style>",
        f'<rect class="surface" width="{WIDTH}" height="{HEIGHT}" rx="6"/>',
        text(MARGIN, 32, title, "ink", 19, extra=' font-weight="600"'),
        text(MARGIN, 56, subtitle),
        text(MARGIN, 76, note),
        text(
            (first + lefts[-1] + width) / 2,
            BOTTOM + OFFSET + TICK + 42,
            f"Iteration within its cell, in execution order. Labels: {MAIN} cold "
            f"iteration 1 ÷ median of cold 2–{per}.",
            "tick",
            anchor="middle",
            extra=DY,
        ),
    ]

    # One legend for every panel: hue names the profile, the neutral marks the campaign.
    left, row = MARGIN, 104
    for p in PROFILES:
        out.append(f'<circle cx="{left + 5}" cy="{row}" r="5" class="fill-{p}"/>')
        out.append(text(left + 16, row, p, "ink", extra=DY))
        left += 16 + CHAR * len(p) + 20
    left += 16
    for c in order:
        kind, words = CAMPAIGNS[c][0], label(c, engines)
        if c == MAIN:
            words += f" ({per} iterations)"
            out.append(polyline([(left, row), (left + 30, row)], "key", SOLID))
            out.append(dot(left + 15, row, "key", ring=False))
            start = left + 38
        elif kind == "circle":
            out.append(circle(left + CIRCLE + 1, row, "line-key"))
            start = left + 2 * CIRCLE + 10
        else:
            out.append(diamond(left + DIAMOND, row, "line-key"))
            start = left + 2 * DIAMOND + 8
        out.append(text(start, row, words, extra=DY))
        left = start + CHAR * len(words) + 24

    dropped = []
    for sf, left, axis in zip(sfs, lefts, [axes[sf] for sf in sfs]):
        right, top = left + width, axis[-1]

        def x(s, campaign=MAIN, left=left):
            return left + offset(s) + CAMPAIGNS[campaign][1] * DODGE

        def y(value, top=top):
            return BOTTOM - value / top * (BOTTOM - TOP)

        split_x = left + divider
        out.append(
            text(
                left - gutter(axis),
                TOP - 34,
                f"SF{sf}, Q1–Q22 sum (s)",
                "ink",
                15,
                extra=' font-weight="600"',
            )
        )
        for p in PROFILES:
            centre = (x(slot(p, 1)) + x(slot(p, per))) / 2
            out.append(text(centre, TOP - 12, p, anchor="middle", extra=DY))
        out.append(
            f'<line x1="{split_x:.1f}" y1="{TOP - 22}" x2="{split_x:.1f}" '
            f'y2="{BOTTOM}" class="axis"/>'
        )
        # Both spines are trimmed to their outer ticks.
        spine, base = left - OFFSET, BOTTOM + OFFSET
        marks = [f"M{spine} {y(0):.1f}V{y(top):.1f}"]
        for t in axis:
            marks.append(f"M{spine} {y(t):.1f}h-{TICK}")
            out.append(
                text(spine - TICK - 4, y(t), f"{t:,g}", "tick", anchor="end", extra=DY)
            )
        marks.append(f"M{x(0):.1f} {base}H{x(slots - 1):.1f}")
        for s in range(slots):
            marks.append(f"M{x(s):.1f} {base}v{TICK}")
            out.append(
                text(
                    x(s),
                    base + TICK + 14,
                    str(s % per + 1),
                    "tick",
                    anchor="middle",
                    extra=DY,
                )
            )
        out.append(
            f'<path d="{"".join(marks)}" class="spine" fill="none" stroke-width="1.25" '
            f'stroke-linecap="square"/>'
        )

        # 20261210's line runs within each profile only, never across the divider.
        lines = []
        for p in PROFILES:
            its = sorted(runs.get((MAIN, sf, p), {}).items())
            points = [(x(slot(p, i)), y(v)) for i, v in its]
            if len(points) > 1:
                out.append(polyline(points, p, SOLID))
                lines += segments(points)
        # Dots first, then the hollow marks over them, so no ring cuts an outline.
        taken = [(split_x - 1, TOP, split_x + 1, BOTTOM)]
        for c in order:
            kind = CAMPAIGNS[c][0]
            for p in PROFILES:
                for i, v in sorted(runs.get((c, sf, p), {}).items()):
                    cx, cy, r = x(slot(p, i), c), y(v), REACH[kind] + 1
                    taken.append((cx - r, cy - r, cx + r, cy + r))
                    out.append(
                        f"<g><title>{escape(tip(c, sf, p, i, v))}</title>"
                        f"{hit(cx, cy)}{mark(kind, cx, cy, p)}</g>"
                    )

        # The ratio sits above, beside or below its dot, clear of every mark, line and
        # the divider, inside the cold side; with no such spot it is left out.
        cold = runs.get((MAIN, sf, "cold"), {})
        if 1 in cold and len(cold) > 2:
            median = statistics.median(v for i, v in cold.items() if i > 1)
            ratio = cold[1] / median
            value = f"{ratio:.2f}×"
            cx, cy = x(slot("cold", 1)), y(cold[1])
            spots = [(cx + d, cy - 16, "middle") for d in (0, -4, 4, -8, 8)]
            spots += [(cx + 8, cy - 13, "start"), (cx - 8, cy - 13, "end")]
            spots += [(cx + 10, cy, "start"), (cx - 10, cy, "end")]
            spots += [(cx + d, cy + 16, "middle") for d in (0, -4, 4, -8, 8)]
            spot = free(spots, value, taken, (left, TOP, split_x, BOTTOM), lines)
            if spot is None:
                dropped.append(f"no clear spot for SF{sf}'s {value} label")
            else:
                taken.append(box(spot[0], spot[1], value, spot[2]))
                words = (
                    f"SF{sf} {MAIN} cold iteration 1 ÷ median of cold 2–{per}: "
                    f"{cold[1]:,.2f} s ÷ {median:,.2f} s = {ratio:.2f}×"
                )
                out.append(
                    f"<g><title>{escape(words)}</title>"
                    f"{text(spot[0], spot[1], value, 'ink', anchor=spot[2], extra=DY)}"
                    f"</g>"
                )
    out.append("</svg>")
    return "\n".join(out) + "\n", dropped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=DATA,
        help="iteration-sums.csv with campaign and engine columns",
    )
    parser.add_argument(
        "--output", type=Path, help="default: iterations.svg beside the data"
    )
    args = parser.parse_args()
    runs, engines = load(args.data)
    if MAIN not in engines:
        raise SystemExit(f"No complete iterations of campaign {MAIN} in {args.data}")
    manifest = json.loads((ROOT / "manifest.json").read_text())
    svg, dropped = plot(runs, engines, manifest["machine"]["instance_type"])
    output = args.output or args.data.with_name("iterations.svg")
    output.write_text(svg)
    count = sum(len(its) for its in runs.values())
    print(f"{output}: {count} iterations")
    for words in dropped:
        print(f"  {words}")


if __name__ == "__main__":
    main()
