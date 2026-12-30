# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Every cell of this study by its name, VERSION/SCALE/STEP, and where its files are.

lhs-v3/sf3000-hot/confirm reads samples/lhs-v3/sf3000-hot/confirm/ and its passes end up in
results/ktls-lhs-v3/sf3000-hot/confirm.csv. A new cell needs an entry in lhs_v2.py or
lhs_v3.py and nothing else.
"""
import lhs_v2
import lhs_v3
from settings import ROOT

CELLS = {**lhs_v2.CELLS, **lhs_v3.CELLS}


def samples(name):
    """The folder with the cell's configurations and the order they run in."""
    return ROOT / "samples" / name


def results(name):
    """The folder with the tables and figures of the cell's scale."""
    return (ROOT / f"results/ktls-{name}").parent
