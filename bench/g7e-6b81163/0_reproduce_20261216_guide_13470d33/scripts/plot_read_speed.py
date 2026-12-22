#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Plot the S3 read speed of every second, and the scan time of every query, as SVGs.

    python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/plot_read_speed.py \
      [--data DIR]

DIR defaults to results/variance-20261222. For each scale factor this writes two files there:
- sf<SF>-read-speed.svg, from read-speed.csv: one panel per cold run, one coloured band per
  query and one column per second. The process start-up between queries is cut out.
- sf<SF>-scan-time.svg, from query-phases.csv: two bars per query, 512 against 4,096 S3
  connections. The whole bar is the total time and the solid part is scan time.
Standard library only; the SVGs are static, follow the viewer's light or dark colour scheme,
and show each value on hover.
"""
import argparse
import csv
from pathlib import Path
from xml.sax.saxutils import escape

from plot_sf_results import DY, FONT, text

DATA = Path(__file__).resolve().parents[1] / "results/variance-20261222"
# (light, dark). Eight hues repeat over the 22 queries, so each band also has its number.
HUES = [
    ("#257de0", "#338ced"),
    ("#f47230", "#e76624"),
    ("#00b894", "#00a888"),
    ("#f2a600", "#d28e05"),
    ("#ee7fac", "#e24d8b"),
    ("#008a17", "#0aac23"),
    ("#6a4ce2", "#9887ef"),
    ("#ec4647", "#eb6263"),
]
WIDTH, LEFT, RIGHT = 1100, 58, 20
BOLD = ' font-weight="600"'


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def css(mode):
    ink, muted, axis, surface = (
        ("#191919", "#666666", "#262626", "#ffffff"),
        ("#efefef", "#9c9c9c", "#d0d0d0", "#191919"),
    )[mode]
    fills = "".join(f".h{i}{{fill:{hue[mode]}}}" for i, hue in enumerate(HUES))
    return (
        f".surface{{fill:{surface}}}.ink{{fill:{ink}}}.muted{{fill:{muted}}}"
        f".axis{{stroke:{axis};fill:none}}{fills}"
    )


def page(height, title, notes, body):
    head = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(title)}" '
        f'font-family="{FONT}">',
        f"<style>{css(0)}@media (prefers-color-scheme: dark){{{css(1)}}}</style>",
        f'<rect class="surface" width="{WIDTH}" height="{height}"/>',
        text(20, 32, title, "ink", 19, extra=BOLD),
    ]
    head += [text(20, 56 + 20 * i, note) for i, note in enumerate(notes)]
    return "\n".join(head + body + ["</svg>"]) + "\n"


def rect(x, y, width, height, hue, opacity, tip):
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" '
        f'class="h{hue}" fill-opacity="{opacity}"><title>{escape(tip)}</title></rect>'
    )


def y_axis(ticks, y, x):
    out = [f'<path d="M{x} {y(ticks[0]):.1f}V{y(ticks[-1]):.1f}" class="axis"/>']
    for t in ticks:
        out.append(f'<path d="M{x} {y(t):.1f}h-5" class="axis"/>')
        out.append(text(x - 9, y(t), str(t), anchor="end", extra=DY))
    return out


def name(connections, published):
    return f"{connections:,} connections" + (" (published)" if published else "")


def read_speed(sf, seconds, phases):
    """One panel per run, in the order given, all on the longest run's time axis."""
    top, high, gap = 132, 118, 80
    runs = {}
    for r in phases:
        run = int(r["connections_allowed"]), int(r["round"])
        runs.setdefault(run, {})[int(r["query"])] = float(r["total_s"])
    published = 512 if sf == 1000 else 4096
    order = sorted(runs, key=lambda run: (run[0] != published, run))
    scale = (WIDTH - LEFT - RIGHT) / max(sum(q.values()) for q in runs.values())
    longest = (WIDTH - LEFT - RIGHT) / scale
    step = next(s for s in (10, 20, 50, 100) if longest / s <= 12)
    out = [text(20, top - 24, "Network read speed (Gbit/s)")]
    for k, run in enumerate(order):
        y0 = top + k * (high + gap) + 26
        base = y0 + high

        def y(value, base=base):
            return base - min(value, 105) / 105 * high

        heading = name(run[0], run[0] == published)
        if sum(r[0] == run[0] for r in runs) > 1:
            heading += f", round {run[1]}"
        heading += f": {sum(runs[run].values()):.1f} s"
        out.append(text(20, y0 - 26, heading, "ink", 15, extra=BOLD))
        start = 0.0
        for q in sorted(runs[run]):
            x, total, hue = LEFT + start * scale, runs[run][q], (q - 1) % len(HUES)
            width = max(total * scale - 1, 1)
            out.append(rect(x, y0, width, high, hue, 0.13, f"Q{q}: {total:.1f} s"))
            for r in seconds:
                if (int(r["connections_allowed"]), int(r["round"])) != run:
                    continue
                if int(r["query"]) != q or float(r["gbit_s"]) < 0.5:
                    continue
                a, b = float(r["from_s"]), min(float(r["to_s"]), width / scale)
                speed = float(r["gbit_s"])
                if b > a:
                    tip = f"Q{q}, second {a:.0f}: {speed:.0f} Gbit/s"
                    left, wide = x + a * scale, (b - a) * scale + 0.15
                    out.append(rect(left, y(speed), wide, base - y(speed), hue, 1, tip))
            out.append(text(x + width / 2, y0 - 5, str(q), "ink", 13, "middle"))
            start += total
        out += y_axis((0, 50, 100), y, LEFT - 8)
        out.append(
            f'<path d="M{LEFT} {base + 5}H{WIDTH - RIGHT}" class="axis"/>',
        )
        for t in range(0, int(longest) + 1, step):
            x = LEFT + t * scale
            out.append(f'<path d="M{x:.1f} {base + 5}v5" class="axis"/>')
            out.append(text(x, base + 24, str(t), size=13, anchor="middle"))
    height = top + len(order) * (high + gap) + 4
    out.append(text(WIDTH / 2, height - 10, "Seconds", anchor="middle"))
    notes = (
        "Each coloured band is one query, numbered above it. Each column is the average "
        "speed over one second.",
        "The x axis is time since the run started, with the process start-up between "
        "queries cut out.",
    )
    title = f"S3 read speed, second by second: SF{sf} cold, Q1–Q22"
    return page(height, title, notes, out)


def scan_time(sf, phases):
    """One panel per round, with a 512- and a 4,096-connection bar for every query."""
    top, high, gap, bar = 178, 190, 76, 17
    rounds = sorted({int(r["round"]) for r in phases})
    limits = (512, 4096)
    cells = {
        (int(r["round"]), int(r["connections_allowed"]), int(r["query"])): (
            float(r["total_s"]),
            float(r["scan_s"]),
        )
        for r in phases
    }
    tallest = max(total for total, _ in cells.values())
    step = next(s for s in (2, 5, 10, 20) if tallest / s <= 6)
    ticks = [step * i for i in range(int(-(-tallest // step)) + 1)]
    group = (WIDTH - LEFT - RIGHT) / 22
    out, x = [text(20, top - 46, "Seconds")], 20
    for i, limit in enumerate(limits):
        for opacity, word in ((1, "scan"), (0.32, "total")):
            words = f"{limit:,} connections, {word}"
            out.append(rect(x, 77, 14, 14, i, opacity, words))
            out.append(text(x + 20, 89, words))
            x += 38 + 7.3 * len(words)
    for k, rnd in enumerate(rounds):
        base = top + k * (high + gap) + high

        def y(value, base=base):
            return base - value / ticks[-1] * high

        sums = ", ".join(
            f"{limit:,} connections "
            f"{sum(cells[rnd, limit, q][0] for q in range(1, 23)):.1f} s"
            for limit in limits
        )
        heading = f"Round {rnd}: {sums}" if len(rounds) > 1 else sums
        out.append(text(20, base - high - 16, heading, "ink", 15, extra=BOLD))
        out += y_axis(ticks, y, LEFT - 6)
        out.append(
            f'<path d="M{LEFT} {base + 0.5}H{WIDTH - RIGHT}" class="axis"/>',
        )
        for q in range(1, 23):
            middle = LEFT + (q - 0.5) * group
            out.append(text(middle, base + 20, f"Q{q}", size=13, anchor="middle"))
            for i, limit in enumerate(limits):
                total, scan = cells[rnd, limit, q]
                tip = f"Q{q}, {limit:,} connections: {total:.1f} s, {scan:.1f} s scan"
                left = middle - bar - 1 + i * (bar + 2)
                for value, opacity in ((total, 0.32), (scan, 1)):
                    out.append(
                        rect(left, y(value), bar, base - y(value), i, opacity, tip)
                    )
    notes = (
        "The whole bar is the query's total time. The solid part is scan time: at least "
        "one table scan was running, including its wait for S3.",
    )
    title = f"SF{sf} cold: total and scan time per query"
    return page(top + len(rounds) * (high + gap) - 36, title, notes, out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--data", type=Path, default=DATA)
    args = parser.parse_args()
    seconds = rows(args.data / "read-speed.csv")
    phases = rows(args.data / "query-phases.csv")
    for sf in sorted({int(r["scale_factor"]) for r in phases}):
        mine = [
            [r for r in x if int(r["scale_factor"]) == sf] for x in (seconds, phases)
        ]
        for suffix, svg in (
            ("read-speed", read_speed(sf, *mine)),
            ("scan-time", scan_time(sf, mine[1])),
        ):
            output = args.data / f"sf{sf}-{suffix}.svg"
            output.write_text(svg)
            print(output)


if __name__ == "__main__":
    main()
