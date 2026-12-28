"""Grouped nested predictions, paired loss and the two interval experiments."""

from collections import defaultdict

import numpy as np
import pandas as pd

from bci_learning.prediction.controls import CONTROL_NAMES, paired_control, transform
from bci_learning.prediction.coverage import exact, summarize
from bci_learning.prediction.forecast import fit, predict
from bci_learning.prediction.losses import brier
from bci_learning.prediction.precision import EFFECTS_BPS, make_plan, simulate
from bci_learning.prediction.selection import (
    candidate_grid,
    compile_nested,
    score_inner,
    select_inner,
)
from bci_learning.prediction.trajectory import estimate

H = "past_hit_shrunk past_hit_change log_practice_minutes last_observed_lag_days origin_trial_count target_left_fraction source_group mean_past_feedback_seconds artifact_fraction missing_channel_fraction retained_eeg_fraction".split()
B = H + ["D_mean", "D_cov"]
F = B + ["C_s"]
N = "target_left_fraction artifact_fraction missing_channel_fraction D_mean D_cov source_group".split()


def nested(rows, models):
    rows = sorted(rows, key=lambda r: (r["participant"], r["origin"]))
    cohort = [
        dict(participant=p, role="discovery", eligible=True)
        for p in sorted(set(r["participant"] for r in rows))
    ]
    folds = compile_nested(rows, cohort)
    grid = candidate_grid(folds, models)
    candidates = [
        dict(
            g,
            predictions=score_inner(
                rows,
                folds[g["outer"]]["inner"][g["inner"]],
                models[g["model"]],
                g["penalty"],
            ),
        )
        for g in grid
    ]
    penalties = select_inner(candidates, grid, "prefer_stronger_regularization")
    result = []
    for f in folds:
        train = [rows[i] for i in f["train_rows"]]
        test = [rows[i] for i in f["test_rows"]]
        means = defaultdict(list)
        for r in train:
            means[r["participant"]].append(r["k"] / r["n"])
        pop = np.mean([np.mean(v) for v in means.values()])
        pred = {}
        for p in penalties:
            if p["outer"] == f["outer"]:
                name = p["model"]
                pred[name] = predict(
                    fit(train, models[name], p["selected_penalty"]), test
                )
        for i, r in enumerate(test):
            result.append(
                dict(
                    r,
                    pop=pop,
                    last=r["past_hit_shrunk"],
                    **{k: v[i] for k, v in pred.items()},
                )
            )
    return pd.DataFrame(result)


def scores(df, names):
    loss = pd.DataFrame({k: brier(df.k, df.n, df[k]) for k in names})
    return dict(
        people=df.participant.nunique(),
        transitions=len(df),
        loss=loss.groupby(df.participant).mean().mean().to_dict(),
    )


def compare(df, a, b):
    return paired_control(df.assign(comparator=df[a], control=df[b]))


def diagnostics(rows):
    out = {}
    for i, name in enumerate(CONTROL_NAMES):
        if name == "nuisance_only":
            out[name] = compare(nested(rows, {"pred": N}), "pop", "pred")
            continue
        if i < 3:
            values = transform(rows, name, np.random.SeedSequence([20261207, i, 1]))[0]
        else:
            values = [r[name] for r in rows]
        df = nested(
            [dict(r, C_s=x) for r, x in zip(rows, values)], {"b2": B, "pred": F}
        )
        out[name] = compare(df, "b2", "pred")
    return out


def interval(cv, sizes, history):
    profiles = []
    pairs = {(r["participant"], r["origin"]): r for r in cv.to_dict("records")}
    for person, g in history.sort_values("origin").groupby("participant"):
        origins = []
        for r in g.to_dict("records"):
            if r["origin"] < 2:
                continue
            key = (person, r["origin"])
            entry = dict(
                origin=r["origin"],
                next_session=r["next_session"],
                paired=key in pairs,
                observed_behavior=True,
            )
            if key in pairs:
                hit = pairs.pop(key)
                assert hit["next_session"] == r["next_session"]
                entry.update({k: hit[k] for k in ["k", "n", "b2", "f", "C_s"]})
            origins.append(entry)
        profiles.append(
            dict(
                participant=person,
                group=str(int(g.source_group.iloc[0])),
                origins=origins,
            )
        )
    assert not pairs and len(profiles) == 42
    plan = make_plan(profiles, sizes, 20261207)
    dev = {}
    scores = []
    for e in EFFECTS_BPS:
        g = [simulate(plan, e, i) for i in range(1, 501)]
        dev[str(e)] = summarize(g)
        for x in g:
            if x["estimable"]:
                h = np.diff(x["absolute_ci95"])[0] / 2
                if h > 0:
                    scores.append(
                        (x["absolute_difference"] - x["target_population_difference"])
                        / h
                    )
    crit = np.quantile(scores, [0.025, 0.975]).tolist()
    alt = dict(plan, seed=20261213)
    valid = {}
    for e in EFFECTS_BPS:
        g = [simulate(alt, e, i) for i in range(1, 501)]
        base = summarize(g)
        new = summarize(g, crit)
        valid[str(e)] = {
            "old": base,
            "corrected": new,
            "finite_sample_expectation": exact(plan, e),
            "pass": 0.92 <= new["coverage"] <= 0.98
            and new["width"] <= 2 * base["width"]
            and new["failure_rate"] <= 0.01,
        }
    rate = float(np.mean([x["corrected"]["coverage"] for x in valid.values()]))
    passed = all(x["pass"] for x in valid.values()) and 0.94 <= rate <= 0.96
    return dict(
        critical=crit, development=dev, validation=valid, pooled=rate, passed=passed
    )


def decompose(frame, mode):
    frame = frame.sort_values(["participant", "origin", "next_session"]).copy()
    if mode == "retrospective":
        mean = frame.groupby("participant")["C_s"].transform("mean")
    elif mode == "prospective":
        mean = frame.groupby("participant")["C_s"].transform(
            lambda signed: signed.shift().expanding(min_periods=1).mean()
        )
    else:
        raise ValueError(
            "Declare the prospective or retrospective conditional effect estimand"
        )
    return frame.assign(C_between=mean, C_within=frame["C_s"] - mean)


def conditional(cv, mode):
    frame = decompose(cv, mode)
    complete = frame.dropna(subset=["C_within", "C_between", *B]).copy()
    complete["session"] = complete.origin
    m = estimate(
        complete,
        practice="C_within",
        covariates=["C_between", *B],
        order=15,
        seed=20261209,
        draws=2000,
    )
    return {k: m.get(k) for k in ["method", "practice_slope", "practice_slope_ci95"]}
