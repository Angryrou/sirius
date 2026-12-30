# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Least squares with 95% intervals, for both analyses. Standard library only."""
import math

# Two-sided 95% points of Student's t for 1, 2, ... degrees of freedom.
T95 = (
    "12.71 4.30 3.18 2.78 2.57 2.45 2.36 2.31 2.26 2.23 "
    "2.20 2.18 2.16 2.14 2.13 2.12 2.11 2.10 2.09 2.09"
).split()


def inverse(matrix):
    n = len(matrix)
    rows = [list(r) + [float(i == j) for j in range(n)] for i, r in enumerate(matrix)]
    for i in range(n):
        pivot = max(range(i, n), key=lambda k: abs(rows[k][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        rows[i] = [v / rows[i][i] for v in rows[i]]
        for k in range(n):
            if k != i:
                rows[k] = [a - rows[k][i] * b for a, b in zip(rows[k], rows[i])]
    return [r[n:] for r in rows]


def t95(freedom):
    return float(T95[min(freedom, len(T95)) - 1])


def fit(runs, columns, y):
    """Each column's effect on y and its 95% interval, net of the others."""
    x = [[1.0] + [float(s[c] == v) for c, v in columns] for s in runs.values()]
    target = [y[run] for run in runs]
    n = len(x[0])
    cov = inverse([[sum(r[i] * r[j] for r in x) for j in range(n)] for i in range(n)])
    moment = [sum(r[i] * t for r, t in zip(x, target)) for i in range(n)]
    beta = [sum(a * b for a, b in zip(row, moment)) for row in cov]
    rest = [t - sum(a * b for a, b in zip(r, beta)) for r, t in zip(x, target)]
    freedom = len(x) - n
    variance = sum(e * e for e in rest) / freedom
    wide = t95(freedom)
    return [(beta[i], wide * math.sqrt(variance * cov[i][i])) for i in range(1, n)]
