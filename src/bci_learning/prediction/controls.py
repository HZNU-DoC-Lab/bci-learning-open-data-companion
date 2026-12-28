from collections import defaultdict

import numpy as np
import pandas as pd

from bci_learning.prediction.control_features import RAW_CONTROLS
from bci_learning.prediction.losses import brier
from bci_learning.prediction.precision import BOOTSTRAP_DRAWS, BOOTSTRAP_SEED

KEYS = ("participant", "origin", "next_session")

CONTROL_NAMES = (
    "blocked_signed_rotation",
    "nuisance_only",
    "time_reversed",
    *RAW_CONTROLS,
)

NUISANCE = {
    "target_left_fraction",
    "artifact_fraction",
    "missing_channel_fraction",
    "quality",
    "quality_fraction",
    "target_difficulty",
    "D_mean",
    "D_cov",
    "source_group",
}


def key(row):
    return tuple(row[name] for name in KEYS)


def transform(rows, control, seed):
    by_person = defaultdict(list)
    for i, row in enumerate(rows):
        by_person[row["participant"]].append(i)
    values = [row["C_s"] for row in rows]
    changed = list(values)
    source_origins = [row["origin"] for row in rows]
    rng = np.random.default_rng(seed)
    for person in sorted(by_person):
        ix = sorted(
            by_person[person],
            key=lambda i: (rows[i]["origin"], rows[i]["next_session"]),
        )
        if len(ix) < 2:
            continue
        indices = (
            ix[::-1]
            if control == "time_reversed"
            else np.roll(ix, int(rng.integers(1, len(ix)))).tolist()
        )
        for dst, src in zip(ix, indices):
            changed[dst] = values[src]
            source_origins[dst] = rows[src]["origin"]
    return changed, source_origins


def paired_control(table):
    frame = pd.DataFrame(table)
    if frame.duplicated(list(KEYS)).any():
        raise ValueError("Duplicate held-out negative-control outcome")
    a = brier(frame["k"], frame["n"], frame["comparator"])
    b = brier(frame["k"], frame["n"], frame["control"])
    differences = (
        frame.assign(difference=a - b)
        .groupby("participant")["difference"]
        .mean()
        .to_numpy()
    )
    mean = float(differences.mean())
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    sample = rng.integers(len(differences), size=(BOOTSTRAP_DRAWS, len(differences)))
    ci = np.quantile(differences[sample].mean(axis=1), [0.025, 0.975]).tolist()
    return {
        "population_mean_loss_difference": mean,
        "ci95": ci,
        "participants": len(differences),
        "transitions": len(frame),
    }


def correlation(rows, column):
    pairs = [
        (row["C_s"], row[column])
        for row in rows
        if row.get(column) is not None
        and np.isfinite(row["C_s"])
        and np.isfinite(row[column])
    ]
    if len(pairs) < 3:
        return None
    values = np.array(pairs)
    return (
        float(np.corrcoef(values.T)[0, 1]) if np.all(values.std(axis=0) > 0) else None
    )
