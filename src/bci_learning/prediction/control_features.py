import numpy as np
import pandas as pd

from bci_learning.eeg.reference import discrete_readout

RAW_CONTROLS = (
    "reference_label_shuffle",
    "temporal_shift",
    "matched_random_projection",
    "direction_permutation",
)


def shuffle_within_run(labels, runs, rng):
    result = labels.copy()
    for run in np.unique(runs):
        ix = np.flatnonzero(runs == run)
        result[ix] = rng.permutation(labels[ix])
    return result


def circular_shift(data, offset, minimum):
    if (
        type(offset) is not int
        or type(minimum) is not int
        or minimum < 1
        or not len(data)
    ):
        raise ValueError(
            "Temporal shift requires an integer offset and a positive within-trial minimum"
        )
    circular = offset % len(data)
    if min(circular, len(data) - circular) < minimum:
        raise ValueError("Shift is shorter than its minimum after circular wrap")
    return np.roll(data, circular, axis=0)


def reference_readout(state, x, labels):
    z, margin, _ = discrete_readout(state, x, labels)
    return pd.DataFrame({"target": labels, "margin": margin, "features": z.tolist()})
