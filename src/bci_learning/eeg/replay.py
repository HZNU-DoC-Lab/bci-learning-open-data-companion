"""Reconstruct the block order used *only* for development offline replay."""

import hashlib
from pathlib import Path

import numpy as np

from .cross_session import ORIGINAL_SEED, calculate

# Only six zero-based block positions per line. No identifiers, dates or data.
ORDER_SHA256 = "f848313313cd645639fcb6335d6a37f2800d59c0e92e3fd6751d706b6b06e6c0"
BLOCKS = (1, 2, 3, 10, 11, 12)


def schedule(dev, paths):
    """Index before chronology filtering. Skip neither pilot nor non-paired visits."""
    raw = (
        Path(__file__)
        .with_name("replay_order.txt")
        .read_bytes()
        .replace(b"\r\n", b"\n")
    )
    if hashlib.sha256(raw).hexdigest() != ORDER_SHA256:
        raise ValueError("Unexpected offline randomisation schedule")
    keys = [(p, s) for p in sorted(dev) for s in sorted(paths[p])]
    if len(dev) != 42 or len(keys) != 406:
        raise ValueError(
            "Expected the original development split and complete file counts"
        )
    result = {}
    for key, code in zip(keys, raw.decode("ascii").splitlines(), strict=True):
        if sorted(code) != list("012345"):
            raise ValueError("Invalid block permutation")
        result[key] = tuple(BLOCKS[int(i)] for i in code)
    return result


def replay_data(data, order):
    """Permute whole blocks, preserving the input trial order inside each block."""
    x, y, runs = data
    if sorted(order) != list(BLOCKS) or not set(runs).issubset(order):
        raise ValueError("Unexpected left/right runs")
    idx = np.concatenate([np.flatnonzero(runs == block) for block in order])
    return x[idx], y[idx], runs[idx]


def cells_for(person, records, orders=None):
    return replay_draw(person, records, orders)[0]


def replay_draw(person, records, orders=None, *, seed=ORIGINAL_SEED):
    """Use the original retrospective budget, then require forward calendar pairs.

    Discovery fitted the offline matrix over all source sessions. The later
    cohort extension used only its chronological prefix and numeric block order.
    Forecasts never use this matrix or these permutations.
    """
    dates = {}
    sessions = {}
    for v, arrays, _ in records:
        s = v["session"]
        dates[str(s)] = v["date"]
        if arrays is not None:
            sessions[s] = (
                arrays if orders is None else replay_data(arrays, orders[person, s])
            )
    cells, _, audit = calculate(sessions, person, dates, seed=seed)
    for c in cells:
        c["verified_calendar_forward"] &= (
            dates[str(c["test_session"])] > dates[str(c["train_session"])]
        )
    return cells, audit
