#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Plot the cold variance runs as an SVG: every Q1–Q22 sum, and the S3 read speed.

    python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/plot_variance.py \
      [--data DIR] [--output FILE]

DIR defaults to results/variance-20261222, and the SVG goes there as variance.svg. The
first two panels hold SF1000 and SF3000, one slot per cold iteration, each on its own
linear axis of seconds from 0. The third holds the median one-second network read speed of
each iteration, with the speed S3 delivered without the engine as a reference line. The
20261222 campaign is a dot per iteration joined by a line, 20261221 a hollow circle and
London a hollow diamond, set to either side of the slot. Every mark has a <title> with its
value. The palette and drawing helpers are shared with plot_sf_results.py. Standard library
only; the SVG is static and follows the viewer's light or dark colour scheme.
"""
import argparse
import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

from plot_sf_results import (
    CHAR,
    DIAMOND,
    DY,
    FONT,
    MARGIN,
    OFFSET,
    ROLES,
    SOLID,
    THIN,
    TICK,
    diamond,
    dot,
    polyline,
    text,
)

STUDY = Path(__file__).resolve().parents[1]
DATA = STUDY / "results/variance-20261222"
MAIN, BEFORE, LONDON = "20261222", "20261221", "london-20261216"
SLOTS, DODGE, CIRCLE = 5, 11.5, 4.5
WIDTH, HEIGHT, TOP, BOTTOM, GAP = 1100, 524, 160, 440, 34
USED = ("cold", "key")
ROLES_USED = [r for r in ROLES if "-" not in r[0] or r[0].split("-", 1)[1] in USED]


def css(mode):
    return "".join(f".{r[0]}{{{r[1]}:{r[2 + mode]}}}" for r in ROLES_USED)


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def ticks(top):
    step = next(s for s in (10, 20, 25, 50, 100, 200, 500) if top <= 6 * s)
    return [step * i for i in range(int(-(-top // step)) + 1)]


def tip(shape, words):
    return f"<g><title>{escape(words)}</title>{shape}</g>"


def circle(x, y, cls):
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{CIRCLE}" class="{cls}" fill="none" '
        f'stroke-width="1.5"/>'
    )


def mark(campaign, x, y):
    if campaign == MAIN:
        return dot(x, y, "cold")
    if campaign == BEFORE:
        return circle(x + DODGE, y, "line-cold")
    return diamond(x - DODGE, y, "line-cold")


def legend(names):
    out, left, y = [], MARGIN, 100
    for campaign, name in names.items():
        if campaign == MAIN:
            out.append(polyline([(left, y), (left + 30, y)], "cold", SOLID))
            out.append(dot(left + 15, y, "cold", ring=False))
            start = left + 38
        elif campaign == BEFORE:
            out.append(circle(left + CIRCLE + 1, y, "line-cold"))
            start = left + 2 * CIRCLE + 10
        else:
            out.append(diamond(left + DIAMOND, y, "line-cold"))
            start = left + 2 * DIAMOND + 8
        out.append(text(start, y, name, extra=DY))
        left = start + CHAR * len(name) + 24
    return out


def plot(sums, speeds, ceiling, instance):
    names = {
        MAIN: f"6b81163, {MAIN} ({SLOTS} iterations)",
        BEFORE: f"6b81163, {BEFORE}",
        LONDON: "London 13470d33",
    }
    # (heading, [(series label, {campaign: {iteration: value}})], unit, reference line)
    panels = [
        (f"SF{sf} cold, Q1–Q22 sum (s)", [("", sums[sf])], "s", None) for sf in sums
    ]
    panels.append(
        (
            "Network read speed (Gbit/s)",
            [(f"SF{sf}", speeds[sf]) for sf in speeds],
            "Gbit/s",
            ceiling,
        )
    )
    axes = [
        ticks(
            max([ref or 0] + [v for _, s in ss for c in s.values() for v in c.values()])
        )
        for _, ss, _, ref in panels
    ]
    gutters = [
        round(OFFSET + TICK + 4 + CHAR * max(len(str(t)) for t in a)) for a in axes
    ]
    width = (WIDTH - 2 * MARGIN - sum(gutters) - GAP * (len(panels) - 1)) / len(panels)
    pad = DODGE + DIAMOND + 5

    title = f"TPC-H cold runs repeated {SLOTS} times, {instance}"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc" '
        f'font-family="{FONT}">',
        f'<title id="title">{escape(title)}</title>',
        "",  # the description, once every value is known
        f"<style>{css(0)}@media (prefers-color-scheme: dark){{{css(1)}}}</style>",
        f'<rect class="surface" width="{WIDTH}" height="{HEIGHT}" rx="6"/>',
        text(MARGIN, 32, title, "ink", 19, extra=' font-weight="600"'),
        text(
            MARGIN,
            56,
            "6b81163 ran the same configs on the same data both days. Read speed is the "
            "median one-second network rate while queries ran.",
        ),
    ]
    out += legend(names)
    told, left = [], MARGIN
    for (heading, series, unit, reference), axis, gutter in zip(panels, axes, gutters):
        out.append(text(left, TOP - 24, heading, "ink", 15, extra=' font-weight="600"'))
        left += gutter
        step = (width - 2 * pad) / (SLOTS - 1)

        def x(i, left=left):
            return left + pad + (i - 1) * step

        def y(value, top=axis[-1]):
            return BOTTOM - value / top * (BOTTOM - TOP)

        spine, base = left - OFFSET, BOTTOM + OFFSET
        marks = [f"M{spine:.1f} {y(0):.1f}V{y(axis[-1]):.1f}"]
        for t in axis:
            marks.append(f"M{spine:.1f} {y(t):.1f}h-{TICK}")
            out.append(
                text(spine - TICK - 4, y(t), str(t), "tick", anchor="end", extra=DY)
            )
        marks.append(f"M{x(1):.1f} {base}H{x(SLOTS):.1f}")
        for i in range(1, SLOTS + 1):
            marks.append(f"M{x(i):.1f} {base}v{TICK}")
            out.append(
                text(x(i), base + TICK + 14, str(i), "tick", anchor="middle", extra=DY)
            )
        out.append(
            f'<path d="{"".join(marks)}" class="spine" fill="none" stroke-width="1.25" '
            f'stroke-linecap="square"/>'
        )
        if reference:
            out.append(
                polyline(
                    [(left, y(reference)), (left + width, y(reference))], "key", THIN
                )
            )
            out.append(
                text(
                    left + 4,
                    y(reference) - 12,
                    f"S3 read without the engine: {reference:.0f}",
                    extra=DY,
                )
            )
        for name, campaigns in series:
            main = sorted(campaigns[MAIN].items())
            out.append(polyline([(x(i), y(v)) for i, v in main], "cold", SOLID))
            for campaign, its in campaigns.items():
                for i, v in sorted(its.items()):
                    words = f"{names[campaign]}, {name or heading.split(',')[0]}"
                    words += f", iteration {i}: {v:.1f} {unit}"
                    told.append(words)
                    out.append(tip(mark(campaign, x(i), y(v)), words))
            if name:
                before = sorted(campaigns.get(BEFORE, {}).items())
                if len(before) > 1:  # far from its own line, so name it
                    i, v = before[-1]
                    words = f"{name} on {BEFORE}"
                    out.append(text(x(i) + DODGE + 10, y(v) + 7, words, extra=DY))
                i, v = main[-1]
                highest = v == max(c[MAIN][i] for _, c in series)
                out.append(
                    text(
                        x(i) + 5,
                        y(v) + (-16 if highest else 20),
                        name,
                        "ink",
                        anchor="end",
                        extra=DY,
                    )
                )
        left += width + GAP
    out[2] = f'<desc id="desc">{escape("; ".join(told))}.</desc>'
    out.append(
        text(
            WIDTH / 2,
            BOTTOM + OFFSET + TICK + 42,
            "Cold iteration, in the order they ran",
            "tick",
            anchor="middle",
            extra=DY,
        )
    )
    return "\n".join(out + ["</svg>"]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    sums, speeds = {}, {}
    for row in rows(args.data / "iteration-sums.csv"):
        cell = sums.setdefault(int(row["scale_factor"]), {})
        cell.setdefault(row["campaign"], {})[int(row["iteration"])] = float(
            row["sum_s"]
        )
    for row in rows(args.data / "iterations.csv"):
        cell = speeds.setdefault(int(row["scale_factor"]), {})
        cell.setdefault(row["campaign"], {})[int(row["iteration"])] = float(
            row["median_gbit_s"]
        )
    raw = json.loads((args.data / "raw-s3-read.json").read_text())
    ceiling = max(run["median_gbit_s"] for run in raw["runs"])
    instance = json.loads((STUDY.parent / "manifest.json").read_text())["machine"]
    instance = instance["instance_type"] if isinstance(instance, dict) else instance
    output = args.output or args.data / "variance.svg"
    output.write_text(plot(sums, speeds, ceiling, instance))
    print(output)


if __name__ == "__main__":
    main()
