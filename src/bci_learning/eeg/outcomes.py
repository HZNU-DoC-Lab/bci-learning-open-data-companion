import numpy as np

from bci_learning.eeg.sessions import TARGETS


def independent_outcome(row):
    value = float(row["result"])
    hit = float(row["targethitnumber"])
    target = int(row["targetnumber"])
    if np.isnan(value) and np.isnan(hit):
        return "timeout"
    if hit in TARGETS and value == int(hit == target):
        return "hit" if value == 1 else "wrong_target"
    return "unknown"
