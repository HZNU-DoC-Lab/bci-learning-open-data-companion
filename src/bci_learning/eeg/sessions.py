from contextlib import contextmanager

import h5py
import numpy as np
from scipy.signal import butter, sosfilt

from bci_learning.eeg.filtering import eeg_bandpass_250
from bci_learning.eeg.matlab import mat

RATE = 1000

FEEDBACK_START = 4000

EARLY_SAMPLES = RATE

TASK_NAMES = {1: "LR", 2: "UD", 3: "2D"}

TARGETS = {1: "right", 2: "left", 3: "up", 4: "down"}

BEHAVIOR = (
    "tasknumber",
    "runnumber",
    "trialnumber",
    "targetnumber",
    "resultind",
    "triallength",
    "targethitnumber",
    "result",
    "artifact",
)


def h5_value(file, node):
    if node.attrs.get("MATLAB_empty", 0):
        return np.empty(0)
    values = node[()]
    if h5py.check_dtype(ref=node.dtype) is not None:
        return [h5_value(file, file[ref]) if ref else None for ref in values.ravel()]
    if node.attrs.get("MATLAB_class") == b"char":
        return "".join(chr(int(code)) for code in values.ravel() if code)
    return values.T.squeeze()


@contextmanager
def read_session(path, include_metadata=False):
    if not h5py.is_hdf5(path):
        bci = mat(path)["BCI"]
        trial_data = bci["TrialData"]
        rows = (
            [trial_data] if isinstance(trial_data, dict) else list(np.ravel(trial_data))
        )

        def cell(field, i):
            return np.asarray(bci[field] if len(rows) == 1 else bci[field][i])

        values = (bci["SRATE"], bci["chaninfo"], rows, cell)
        yield (*values, bci.get("metadata", {})) if include_metadata else values
        return
    with h5py.File(path, "r") as file:
        bci = file["BCI"]
        trial_data = bci["TrialData"]
        columns = {
            key: np.atleast_1d(h5_value(file, trial_data[key])).tolist()
            for key in BEHAVIOR
        }
        if len({len(values) for values in columns.values()}) != 1:
            raise ValueError("D5 MATLAB trial field counts differ")
        rows = [dict(zip(columns, values)) for values in zip(*columns.values())]
        channel_info = {
            key: h5_value(file, bci["chaninfo"][key]) for key in ("label", "noisechan")
        }

        def cell(field, i):
            refs = bci[field]
            if refs.ndim != 2 or 1 not in refs.shape or refs.size != len(rows):
                raise ValueError(f"D5 {field} does not have one cell per trial")
            address = refs[i, 0] if refs.shape[1] == 1 else refs[0, i]
            return np.asarray(h5_value(file, file[address]))

        values = (h5_value(file, bci["SRATE"]), channel_info, rows, cell)
        if include_metadata:
            metadata = {
                key: h5_value(file, bci["metadata"][key])
                for key in ("date", "MBSRsubject")
                if key in bci["metadata"]
            }
            yield (*values, metadata)
        else:
            yield values


def as_integer(value, name):
    if isinstance(value, np.ndarray) and value.size == 1:
        value = value.item()
    if value is None or not np.isfinite(value) or int(value) != value:
        raise ValueError(f"Invalid D5 {name}")
    return int(value)


def source_channels(info, encoding):
    labels = np.asarray(info["label"]).flatten().tolist()
    if (
        len(labels) != 62
        or len(set(labels)) != len(labels)
        or not all(isinstance(x, str) and x for x in labels)
    ):
        raise ValueError("D5 EEG channel labels do not match the documented montage")
    noisy = np.asarray(info["noisechan"]).flatten()
    if not len(noisy):
        return labels, []
    if (
        encoding == "logical_mask"
        and len(noisy) == len(labels)
        and np.isin(noisy, [0, 1]).all()
    ):
        excluded = [label for label, flag in zip(labels, noisy) if flag]
    elif encoding == "matlab_indices":
        indices = [as_integer(n, "noise channel index") for n in noisy]
        if not all(1 <= i <= len(labels) for i in indices):
            raise ValueError("D5 noise indices are outside the source channel order")
        excluded = [labels[i - 1] for i in indices]
    elif encoding == "labels" and set(noisy) <= set(labels):
        excluded = noisy.tolist()
    else:
        raise ValueError("D5 noise-channel encoding requires source review")
    return labels, sorted(set(excluded))


def classify(row, target):
    outcome, hit = float(row["result"]), float(row["targethitnumber"])
    if np.isnan(outcome) and np.isnan(hit):
        return "timeout", 0
    if hit in TARGETS and outcome == int(hit == target):
        return ("hit", 1) if outcome == 1 else ("wrong_target", 0)
    return "unknown", None


def trial_features(signals, table, cfg, transform=None, checkpoint=None, resume=None):
    if (
        cfg["bandpower"] != "mean_square"
        or cfg["early_feedback_seconds"] != 1
        or cfg["notch_hz"] is not None
        or not 30 < cfg["anti_alias_hz"] < 125
        or type(cfg["anti_alias_order"]) is not int
        or cfg["anti_alias_order"] < 1
    ):
        raise ValueError(
            "Declare a reviewed D5 causal mean-square recipe; optional notch has no connected path"
        )
    aa = butter(cfg["anti_alias_order"], cfg["anti_alias_hz"], fs=RATE, output="sos")
    montage, selected = cfg["scalp_channels"], cfg["feature_channels"]
    if (
        len(set(selected)) != len(selected)
        or len(set(montage)) != len(montage)
        or not set(selected) <= set(montage)
        or not {"C3", "C4"} <= set(selected)
    ):
        raise ValueError(
            "D5 recipe requires declared unique sensorimotor features including C3 and C4"
        )
    status = list(resume["status"]) if resume else []
    rows = list(resume["rows"]) if resume else []
    if [row["trial_id"] for row in status] != table["trial_id"].tolist()[: len(status)]:
        raise ValueError("Native EEG checkpoint trial prefix differs")
    if {row["trial_id"] for row in rows} != {
        row["trial_id"] for row in status if row["feature_available"]
    }:
        raise ValueError("Native EEG checkpoint feature coverage differs")
    completed = len(status)
    with h5py.File(signals, "r") as source:
        labels = source["channel_ids"].asstr()[:].tolist()
        noisy = set(source["noise_channels"].asstr()[:])
        good = [labels.index(ch) for ch in montage if ch not in noisy]
        selected_idx = [labels.index(ch) for ch in selected]
        for ordinal, trial in enumerate(table.itertuples(index=False)):
            if ordinal < completed:
                continue
            reason = None
            x = source[trial.trial_id][()].T
            if trial.task != "LR":
                reason = "outside_LR_scope"
            elif trial.source_eeg_artifact:
                reason = "source_eeg_artifact"
            elif len(x) < FEEDBACK_START + EARLY_SAMPLES:
                reason = "feedback_shorter_than_one_second"
            else:
                valid = [i for i in good if np.isfinite(x[:, i]).all()]
                if len(valid) < 2 or not set(selected_idx) <= set(valid):
                    reason = "missing_frozen_channel"
                else:
                    raw = x[:, valid]
                    early = raw[FEEDBACK_START : FEEDBACK_START + EARLY_SAMPLES]
                    if np.ptp(early, axis=0).max() > 200:
                        reason = "peak_to_peak_over_200_uV"
                    else:
                        if transform is not None:
                            raw = transform(raw)
                        car = raw - raw.mean(axis=1, keepdims=True)
                        decimated = sosfilt(aa, car, axis=0)[::4]
                        waves, _ = eeg_bandpass_250(decimated)
                        indices = [valid.index(i) for i in selected_idx]
                        mu, beta = [
                            np.log(
                                np.maximum(
                                    np.mean(b[1000:1250, indices] ** 2, axis=0),
                                    np.finfo(float).tiny,
                                )
                            )
                            for b in waves
                        ]
                        columns = np.r_[
                            mu,
                            beta,
                            mu[selected.index("C3")] - mu[selected.index("C4")],
                            beta[selected.index("C3")] - beta[selected.index("C4")],
                        ]
                        rows.append(
                            {"trial_id": trial.trial_id, "features": columns.tolist()}
                        )
            status.append(
                {
                    "trial_id": trial.trial_id,
                    "feature_available": reason is None,
                    "reason": reason,
                }
            )
            if checkpoint is not None:
                checkpoint(status, rows)
    fields = [f"{ch}_{band}" for band in ("mu", "beta") for ch in selected] + [
        "mu_C3_C4",
        "beta_C3_C4",
    ]
    return fields, status, rows
