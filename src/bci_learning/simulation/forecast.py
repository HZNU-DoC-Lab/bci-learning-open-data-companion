import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from bci_learning.prediction.forecast import PENALTIES
from bci_learning.prediction.forecast import fit as core_fit
from bci_learning.prediction.forecast import predict as core_predict
from bci_learning.prediction.losses import brier

BASE = ["last_success", "log_practice", "D_mean_unconditioned", "D_cov_unconditioned"]

FULL = BASE + ["C"]


def contextual_history(rows):
    """Context is part of simulated day identity, not a predictor or a new seed.
    The public source/output day remains1..30. Core validation sees the exact
    (dimension,regime,day) tuple, so independent trajectories cannot collide.
    Participant weighting and every held fold still use only the original seed.
    """
    result = []
    for row in rows:
        r = dict(row)
        if "dimension" in row and "regime" in row:
            context = (int(row["dimension"]), str(row["regime"]))
            r.update(
                origin=(*context, int(row["origin"])),
                next_session=(*context, int(row["next_session"])),
                latest_feature_session=(*context, int(row["latest_feature_session"])),
            )
        result.append(r)
    return result


def fit(rows, names, penalty):
    return core_fit(contextual_history(rows), names, penalty)


def predict(model, rows):
    return core_predict(model, contextual_history(rows))


def select(rows, names, folds=4):
    groups = np.array([r["participant"] for r in rows])
    scores = []
    for penalty in PENALTIES:
        total = []
        for train, test in GroupKFold(min(folds, len(set(groups)))).split(
            rows, groups=groups
        ):
            training = [rows[i] for i in train]
            testing = [rows[i] for i in test]
            model = fit(training, names, penalty)
            prediction = predict(model, testing)
            byseed = {}
            for row, p in zip(testing, prediction):
                byseed.setdefault(row["participant"], []).append(
                    float(brier(row["k"], row["n"], p))
                )
            total.extend(np.mean(v) for v in byseed.values())
        scores.append((float(np.mean(total)), penalty))
    return min(scores)[1], scores


def evaluate(rows, names):
    groups = np.array([r["participant"] for r in rows])
    result = []
    for fold, (train, test) in enumerate(GroupKFold(5).split(rows, groups=groups)):
        training = [rows[i] for i in train]
        testing = [rows[i] for i in test]
        penalty, inner = select(training, names)
        model = fit(training, names, penalty)
        prediction = predict(model, testing)
        for row, p in zip(testing, prediction):
            result.append(
                {
                    **row,
                    "outer_fold": fold,
                    "prediction": float(p),
                    "brier": float(brier(row["k"], row["n"], p)),
                    "penalty": penalty,
                }
            )
    penalty, cv = select(rows, names)
    return result, fit(rows, names, penalty), cv


def paired_effect(baseline, full):
    keys = ["participant", "dimension", "regime", "origin"]
    b = pd.DataFrame(baseline)
    f = pd.DataFrame(full)
    j = b.merge(f, on=keys, suffixes=("_b2", "_f"), validate="one_to_one")
    if len(j) != len(b) or len(j) != len(f):
        raise ValueError("Simulated B2/F did not score identical rows")
    j["delta"] = j["brier_b2"] - j["brier_f"]
    seed = j.groupby("participant")["delta"].mean().sort_index()
    v = seed.to_numpy()
    rng = np.random.default_rng(20261209)
    draw = rng.integers(len(v), size=(2000, len(v)))
    ci = np.quantile(v[draw].mean(axis=1), [0.025, 0.975])
    seed_scores = j.groupby("participant")[["brier_b2", "brier_f"]].mean()
    return {
        "seed_clusters": len(v),
        "rows": len(j),
        "b2": float(seed_scores["brier_b2"].mean()),
        "f": float(seed_scores["brier_f"].mean()),
        "mean_brier_improvement": float(v.mean()),
        "ci95": [float(x) for x in ci],
        "bootstrap_seed": 20261209,
        "held_regime_generalization_claimed": False,
    }, j.to_dict("records")
