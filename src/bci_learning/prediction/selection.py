from itertools import product

import numpy as np
from sklearn.model_selection import GroupKFold

from bci_learning.prediction.forecast import PENALTIES, fit, predict
from bci_learning.prediction.losses import brier


def compile_nested(rows, cohort, reduced_folds_reason=None):
    if not rows:
        raise ValueError("No discovery forecast rows")
    if len(cohort) != len({row["participant"] for row in cohort}):
        raise ValueError("Duplicate participant in the role allocation")
    if len(rows) != len({(r["participant"], r["origin"]) for r in rows}):
        raise ValueError("Repeated participant and forecast origin")
    allowed = {
        row["participant"]
        for row in cohort
        if row["role"] == "discovery" and row["eligible"]
    }
    groups = np.array([row["participant"] for row in rows])
    if set(groups) - allowed or any(
        row["latest_feature_session"] > row["origin"]
        or row["next_session"] <= row["origin"]
        for row in rows
    ):
        raise ValueError(
            "Protected participant or noncausal feature in the discovery matrix"
        )
    outer_folds = min(5, len(set(groups)))
    if outer_folds < 2:
        raise ValueError(
            "Grouped discovery validation requires at least two training groups"
        )
    if outer_folds < 5 and not reduced_folds_reason:
        raise ValueError("Explicit rationale required for fewer than five outer folds")
    specs = []
    for outer, (train_idx, test_idx) in enumerate(
        GroupKFold(outer_folds).split(rows, groups=groups)
    ):
        train_groups, test_groups = groups[train_idx], groups[test_idx]
        if set(train_groups) & set(test_groups):
            raise ValueError("Outer participant overlap")
        inner_folds = min(4, len(set(train_groups)))
        if inner_folds < 2 or (inner_folds < 4 and not reduced_folds_reason):
            raise ValueError("Insufficient inner-fold participant coverage")
        inner = []
        for fold, (fit_idx, val_idx) in enumerate(
            GroupKFold(inner_folds).split(train_idx, groups=train_groups)
        ):
            fit_rows, valid_rows = train_idx[fit_idx], train_idx[val_idx]
            if set(groups[fit_rows]) & set(groups[valid_rows]):
                raise ValueError("Inner participant overlap")
            inner.append(
                {
                    "fold": fold,
                    "train_rows": fit_rows.tolist(),
                    "validation_rows": valid_rows.tolist(),
                }
            )
        specs.append(
            {
                "outer": outer,
                "train_rows": train_idx.tolist(),
                "test_rows": test_idx.tolist(),
                "outer_train_subjects": sorted(set(train_groups)),
                "outer_test_subjects": sorted(set(test_groups)),
                "inner": inner,
            }
        )
    return specs


def candidate_grid(folds, scopes=("B2", "F")):
    return [
        {
            "outer": outer["outer"],
            "inner": inner["fold"],
            "model": name,
            "penalty": penalty,
        }
        for outer in folds
        for inner in outer["inner"]
        for name, penalty in product(scopes, PENALTIES)
    ]


def score_inner(rows, split, features, penalty):
    training = [rows[i] for i in split["train_rows"]]
    validation = [rows[i] for i in split["validation_rows"]]
    if {row["participant"] for row in training} & {
        row["participant"] for row in validation
    }:
        raise ValueError("Inner training and validation participant overlap")
    model = fit(training, features, penalty)
    predicted = predict(model, validation)
    return [
        {
            "participant": row["participant"],
            "origin": row["origin"],
            "next_session": row["next_session"],
            "k": row["k"],
            "n": row["n"],
            "prediction": float(prob),
        }
        for row, prob in zip(validation, predicted)
    ]


def select_inner(candidate_results, expected, tie_break):
    if tie_break != "prefer_stronger_regularization":
        raise ValueError("Declare the approved model-selection tie rule before fitting")
    def identity(row):
        return (row["outer"], row["inner"], row["model"], row["penalty"])
    received = {identity(row): row for row in candidate_results}
    exp = {identity(row) for row in expected}
    if len(received) != len(candidate_results) or set(received) != exp:
        raise ValueError("Incomplete, duplicate, or unexpected inner model fit")
    scores = {}
    match_sets = {}
    for key, result in received.items():
        outer, inner, model, penalty = key
        group = {}
        rows = result["predictions"]
        keyset = {
            (r["participant"], r["origin"], r["next_session"], r["k"], r["n"])
            for r in rows
        }
        if not rows or len(keyset) != len(rows):
            raise ValueError("Missing or repeated validation transitions")
        reference = match_sets.setdefault((outer, inner), keyset)
        if reference != keyset:
            raise ValueError(
                "Inner candidates do not share the exact outcome and transition set"
            )
        for row in rows:
            loss = float(brier(row["k"], row["n"], row["prediction"]))
            group.setdefault(row["participant"], []).append(loss)
        scores.setdefault((outer, model, penalty), {}).update(
            {
                (inner, subject): float(np.mean(losses))
                for subject, losses in group.items()
            }
        )
    summary = {}
    for (outer, model, penalty), losses in scores.items():
        if len({subject for _, subject in losses}) != len(losses):
            raise ValueError("Repeated participant across inner validation folds")
        summary.setdefault((outer, model), []).append(
            (float(np.mean(list(losses.values()))), penalty)
        )
    outcome = []
    for (outer, model), candidates in sorted(summary.items()):
        loss, penalty = min(candidates, key=lambda pair: (pair[0], -pair[1]))
        outcome.append(
            {
                "outer": outer,
                "model": model,
                "selected_penalty": penalty,
                "inner_brier": loss,
            }
        )
    return outcome
