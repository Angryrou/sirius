#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Plot the footer-cache update of the file-cache ablation as a two-panel SVG.

    python3 bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba/scripts/plot_footer_cache.py

Reads iteration-sums.csv and small-files.csv in results/ablation-file-cache/footer_cache
and writes footer-cache.svg there. Names and marks are ablation.svg's: the control is a
hollow circle and cache on a dot, both in the hot colour; the footer cache is a green dot.
Left: each setup's best hot Q1-Q22 sum (iterations 2-5 of both rounds) over London's hot
best, as in ablation.svg. Right: the object GETs of the first EXPLAIN over 1,000 small
files. The palette and helpers are shared with plot_sf_results.py. Standard library only;
the SVG is static and follows the viewer's colour scheme.
"""
import csv
from pathlib import Path
from xml.sax.saxutils import escape

from plot_sf_results import DY, FONT, LONDON, MARGIN, OFFSET, ROLES, TICK, text

DATA = Path(__file__).resolve().parents[1] / "results/ablation-file-cache/footer_cache"
SETUPS = {
    "control": "control, cache off",
    "cache-on": "cache on",
    "footer-cache": "footer cache (recommended)",
}
# The palette's green is the pinned profile's elsewhere; every cell here is hot.
COLOUR = {"control": "hot", "cache-on": "hot", "footer-cache": "pinned"}
SHIFT = {"control": 0, "cache-on": -11, "footer-cache": 11}
WIDTH, HEIGHT, TOP, BOTTOM = 1100, 440, 158, 380
USED = ("hot", "pinned", "key")


def read(name):
    with (DATA / name).open() as stream:
        return list(csv.DictReader(stream))


def mark(setup, x, y):
    if setup == "control":
        return (
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" class="line-hot" fill="none" '
            f'stroke-width="1.75"/>'
        )
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" class="fill-{COLOUR[setup]}"/>'


def main():
    sums = {}
    for row in read("iteration-sums.csv"):
        if int(row["iteration"]) > 1:
            key = int(row["sf"]), row["arm"]
            sums.setdefault(key, []).append(float(row["sum_s"]))
    with (LONDON / "summary.csv").open() as stream:
        london = {
            int(r["scale_factor"]): float(r["hot_sum_s"])
            for r in csv.DictReader(stream)
            if r["hot_sum_s"]
        }
    sfs = sorted({sf for sf, _ in sums})
    keep = [r for r in ROLES if "-" not in r[0] or r[0].split("-", 1)[1] in USED]
    css = ["".join(f".{r[0]}{{{r[1]}:{r[2 + m]}}}" for r in keep) for m in (0, 1)]
    title = "Ablation update: footer cache on hot SF100–SF1000, g7e.8xlarge"
    head = ' font-weight="600"'
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title" '
        f'font-family="{FONT}">',
        f'<title id="title">{escape(title)}</title>',
        f"<style>{css[0]}@media (prefers-color-scheme: dark){{{css[1]}}}</style>",
        f'<rect class="surface" width="{WIDTH}" height="{HEIGHT}" rx="6"/>',
        text(MARGIN, 32, title, "ink", 19, extra=head),
    ]
    left = MARGIN
    for setup in ("cache-on", "control", "footer-cache"):  # ablation.svg's order
        out.append(mark(setup, left + 6, 66))
        out.append(text(left + 18, 66, SETUPS[setup], "ink", extra=DY))
        left += 18 + 7.4 * len(SETUPS[setup]) + 28
    out.append(
        text(MARGIN, 108, "Hot best ÷ London (iterations 2–5)", "ink", 15, extra=head)
    )
    out.append(
        text(560, 108, "First EXPLAIN over 1,000 small files", "ink", 15, extra=head)
    )
    out.append(text(560, 130, "GET requests to S3, and data read", extra=DY))

    low, high, left, right = 0.95, 1.25, 80, 490
    y = lambda v: BOTTOM - (v - low) / (high - low) * (BOTTOM - TOP)  # noqa: E731
    marks = [f"M{left - OFFSET} {y(low):.1f}V{y(high):.1f}"]
    for i in range(7):
        v = low + 0.05 * i
        marks.append(f"M{left - OFFSET} {y(v):.1f}h-{TICK}")
        out.append(text(left - 18, y(v), f"{v:.2f}×", "tick", anchor="end", extra=DY))
    out.append(
        f'<line x1="{left}" y1="{y(1):.1f}" x2="{right}" y2="{y(1):.1f}" '
        f'class="line-key" stroke-width="1.5"/>'
    )
    out.append(
        text(right, y(1) + 16, "1× = London 26b5caba hot best", anchor="end", extra=DY)
    )
    xs = [left + (right - left) * (i + 0.5) / len(sfs) for i in range(len(sfs))]
    marks.append(f"M{xs[0]:.1f} {BOTTOM + OFFSET}H{xs[-1]:.1f}")
    for x, sf in zip(xs, sfs):
        marks.append(f"M{x:.1f} {BOTTOM + OFFSET}v{TICK}")
        out.append(text(x, BOTTOM + 28, f"SF{sf}", "tick", anchor="middle", extra=DY))
        for setup, side in SHIFT.items():
            seconds = min(sums[sf, setup])
            ratio = seconds / london[sf]
            tip = f"SF{sf}, {SETUPS[setup]}: {seconds:.2f} s, London {london[sf]:.2f} s"
            out.append(
                f"<g><title>{escape(tip)}</title>"
                f"{mark(setup, x + side, y(ratio))}</g>"
            )
            where = (x + side - 11, "end") if side < 0 else (x + side + 11, "start")
            out.append(
                text(
                    where[0],
                    y(ratio) - (0 if setup == "control" else 9),
                    f"{ratio:.2f}×",
                    "ink",
                    anchor=where[1],
                    extra=DY,
                )
            )

    left, right, peak = 770, WIDTH - 90, 2001
    rows = {
        r["setup"]: r for r in read("small-files.csv") if r["step"] == "first EXPLAIN"
    }
    for i, (setup, name) in enumerate(SETUPS.items()):
        top, x = TOP + 8 + i * 74, left
        out.append(text(left - 14, top + 14, name, "ink", anchor="end", extra=DY))
        for kind, words in (
            ("footer_probe", "footer reads"),
            ("whole_object", "whole-file reads"),
        ):
            count = int(rows[setup][kind])
            if not count:
                continue
            size = count / peak * (right - left)
            # The whole-file reads are the extra cost, so only they stand out.
            paint = (
                f'class="fill-{COLOUR[setup]}"'
                if kind == "whole_object"
                else 'class="fill-key"'
            )
            out.append(
                f"<g><title>{escape(name)}: {count:,} {words}</title>"
                f'<rect x="{x:.1f}" y="{top}" width="{size:.1f}" height="28" {paint}/></g>'
            )
            out.append(text(x + 2, top + 44, f"{count:,} {words}", "tick", extra=DY))
            x += size + 2
        out.append(
            text(
                x + 8, top + 14, f"{float(rows[setup]['mb']):,.0f} MB", "ink", extra=DY
            )
        )
    out.append(
        f'<path d="{"".join(marks)}" class="spine" fill="none" stroke-width="1.25"/>'
    )
    (DATA / "footer-cache.svg").write_text("\n".join(out + ["</svg>"]) + "\n")


if __name__ == "__main__":
    main()
