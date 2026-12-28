"""Two exploratory, within-study comparisons for Supplementary Table S5.

Only the development participants contribute to population model selection.
The main analysis and its seven controls do not call this module.
"""

import csv
from numbers import Integral
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from .evaluation import B, F, H
from .forecast import fit, predict, validate_history
from .losses import brier
from .selection import candidate_grid, score_inner, select_inner


def key(row):
    return row["participant"], row["origin"], row["next_session"]


def fit_development(rows, models):
    """Reconstruct each fixed fit using the original grouped penalty rule."""
    groups = [r["participant"] for r in rows]
    folds = [
        dict(fold=i, train_rows=train, validation_rows=valid)
        for i, (train, valid) in enumerate(GroupKFold(4).split(rows, groups=groups))
    ]
    grid = candidate_grid([dict(outer=0, inner=folds)], models)
    scores = [
        dict(
            g,
            predictions=score_inner(
                rows, folds[g["inner"]], models[g["model"]], g["penalty"]
            ),
        )
        for g in grid
    ]
    chosen = select_inner(scores, grid, "prefer_stronger_regularization")
    return {
        item["model"]: fit(rows, models[item["model"]], item["selected_penalty"])
        for item in chosen
    }


def _index(rows):
    for row in rows:
        if (
            not isinstance(row.get("participant"), str)
            or not row["participant"]
            or row["participant"] != row["participant"].strip()
        ):
            raise ValueError("Invalid participant key")
        for field in ("origin", "next_session", "latest_feature_session"):
            if isinstance(row.get(field), bool) or not isinstance(
                row.get(field), Integral
            ):
                raise ValueError("Invalid session index")
    validate_history(rows, ())
    if not rows or any(
        r["next_session"] != r["origin"] + 1
        or r["latest_feature_session"] != r["origin"]
        or r["origin"] < 2
        for r in rows
    ):
        raise ValueError("Expected consecutive visits with features through the origin")
    return {key(r): r for r in rows}


def _check_subset(history, neural):
    if not neural.keys() <= history.keys():
        raise ValueError("Neural comparisons must use a subset of the history rows")
    for k, row in neural.items():
        a = [row[f] for f in H]
        b = [history[k][f] for f in H]
        if not np.allclose(a, b, atol=1e-10, rtol=0, equal_nan=True):
            raise ValueError("History features differ between the paired samples")


def _check_outcomes(history, neural):
    for k, r in neural.items():
        if any(r.get(f) != history[k].get(f) for f in ("k", "n", "unknown")):
            raise ValueError("Outcomes differ for the same transition")


def _inputs(index, names):
    # Each population model sees only chronological keys and named predictors.
    fields = ["participant", "origin", "next_session", "latest_feature_session", *names]
    return [{name: row[name] for name in fields} for row in index.values()]


def forecast(dev_h, dev_b, history, neural):
    """Compute all probabilities before the future-outcome join."""
    train_h, train_b = _index(dev_h), _index(dev_b)
    _check_subset(train_h, train_b)
    _check_outcomes(train_h, train_b)
    _check_subset(history, neural)
    if {k[0] for k in train_h} & {k[0] for k in history}:
        raise ValueError("Participant overlap between development and evaluation")
    h = fit_development(dev_h, {"H": H})
    bf = fit_development(dev_b, {"B2": B, "F": F})
    visits = pd.DataFrame(dev_h)
    mean = (visits.k / visits.n).groupby(visits.participant).mean().mean()
    x = _inputs(history, H)
    z = _inputs(neural, F)
    first = {
        key(r): dict(mean=mean, last=r["past_hit_shrunk"], H=p)
        for r, p in zip(x, predict(h["H"], x), strict=True)
    }
    second = {
        key(r): dict(B2=b, F=f)
        for r, b, f in zip(z, predict(bf["B2"], z), predict(bf["F"], z), strict=True)
    }
    return first, second


def contrast(name, outcomes, predictions, base, model):
    if outcomes.keys() != predictions.keys():
        raise ValueError("Forecast and outcome keys differ")
    by_person = {}
    trials = unknown = 0
    for k in sorted(outcomes):
        r, p = outcomes[k], predictions[k]
        for field in ("k", "n", "unknown"):
            value = r.get(field)
            if isinstance(value, bool) or not isinstance(value, Integral) or value < 0:
                raise ValueError("Invalid trial count")
        loss = brier(r["k"], r["n"], [p[base], p[model]])
        by_person.setdefault(k[0], []).append(loss)
        trials += r["n"]
        unknown += r["unknown"]
    if len(by_person) < 2 or any(len(v) < 2 for v in by_person.values()):
        raise ValueError("Need multiple people and at least two transitions per person")
    losses = np.array([np.mean(v, axis=0) for v in by_person.values()])
    baseline, alternative = losses.mean(axis=0)
    delta = losses[:, 0] - losses[:, 1]
    gain = baseline - alternative
    # Percentiles condition on the fitted models. Keep each person's series intact.
    rng = np.random.default_rng(20261209)
    draws = rng.integers(len(delta), size=(2000, len(delta)))
    low, high = np.quantile(delta[draws].mean(axis=1), [0.025, 0.975])
    omit = (delta.sum() - delta) / (len(delta) - 1)
    return dict(
        analysis=name,
        baseline=base,
        model=model,
        participants=len(delta),
        transitions=len(outcomes),
        known_trials=trials,
        unknown_trials=unknown,
        baseline_loss=baseline,
        model_loss=alternative,
        absolute_gain=gain,
        relative_gain_percent=100 * gain / baseline if baseline else None,
        lower_conditional_95=low,
        upper_conditional_95=high,
        improved=int(sum(delta > 0)),
        worse=int(sum(delta < 0)),
        tied=int(sum(delta == 0)),
        min_gain_omit_one=omit.min(),
        max_gain_omit_one=omit.max(),
    )


def table(dev_h, dev_b, reserved_h, reserved_b):
    history, neural = _index(reserved_h), _index(reserved_b)
    first, second = forecast(dev_h, dev_b, history, neural)
    _check_outcomes(history, neural)
    return [
        contrast("History vs training mean", history, first, "mean", "H"),
        contrast("History vs most recent", history, first, "last", "H"),
        contrast("Direction beyond drift", neural, second, "B2", "F"),
    ]


def run(raw, out):
    from ..human import collect_s5

    out = Path(out)
    if out.is_symlink():
        raise ValueError("The output directory cannot be a symbolic link")
    out = out.resolve()
    if out.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Choose an output directory outside the source tree")
    if out.is_relative_to(Path(raw).resolve()):
        raise ValueError("Choose an output directory outside the source recordings")
    if out.exists():
        raise FileExistsError(out)
    samples = collect_s5(raw)
    results = table(*samples)
    out.mkdir(parents=True, exist_ok=False)
    with (out / "table-s5.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    for name, rows in zip(
        ("H development", "B2/F development", "H reserved", "B2/F reserved"),
        samples,
        strict=True,
    ):
        print(
            name, len({r["participant"] for r in rows}), "people,", len(rows), "pairs"
        )
    print("Exploratory forecasts only. Aggregate results:", out / "table-s5.csv")
