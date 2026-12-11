#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Plot the httpfs_external_file_cache ablation as a two-panel SVG.

    python3 bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba/scripts/plot_ablation.py \
      [--data DIR] [--london-dir DIR] [--output FILE]

DIR defaults to results/ablation-file-cache, whose iteration-sums.csv and per-query.csv
it reads, and the SVG goes there as ablation.svg. London's hot bests come from
summary.csv in the London snapshot plot_sf_results.py uses. Every cell is hot and every
statistic uses iterations 2-5 only. The left panel shows each arm's best Q1–Q22 sum
divided by London's hot best: the control as a hollow circle, cache on as a dot, a line
between them, and the 20261210 campaign's cell, the control's recipe on an earlier run,
as a small grey circle beside them. The right panel shows each query's median with the
cache on divided by its median in the control, one dot per query in a swarm per scale
factor, with the change in seconds per Q1–Q22 run and the count of faster queries
above.
Every mark has a <title> with its seconds. The palette and drawing helpers are shared
with plot_sf_results.py. Standard library only; the SVG is static (no scripts or web
fonts) so it renders on GitHub, and it follows the viewer's light or dark colour scheme.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import statistics
from xml.sax.saxutils import escape

from plot_sf_results import (
    CHAR,
    DY,
    FONT,
    GAP,
    LONDON,
    MARGIN,
    OFFSET,
    ROLES,
    TICK,
    box,
    dot,
    free,
    text,
)

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parent  # bench/g7e-ee5c1d40, whose manifest.json pins the machine
DATA = STUDY / "results/ablation-file-cache"
KNOB = "executor.scan_manager.httpfs_external_file_cache"
ON, CONTROL, CAMPAIGN = "cache-on", "control", "campaign-20261210"
NAMES = {
    ON: "cache on",
    CONTROL: "control, cache off",
    CAMPAIGN: "campaign 20261210, cache off",
}
# The report counts a query at or above this ratio as unchanged, and below it as faster.
UNCHANGED = 0.99
# Every cell is hot, so everything takes the hot colour; "key" is the grey of the
# campaign's mark and the reference lines.
COLOURS_USED = ("hot", "key")
ROLES_USED = [
    role
    for role in ROLES
    if "-" not in role[0] or role[0].split("-", 1)[1] in COLOURS_USED
]
WIDTH, HEIGHT = 1100, 524
# Each right-hand column carries two header lines above the frame.
TOP, BOTTOM = 194, 474
# Both y axes tick every STEP, from half a step below the data to half a step above.
STEP = 0.05
# The left panel's data width; the right panel takes the rest.
LEFT_WIDTH = 360
# Cache on's dot (plot_sf_results' r=5 dot, without its ring), the control's hollow
# circle, the campaign's smaller grey one and its offset to the left.
DOT, CIRCLE, SMALL, CAMPAIGN_DODGE = 5, 4.5, 3.5, 18
# Each query's dot, and the centre-to-centre distance the swarm keeps between dots.
SWARM, SPACING = 4, 10


def css(mode):
    return "".join(f".{role[0]}{{{role[1]}:{role[2 + mode]}}}" for role in ROLES_USED)


def read(path, key, value):
    """{key(row): {iteration: value}} for every row of a CSV, skipping incomplete
    (fewer than 22-query) iteration sums."""
    found = {}
    with path.open() as stream:
        for row in csv.DictReader(stream):
            if row.get("queries", "22") == "22":
                found.setdefault(key(row), {})[int(row["iteration"])] = float(
                    row[value]
                )
    return found


def later(its):
    """The values of iterations 2 on; iteration 1 reads the table data from S3."""
    return [v for i, v in sorted(its.items()) if i > 1]


def ticks(values, around=()):
    """Multiples of STEP from half a step below the lowest value (or the lowest of
    around) to half a step above the highest."""
    low = min([*values, *around]) / STEP - 0.5
    high = max([*values, *around]) / STEP + 0.5
    return [k * STEP for k in range(math.floor(low), math.ceil(high) + 1)]


def gutter(axis):
    return round(OFFSET + TICK + 4 + CHAR * max(len(f"{t:.2f}×") for t in axis))


def circle(x, y, r, cls):
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="{cls}" fill="none" '
        f'stroke-width="1.5"/>'
    )


def disc(x, y, r=SWARM):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="fill-hot"/>'


def hit(x, y, r):
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:g}" fill="none" '
        f'pointer-events="all"/>'
    )


def rule(x1, x2, y):
    return (
        f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" class="line-key" '
        f'stroke-width="1.25"/>'
    )


def swarm(heights):
    """Offsets from the column's centre for (key, y) pairs, taken in order: each dot
    goes to the offset nearest the centre, right before left, that keeps SPACING from
    every dot placed before it."""
    placed, offsets = [], {}
    for key, y in heights:
        near = [(px, py) for px, py in placed if abs(py - y) < SPACING]
        candidates = [0.0]
        for px, py in near:
            reach = math.sqrt(SPACING**2 - (py - y) ** 2)
            candidates += [px - reach, px + reach]
        clear = [
            c
            for c in candidates
            if all(
                (c - px) ** 2 + (y - py) ** 2 >= SPACING**2 - 1e-6 for px, py in near
            )
        ]
        offsets[key] = min(clear, key=lambda c: (abs(c), -c))
        placed.append((offsets[key], y))
    return offsets


def frame(out, left, width, columns, axis, title):
    """Draw a panel's title, flush with its tick labels, and its spines, ticks and tick
    labels. Return the x of each column and the y scale."""
    lo, hi = axis[0], axis[-1]

    def x(i):
        return left + (i + 0.5) * width / len(columns)

    def y(value):
        return BOTTOM - (value - lo) / (hi - lo) * (BOTTOM - TOP)

    out.append(
        text(
            left - gutter(axis),
            TOP - 54,
            title,
            "ink",
            15,
            extra=' font-weight="600"',
        )
    )
    # Both spines are trimmed to their outer ticks.
    spine, base = left - OFFSET, BOTTOM + OFFSET
    marks = [f"M{spine} {y(lo):.1f}V{y(hi):.1f}"]
    for t in axis:
        marks.append(f"M{spine} {y(t):.1f}h-{TICK}")
        out.append(
            text(spine - TICK - 4, y(t), f"{t:.2f}×", "tick", anchor="end", extra=DY)
        )
    marks.append(f"M{x(0):.1f} {base}H{x(len(columns) - 1):.1f}")
    for i, name in enumerate(columns):
        marks.append(f"M{x(i):.1f} {base}v{TICK}")
        out.append(
            text(x(i), base + TICK + 14, name, "tick", anchor="middle", extra=DY)
        )
    out.append(
        f'<path d="{"".join(marks)}" class="spine" fill="none" stroke-width="1.25" '
        f'stroke-linecap="square"/>'
    )
    return x, y


def signed(value):
    """Seconds with a true minus sign, or a plus."""
    return f"{'−' if value < 0 else '+'}{abs(value):.2f}"


def seconds(values, digits=2):
    return ", ".join(f"{v:,.{digits}f}" for v in values) + " s"


def plot(sums, queries, london, instance, london_engine):
    sfs = sorted({sf for sf, _ in sums})
    missing = [
        f"SF{sf} {arm}"
        for sf in sfs
        for arm in (ON, CONTROL, CAMPAIGN)
        if (sf, arm) not in sums
    ] + [f"SF{sf} London" for sf in sfs if sf not in london]
    if missing:
        raise SystemExit(f"No data for {', '.join(missing)}")
    its = sorted({i for v in sums.values() for i in v})
    span = f"{its[1]}–{its[-1]}"
    names = [f"SF{sf}" for sf in sfs]

    # Left: each arm's best of iterations 2 on, over London's hot best.
    best = {key: min(later(v)) for key, v in sums.items()}
    ratio = {key: best[key] / london[key[0]] for key in best}
    # Right: each query's median with the cache on over its median in the control, and
    # per SF the seconds the median Q1–Q22 sum drops by and the queries below UNCHANGED.
    numbers = sorted({q for _, _, q in queries})
    medians = {key: statistics.median(later(v)) for key, v in queries.items()}
    per = {
        sf: {q: medians[sf, ON, q] / medians[sf, CONTROL, q] for q in numbers}
        for sf in sfs
    }
    middle = {key: statistics.median(later(v)) for key, v in sums.items()}
    change = {sf: middle[sf, ON] - middle[sf, CONTROL] for sf in sfs}
    faster = {sf: sum(r < UNCHANGED for r in per[sf].values()) for sf in sfs}

    title = f"Ablation: httpfs_external_file_cache on hot SF{sfs[0]}–SF{sfs[-1]}, {instance}"
    subtitle = (
        f"One change, {KNOB}: true; same-day pairs, {its[-1]} iterations; "
        f"iterations {span} only."
    )
    note = (
        "Per run: cache on's median Q1–Q22 sum minus the control's. Faster: below "
        f"{UNCHANGED:.2f}×; at or above it counts as unchanged."
    )
    desc = "; ".join(
        f"SF{sf}: best ÷ London "
        + ", ".join(f"{NAMES[a]} {ratio[sf, a]:.2f}×" for a in (CONTROL, ON, CAMPAIGN))
        + f"; per query from {min(per[sf].values()):.2f}× to "
        f"{max(per[sf].values()):.2f}×, {signed(change[sf])} s per run, "
        f"{faster[sf]} of {len(numbers)} faster"
        for sf in sfs
    )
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
    ]

    # One legend for both panels: fill and size tell the arms apart.
    left, row = MARGIN, 104
    for kind, words in (("dot", ON), ("circle", CONTROL), ("small", CAMPAIGN)):
        if kind == "dot":
            out.append(dot(left + 5, row, "hot", ring=False))
        elif kind == "circle":
            out.append(circle(left + 5, row, CIRCLE, "line-hot"))
        else:
            out.append(circle(left + 5, row, SMALL, "line-key"))
        out.append(text(left + 16, row, NAMES[words], "ink", extra=DY))
        left += 16 + CHAR * len(NAMES[words]) + 24

    axis = ticks(ratio.values(), around=(1,))
    first = MARGIN + gutter(axis)
    x, y = frame(
        out,
        first,
        LEFT_WIDTH,
        names,
        axis,
        f"Hot best ÷ London (iterations {span})",
    )
    area = first, TOP, first + LEFT_WIDTH, BOTTOM
    one = y(1)
    out.append(rule(first, first + LEFT_WIDTH, one))
    taken = [(first, one - 0.625, first + LEFT_WIDTH, one + 0.625)]
    lines = []
    words = f"1× = London {london_engine} hot best"
    spot = free([(first + 8, one + 14, "start")], words, taken, area)
    if spot is None:
        raise SystemExit("No room for the London line's label")
    out.append(text(*spot[:2], words, anchor=spot[2], extra=DY))
    taken.append(box(spot[0], spot[1], words, spot[2]))

    def tip(sf, arm):
        return (
            f"{NAMES[arm]}, SF{sf}: best of iterations {span} {best[sf, arm]:,.2f} s ÷ "
            f"London {london[sf]:,.2f} s = {ratio[sf, arm]:.2f}×; iterations {span}: "
            f"{seconds(later(sums[sf, arm]))}"
        )

    for i, sf in enumerate(sfs):
        cx, top, bottom = x(i), y(ratio[sf, CONTROL]), y(ratio[sf, ON])
        gx, gy = cx - CAMPAIGN_DODGE, y(ratio[sf, CAMPAIGN])
        # Each mark's box: its radius, stroke and 1px of room.
        for mx, my, r in (
            (cx, top, CIRCLE + 1.75),
            (cx, bottom, DOT + 1),
            (gx, gy, SMALL + 1.75),
        ):
            taken.append((mx - r, my - r, mx + r, my + r))
        # The line joins the two marks' edges, so it never runs inside the hollow one.
        ends = top + CIRCLE + 0.75, bottom - DOT
        if ends[0] < ends[1]:
            lines.append(((cx, ends[0]), (cx, ends[1])))
            words = (
                f"SF{sf}: control {ratio[sf, CONTROL]:.2f}× to cache on "
                f"{ratio[sf, ON]:.2f}× London"
            )
            out.append(
                f"<g><title>{escape(words)}</title>"
                f'<line x1="{cx:.1f}" y1="{ends[0]:.1f}" x2="{cx:.1f}" '
                f'y2="{ends[1]:.1f}" class="line-hot" stroke-width="1.5"/></g>'
            )
        out.append(
            f"<g><title>{escape(tip(sf, CAMPAIGN))}</title>{hit(gx, gy, 7)}"
            f"{circle(gx, gy, SMALL, 'line-key')}</g>"
        )
        for arm, cy in ((CONTROL, top), (ON, bottom)):
            mark = (
                circle(cx, cy, CIRCLE, "line-hot")
                if arm == CONTROL
                else dot(cx, cy, "hot", ring=False)
            )
            value = f"{ratio[sf, arm]:.2f}×"
            spots = [(cx + 10, cy, "start"), (cx + 8, cy - 13, "start")]
            spots += [(cx + 8, cy + 13, "start"), (cx - 10, cy, "end")]
            spot = free(spots, value, taken, area, lines)
            if spot is None:
                raise SystemExit(f"No clear spot for SF{sf} {arm}'s label")
            taken.append(box(spot[0], spot[1], value, spot[2]))
            out.append(
                f"<g><title>{escape(tip(sf, arm))}</title>{hit(cx, cy, 7)}{mark}"
                f"{text(spot[0], spot[1], value, 'ink', anchor=spot[2], extra=DY)}</g>"
            )

    # Right: a swarm of the queries' ratios per SF, sorted by value.
    axis = ticks([r for sf in sfs for r in per[sf].values()], around=(1,))
    second = first + LEFT_WIDTH + GAP + gutter(axis)
    width = WIDTH - MARGIN - second
    x, y = frame(
        out,
        second,
        width,
        names,
        axis,
        f"Per query: cache on ÷ control (medians of iterations {span})",
    )
    area = second, TOP, second + width, BOTTOM
    one = y(1)
    out.append(rule(second, second + width, one))
    taken = [(second, one - 0.625, second + width, one + 0.625)]
    lines = [((second, one), (second + width, one))]
    for i, sf in enumerate(sfs):
        head = [
            f"{signed(change[sf])} s per Q1–Q22 run",
            f"{faster[sf]} of {len(numbers)} queries faster",
        ]
        words = (
            f"SF{sf}: median Q1–Q22 sum {middle[sf, CONTROL]:,.2f} s in the control, "
            f"{middle[sf, ON]:,.2f} s with the cache on; {faster[sf]} of "
            f"{len(numbers)} queries below {UNCHANGED:.2f}×"
        )
        out.append(
            f"<g><title>{escape(words)}</title>"
            + "".join(
                text(x(i), TOP - 32 + 20 * k, line, anchor="middle", extra=DY)
                for k, line in enumerate(head)
            )
            + "</g>"
        )
    words = "1× = control"
    spot = free([(second + 8, one - 14, "start")], words, taken, area, lines)
    if spot is None:
        raise SystemExit("No room for the 1× line's label")
    out.append(text(*spot[:2], words, anchor=spot[2], extra=DY))
    taken.append(box(spot[0], spot[1], words, spot[2]))

    for i, sf in enumerate(sfs):
        order = sorted(numbers, key=lambda q: (per[sf][q], q))
        offsets = swarm([(q, y(per[sf][q])) for q in order])
        spots_of = {}
        for q in order:
            cx, cy = x(i) + offsets[q], y(per[sf][q])
            taken.append(
                (cx - SWARM - 1, cy - SWARM - 1, cx + SWARM + 1, cy + SWARM + 1)
            )
            spots_of[q] = cx, cy
        named = {order[0], order[-1]} | {q for q in order if per[sf][q] >= UNCHANGED}
        labels = {}
        for q in sorted(named, key=lambda q: -per[sf][q]):
            cx, cy = spots_of[q]
            # The colon keeps "Q1 1.00×" from reading as "Q11.00×".
            value = f"Q{q}: {per[sf][q]:.2f}×"
            # Beside the dot first, then nudged 4px off a nearby reference line, then
            # on a diagonal.
            spots = [(cx + 8, cy + d, "start") for d in (0, 4, -4)]
            spots += [(cx - 8, cy + d, "end") for d in (0, 4, -4)]
            spots += [(cx + 6, cy - 13, "start"), (cx - 6, cy - 13, "end")]
            spots += [(cx + 6, cy + 13, "start"), (cx - 6, cy + 13, "end")]
            spot = free(spots, value, taken, area, lines)
            if spot is None:
                raise SystemExit(f"No clear spot for SF{sf} Q{q}'s label")
            taken.append(box(spot[0], spot[1], value, spot[2]))
            labels[q] = text(spot[0], spot[1], value, "ink", anchor=spot[2], extra=DY)
        for q in order:
            cx, cy = spots_of[q]
            on, control = queries[sf, ON, q], queries[sf, CONTROL, q]
            words = (
                f"SF{sf} Q{q}: cache on median {medians[sf, ON, q]:,.3f} s ÷ control "
                f"median {medians[sf, CONTROL, q]:,.3f} s = {per[sf][q]:.2f}×; "
                f"iterations {span}, cache on {seconds(later(on), 3)}, control "
                f"{seconds(later(control), 3)}"
            )
            out.append(
                f"<g><title>{escape(words)}</title>{hit(cx, cy, SPACING / 2)}"
                f"{disc(cx, cy)}{labels.get(q, '')}</g>"
            )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data",
        type=Path,
        default=DATA,
        help="directory holding the ablation's iteration-sums.csv and per-query.csv",
    )
    parser.add_argument(
        "--london-dir",
        type=Path,
        default=LONDON,
        help="London snapshot holding summary.csv and manifest.json",
    )
    parser.add_argument("--output", type=Path, help="default: <data>/ablation.svg")
    args = parser.parse_args()
    sums = read(
        args.data / "iteration-sums.csv",
        lambda row: (int(row["sf"]), row["arm"]),
        "sum_s",
    )
    queries = read(
        args.data / "per-query.csv",
        lambda row: (int(row["sf"]), row["arm"], int(row["query"])),
        "seconds",
    )
    with (args.london_dir / "summary.csv").open() as stream:
        london = {
            int(row["scale_factor"]): float(row["hot_sum_s"])
            for row in csv.DictReader(stream)
            if row["hot_sum_s"]
        }
    manifest = json.loads((ROOT / "manifest.json").read_text())
    engine = json.loads((args.london_dir / "manifest.json").read_text())
    output = args.output or args.data / "ablation.svg"
    output.write_text(
        plot(
            sums,
            queries,
            london,
            manifest["machine"]["instance_type"],
            engine["engine_commit"][:8],
        )
    )
    print(f"{output}: {len(sums)} cells, {len(queries)} query series")


if __name__ == "__main__":
    main()
