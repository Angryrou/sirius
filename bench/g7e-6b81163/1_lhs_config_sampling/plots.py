# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""The figures of a cell, as static SVGs in the style of study 0.

latency()    every query under two configurations, and how far the samples spread
breakdown()  where the Q1-Q22 time goes in each configuration
effects()    what each sampled value does
sessions()   what per-query SQL adds to each session configuration (LHS v3)
They follow the viewer's light or dark colour scheme and show values on hover.
"""
from pathlib import Path
import sys
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "0_reproduce_20261216_guide_13470d33/scripts"))
from plot_sf_results import DY, FONT, ROLES, text  # noqa: E402

WIDTH, MARGIN = 1100, 20
BOLD = ' font-weight="600"'
# Phase, (light, dark), ink on the fill. The first four categorical slots, in order.
PHASES = [
    ("planning and setup", ("#257de0", "#338ced"), "#ffffff"),
    ("scans running", ("#f47230", "#e76624"), "#ffffff"),
    ("other tasks only", ("#00b894", "#00a888"), "#ffffff"),
    ("no task running", ("#f2a600", "#d28e05"), "#0b0b0b"),
]
STEPS = (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000)


def page(height, title, notes, body):
    keep = [r for r in ROLES if "-" not in r[0] or r[0][5:] in ("cold", "hot", "key")]
    css = ["".join(f".{r[0]}{{{r[1]}:{r[2 + m]}}}" for r in keep) for m in (0, 1)]
    for m in (0, 1):
        css[m] += "".join(f".p{i}{{fill:{p[1][m]}}}" for i, p in enumerate(PHASES))
    head = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img" aria-labelledby="title" '
        f'font-family="{FONT}">',
        f'<title id="title">{escape(title)}</title>',
        f"<style>{css[0]}@media (prefers-color-scheme: dark){{{css[1]}}}</style>",
        f'<rect class="surface" width="{WIDTH}" height="{height}" rx="6"/>',
        text(MARGIN, 32, title, "ink", 19, extra=BOLD),
    ]
    head += [text(MARGIN, 56 + 20 * i, note) for i, note in enumerate(notes)]
    return "\n".join([*head, *body, "</svg>"]) + "\n"


def step_for(span, most):
    return next(s for s in STEPS if span / s <= most)


def bar(x, y, width, height, cls, tip):
    """A bar from a baseline at x: square there, rounded at its end."""
    r = min(3, width / 2)
    return (
        f'<path d="M{x:.1f} {y:.1f}h{width - r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}'
        f"v{height - 2 * r:.1f}q0 {r:.1f} {-r:.1f} {r:.1f}h{r - width:.1f}z"
        f'" class="{cls}"><title>{escape(tip)}</title></path>'
    )


def dot(x, y, radius, cls, tip, extra=""):
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" class="{cls}"{extra}>'
        f"<title>{escape(tip)}</title></circle>"
    )


def axis(x, low, high, y, step, sign=False):
    """A horizontal axis with outward ticks and numbers."""
    marks, out = [f"M{x(low):.1f} {y}H{x(high):.1f}"], []
    tick = low
    while tick <= high + 1e-9:
        marks.append(f"M{x(tick):.1f} {y}v6")
        label = (f"{tick:+,}" if sign and tick else f"{tick:,}").replace("-", "−")
        out.append(text(x(tick), y + 20, label, "tick", anchor="middle", extra=DY))
        tick += step
    path = f'<path d="{"".join(marks)}" class="spine" fill="none" stroke-width="1.25"/>'
    return [path, *out]


def latency(title, notes, rows, names, spread):
    """rows: query -> (seconds under the first configuration, under the second).
    spread: (query or "sum") -> [(run, change in percent)] of the sampled configurations.
    """
    top, step = 152 + 20 * len(notes), 26
    bottom = top + step * (len(rows) + 1)
    peak = max(max(pair) for pair in rows.values())
    tick = step_for(peak, 6)
    left, right = 52, 430
    x = lambda v: left + v / (tick * -(-peak // tick)) * (right - left)  # noqa: E731
    y0 = 128 + 20 * (len(notes) - 1)
    body = [text(MARGIN, y0 - 24, "Seconds", "ink", 15, extra=BOLD)]
    for at, cls, name in ((MARGIN, "fill-key", names[0]), (150, "fill-cold", names[1])):
        body.append(
            f'<rect x="{at}" y="{y0 - 5}" width="12" height="10" class="{cls}"/>'
        )
        body.append(text(at + 18, y0, name, "ink", extra=DY))
    totals = [sum(pair[i] for pair in rows.values()) for i in (0, 1)]
    columns = (506, 582, 652)
    heads = ("before", "after", "change")
    for cx, head in zip(columns, heads):
        body.append(text(cx, y0, head, anchor="end", extra=DY))

    changes = {"sum": 100 * (totals[1] / totals[0] - 1)}
    changes.update({q: 100 * (b / a - 1) for q, (a, b) in rows.items()})
    seen = [
        v for q in changes for v in [changes[q], *(c for _, c in spread.get(q, []))]
    ]
    # A few far samples would squeeze everything else, so they sit at the edge.
    reach = sorted(abs(v) for v in seen)[int(0.97 * (len(seen) - 1))]
    reach = max(reach, *(abs(v) for v in changes.values()))
    lowest = max(min(seen), -reach)
    unit = step_for(reach - lowest, 8)
    floor, limit = int(unit * (lowest // unit)), int(unit * -(-reach // unit))
    from_, to = 700, WIDTH - 28
    z = lambda v: from_ + (min(limit, max(floor, v)) - floor) / (
        limit - floor
    ) * (  # noqa: E731
        to - from_
    )
    body.append(
        text(from_ - 8, y0 - 24, "Change against published (%)", "ink", 15, extra=BOLD)
    )
    body.append(dot(from_ - 2, y0, 3.5, "fill-key", "sample", ' fill-opacity="0.45"'))
    body.append(text(from_ + 8, y0, "each sampled configuration", "ink", extra=DY))
    body.append(dot(from_ + 206, y0, 5, "fill-cold", names[1]))
    body.append(text(from_ + 217, y0, names[1], "ink", extra=DY))
    body.append(
        f'<line x1="{z(0):.1f}" y1="{top - 8}" x2="{z(0):.1f}" y2="{bottom - 4}" class="axis"/>'
    )
    for i, key in enumerate(["sum", *rows]):
        y = top + step * i + 8
        label = "Q1–Q22" if key == "sum" else f"Q{key}"
        a, b = totals if key == "sum" else rows[key]
        weight = BOLD if key == "sum" else ""
        if key == "sum":
            body.append(text(MARGIN, y, label, "ink", extra=DY + weight))
        else:
            body.append(text(left - 8, y, label, "ink", anchor="end", extra=DY))
            for dy, value, cls, name in (
                (-9, a, "fill-key", names[0]),
                (1, b, "fill-cold", names[1]),
            ):
                tip = f"{label}, {name}: {value:.2f} s"
                body.append(bar(left, y + dy, x(value) - left, 8, cls, tip))
        digits = 1 if totals[0] > 100 and max(a, b) >= 10 else 2
        for cx, value in zip(columns, (f"{a:.{digits}f}", f"{b:.{digits}f}")):
            body.append(text(cx, y, value, "ink", anchor="end", extra=DY + weight))
        shown = f"{round(changes[key]):+d}%".replace("-", "−").replace("+0%", "0%")
        body.append(text(columns[2], y, shown, "ink", anchor="end", extra=DY + weight))
        for run, change in spread.get(key, []):
            tip = f"{label}, {run}: {change:+.1f}%"
            body.append(dot(z(change), y, 3.5, "fill-key", tip, ' fill-opacity="0.45"'))
        tip = f"{label}, {names[1]}: {changes[key]:+.1f}%"
        body.append(dot(z(changes[key]), y, 5, "fill-cold ring", tip))
    body += axis(x, 0, tick * -(-peak // tick), bottom + 6, tick)
    body += axis(z, floor, limit, bottom + 6, unit, sign=True)
    return page(bottom + 50, title, notes, body)


def breakdown(title, notes, rows):
    """rows: [(name, [seconds of each phase])], drawn as one stacked bar each."""
    top, step, left, right = 96 + 20 * len(notes), 34, 330, WIDTH - 90
    peak = max(sum(parts) for _, parts in rows)
    tick = step_for(peak, 8)
    high = tick * -(-peak // tick)
    x = lambda v: v / high * (right - left)  # noqa: E731
    bottom = top + step * len(rows)
    body, at = [], MARGIN
    for i, (name, _, _) in enumerate(PHASES):
        y = 64 + 20 * len(notes)
        body.append(f'<rect x="{at}" y="{y - 6}" width="12" height="12" class="p{i}"/>')
        body.append(text(at + 18, y, name, "ink", extra=DY))
        at += 44 + 7.4 * len(name)
    for i, (name, parts) in enumerate(rows):
        y, start = top + step * i, left
        body.append(text(left - 12, y + 11, name, "ink", anchor="end", extra=DY))
        for n, seconds in enumerate(parts):
            wide = x(seconds)
            tip = f"{name}, {PHASES[n][0]}: {seconds:.1f} s"
            body.append(
                f'<rect x="{start:.1f}" y="{y}" width="{max(wide - 2, 0.5):.1f}" '
                f'height="22" class="p{n}"><title>{escape(tip)}</title></rect>'
            )
            label = f"{seconds:.1f}" if peak < 100 else f"{seconds:.0f}"
            if wide > 12 + 8 * len(label):
                body.append(
                    f'<text x="{start + 7:.1f}" y="{y + 11}" font-size="13" '
                    f'fill="{PHASES[n][2]}"{DY}>{label}</text>'
                )
            start += wide
        total = f"{sum(parts):,.1f} s" if peak < 1000 else f"{sum(parts):,.0f} s"
        body.append(text(start + 6, y + 11, total, "ink", extra=DY + BOLD))
    body += axis(lambda v: left + x(v), 0, high, bottom + 2, tick)
    return page(bottom + 44, title, notes, body)


def effects(title, notes, rows, heads):
    """rows: [(label, layer, (hot change, interval), (first-pass change, interval) or
    None)], in percent. heads: the titles of the two panels."""
    top, step = 130 + 20 * len(notes), 24
    bottom = top + step * len(rows)
    panels = ((352, 690), (742, WIDTH - 28))
    body = []
    y0 = 98 + 20 * (len(notes) - 1)
    layers = list(dict.fromkeys(layer for _, layer, _, _ in rows))
    names = {
        "session": ("fill-cold", "YAML setting"),
        "sql": ("fill-hot", "SQL setting"),
    }
    at = MARGIN
    for layer in layers:
        body.append(dot(at + 5, y0 + 24, 5, names[layer][0], names[layer][1]))
        body.append(text(at + 16, y0 + 24, names[layer][1], "ink", extra=DY))
        at += 118
    for n, ((left, right), head) in enumerate(zip(panels, heads)):
        shown = [row[2 + n] for row in rows if row[2 + n]]
        low = min(0, *(v - e for v, e in shown))
        high = max(0, *(v + e for v, e in shown))
        unit = step_for(high - low, 6)
        low, high = unit * int(low // unit), unit * int(-(-high // unit))
        x = lambda v: left + (v - low) / (high - low) * (right - left)  # noqa: E731
        body.append(text(left, y0, head, "ink", 15, extra=BOLD))
        body.append(text(left, y0 + 24, "left is faster", extra=DY))
        body.append(
            f'<line x1="{x(0):.1f}" y1="{top - 8}" x2="{x(0):.1f}" y2="{bottom - 4}" class="axis"/>'
        )
        for i, row in enumerate(rows):
            y = top + step * i + 8
            if n == 0:
                body.append(text(left - 14, y, row[0], "ink", anchor="end", extra=DY))
            if not row[2 + n]:
                continue
            value, error = row[2 + n]
            kind = names[row[1]][0][5:]
            tip = f"{row[0]}: {value:+.1f}% ± {error:.1f}"
            body.append(
                f'<line x1="{x(value - error):.1f}" y1="{y}" x2="{x(value + error):.1f}" '
                f'y2="{y}" class="line-{kind}" stroke-width="2"><title>{escape(tip)}</title></line>'
            )
            # A hollow dot: the interval includes no change.
            clear = abs(value) > error
            cls = f"fill-{kind}" if clear else f"surface line-{kind}"
            extra = "" if clear else ' stroke-width="2"'
            body.append(dot(x(value), y, 4.5 if clear else 4, cls, tip, extra))
        body += axis(x, low, high, bottom + 6, unit, sign=True)
    return page(bottom + 50, title, notes, body)


def cache(title, notes, points, published):
    """points: [(run, usable cache in GiB, block in MiB, hot seconds, GB read from S3
    again)]: the hot time against the size of the cache, one colour per block size."""
    top, bottom, left, right = 128 + 20 * (len(notes) - 1), 470, 76, WIDTH - 330
    sizes = sorted({p[1] for p in points})
    low, high = 10 * int(sizes[0] // 10 - 1), 10 * int(-(-sizes[-1] // 10))
    peak = max(p[3] for p in points)
    tick = step_for(peak, 7)
    roof = tick * -(-peak // tick)
    x = lambda v: left + (v - low) / (high - low) * (right - left)  # noqa: E731
    y = lambda v: bottom - v / roof * (bottom - top)  # noqa: E731
    body = [text(MARGIN, top - 22, "Hot Q1–Q22 time (s)", "ink", 15, extra=BOLD)]
    marks = [f"M{left - 8} {y(0):.1f}V{y(roof):.1f}"]
    for n in range(int(roof // tick) + 1):
        marks.append(f"M{left - 8} {y(n * tick):.1f}h-6")
        label = f"{n * tick:,.0f}"
        body.append(text(left - 19, y(n * tick), label, "tick", anchor="end", extra=DY))
    path = "".join(marks)
    body.append(f'<path d="{path}" class="spine" fill="none" stroke-width="1.25"/>')
    body += axis(x, low, high, bottom + 8, 10)
    body.append(
        text(
            (left + right) / 2,
            bottom + 52,
            "Host memory the cache may fill (GiB)",
            "ink",
            anchor="middle",
        )
    )
    blocks = sorted({p[2] for p in points})
    for i, block in enumerate(blocks):
        mine = [p for p in points if p[2] == block]
        for run, size, _, seconds, again in mine:
            tip = f"{run}: {seconds:.0f} s, {again:,.0f} GB read again"
            body.append(
                dot(x(size), y(seconds), 6, f"p{i} ring", tip, ' stroke-width="2"')
            )
        at = 24 * i + top + 40
        body.append(dot(right + 42, at, 6, f"p{i}", f"{block} MiB"))
        note = " (published)" if i == 0 else ""
        body.append(
            text(right + 56, at, f"{block} MiB host blocks{note}", "ink", extra=DY)
        )
    size, seconds = published
    body.append(
        f'<circle cx="{x(size):.1f}" cy="{y(seconds):.1f}" r="11" fill="none" class="line-key" stroke-width="1.5"/>'
    )
    body.append(text(x(size) + 18, y(seconds) - 14, "published", "ink", extra=DY))
    return page(bottom + 72, title, notes, body)


def groups(title, notes, heading, names, series, points, limit):
    """points: [(run, group, series, seconds or None if it hit the limit)]: one column of
    dots per group of configurations, one colour per series."""
    top, bottom, left, right = 128 + 20 * (len(notes) - 1), 440, 76, WIDTH - 300
    tick = step_for(limit, 7)
    roof = tick * -(-limit // tick)
    y = lambda v: bottom - v / roof * (bottom - top)  # noqa: E731
    wide = (right - left) / len(names)
    body = [text(MARGIN, top - 22, heading, "ink", 15, extra=BOLD)]
    marks = [f"M{left - 8} {y(0):.1f}V{y(roof):.1f}"]
    for n in range(int(roof // tick) + 1):
        marks.append(f"M{left - 8} {y(n * tick):.1f}h-6")
        label = f"{n * tick:,}"
        body.append(text(left - 19, y(n * tick), label, "tick", anchor="end", extra=DY))
    marks.append(f"M{left} {bottom + 8}H{right}")
    body.append(
        f'<path d="{"".join(marks)}" class="spine" fill="none" stroke-width="1.25"/>'
    )
    for i, name in enumerate(names):
        centre = left + wide * (i + 0.5)
        for n, line in enumerate(name.split("\n")):
            row = bottom + 30 + 19 * n
            body.append(text(centre, row, line, "ink", anchor="middle", extra=DY))
        mine = sorted(
            (p for p in points if p[1] == i), key=lambda p: (p[3] or limit, p[0])
        )
        for n, (run, _, which, seconds) in enumerate(mine):
            x = centre + (n - (len(mine) - 1) / 2) * 24
            if seconds is None:
                tip = f"{run}: stopped at {limit} s"
                body.append(
                    f'<path d="M{x - 7:.1f} {y(limit) + 6:.1f}h14l-7 -12z" '
                    f'class="p{which}"><title>{escape(tip)}</title></path>'
                )
            else:
                tip = f"{run}: {seconds:.0f} s"
                ring = ' stroke-width="2"'
                body.append(dot(x, y(seconds), 6, f"p{which} ring", tip, ring))
    for i, name in enumerate(series):
        body.append(dot(right + 32, top + 40 + 24 * i, 6, f"p{i}", name))
        body.append(text(right + 46, top + 40 + 24 * i, name, "ink", extra=DY))
    at = top + 40 + 24 * len(series)
    body.append(f'<path d="M{right + 25} {at + 6}h14l-7 -12z" class="fill-key"/>')
    body.append(
        text(right + 46, at, f"stopped at the {limit} s limit", "ink", extra=DY)
    )
    return page(
        bottom + 34 + 19 * max(n.count("\n") + 1 for n in names), title, notes, body
    )


def sessions(title, notes, groups, names):
    """groups: [(heading, [(session, (seconds with its own SQL, with the best single SQL,
    with the fastest SQL of every query), change of the real run in percent or None)])].
    The first session of a group is its reference."""
    top, step, left, right = 126 + 20 * len(notes), 26, 220, 760
    values = [
        100 * (v / rows[0][1][0] - 1)
        for _, rows in groups
        for _, seconds, _ in rows
        for v in seconds
    ]
    unit = step_for(max(values) - min(values), 8)
    low, high = (int(unit * f) for f in (min(values) // unit, -(-max(values) // unit)))
    x = lambda v: left + (v - low) / (high - low) * (right - left)  # noqa: E731
    columns, y0 = (850, 950, 1060), 84 + 20 * len(notes)
    body, at = [], MARGIN
    marks = (
        lambda cx, y, tip: dot(cx, y, 5, "fill-key ring", tip),
        lambda cx, y, tip: dot(
            cx, y, 7, "line-key", tip, ' fill="none" stroke-width="1.75"'
        ),
        lambda cx, y, tip: dot(cx, y, 5, "fill-cold ring", tip),
        lambda cx, y, tip: (
            f'<path d="M{cx:.1f} {y - 8:.1f}l8 8l-8 8l-8-8z" class="line-hot" fill="none" '
            f'stroke-width="2" stroke-linejoin="round"><title>{escape(tip)}</title></path>'
        ),
    )
    for mark, name in zip(marks, names):
        body += [
            mark(at + 8, y0 - 26, name),
            text(at + 22, y0 - 26, name, "ink", extra=DY),
        ]
        at += 48 + 7.0 * len(name)
    for cx, head in zip(columns, ("own SQL", "best single", "fastest")):
        body.append(text(cx, y0 + 12, f"{head}, s", anchor="end", extra=DY))
    y, lines = top, []
    for heading, rows in groups:
        body.append(text(MARGIN, y, heading, "ink", 15, extra=DY + BOLD))
        first = y
        for session, seconds, real in rows:
            y += step
            body.append(text(left - 14, y, session, "ink", anchor="end", extra=DY))
            for i, (cx, v) in enumerate(zip(columns, seconds)):
                change = 100 * (v / rows[0][1][0] - 1)
                tip = f"{heading}, {session}, {names[i]}: {v:,.1f} s, {change:+.1f}%"
                body.append(marks[i](x(change), y, tip))
                label = f"{v:,.1f}" if v < 1000 else f"{v:,.0f}"
                body.append(text(cx, y, label, "ink", anchor="end", extra=DY))
            if real is not None:
                tip = f"{heading}, {session}, {names[3]}: {real:+.1f}%"
                body.append(marks[3](x(real), y, tip))
        lines.append(
            f'<line x1="{x(0):.1f}" y1="{first + 12}" x2="{x(0):.1f}" y2="{y + 12}" class="axis"/>'
        )
        y += step + 10
    body += axis(x, low, high, y - 14, unit, sign=True)
    body.append(
        text(
            (left + right) / 2,
            y + 28,
            "Change against the v2 configuration (%)",
            "ink",
            anchor="middle",
        )
    )
    return page(y + 46, title, notes, [*lines, *body])
