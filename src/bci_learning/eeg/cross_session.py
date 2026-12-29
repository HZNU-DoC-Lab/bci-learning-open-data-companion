from datetime import date

import numpy as np
from sklearn.metrics import balanced_accuracy_score

from bci_learning.eeg.reference import fit_reference
from bci_learning.eeg.regularisation import select_penalty

CLASSES = {"left", "right"}


def session_split(x, y, runs):
    order = sorted(set(map(int, runs)))
    stop = len(order) * 2 // 3
    fit = order[:stop]
    evaluation = order[stop:]
    if len(order) < 3 or any(int((y == c).sum()) < 30 for c in CLASSES):
        return None, "original_reference_input_requires_three_runs_and30per_class"
    a = np.isin(runs, fit)
    b = np.isin(runs, evaluation)
    if set(y[a]) != CLASSES or set(y[b]) != CLASSES:
        return None, "independent_train_and_evaluation_class_coverage"
    return {
        "fit": (x[a], y[a], runs[a]),
        "evaluation": (x[b], y[b], runs[b]),
        "fit_runs": fit,
        "evaluation_runs": evaluation,
    }, None


def budget_sample(data, budget, seed):
    x, y, run = data
    rng = np.random.default_rng(seed)
    indices = np.sort(
        np.concatenate(
            [
                rng.choice(np.flatnonzero(y == c), budget, replace=False)
                for c in sorted(CLASSES)
            ]
        )
    )
    return x[indices], y[indices], run[indices]


ORIGINAL_SEED = 20261207


def calculate(sessions, person, dates, *, seed=ORIGINAL_SEED):
    valid = {}
    excluded = []
    for session, (x, y, runs) in sorted(sessions.items()):
        split, reason = session_split(x, y, runs)
        if split is None:
            excluded.append({"session": session, "reason": reason})
        else:
            valid[session] = split
    if not valid:
        return (
            [],
            [],
            {
                "eligible_sessions": 0,
                "excluded": excluded,
                "reason": "no independently calibrated/evaluated session",
            },
        )
    # Diagnose small class counts without changing the published inclusion rule.
    counts = {
        s: {
            part: {label: int((v[part][1] == label).sum()) for label in sorted(CLASSES)}
            for part in ("fit", "evaluation")
        }
        for s, v in valid.items()
    }
    budget = {
        part: min(min(row[part].values()) for row in counts.values())
        for part in ("fit", "evaluation")
    }
    samples = {}
    models = {}
    fits = []
    digits = int("".join(c for c in person if c.isdigit()))
    for session, v in valid.items():
        a = budget_sample(
            v["fit"],
            budget["fit"],
            np.random.SeedSequence([seed, digits, session, 0]),
        )
        b = budget_sample(
            v["evaluation"],
            budget["evaluation"],
            np.random.SeedSequence([seed, digits, session, 1]),
        )
        if set(a[2]) & set(b[2]):
            raise ValueError("Cross-session diagonal reused training runs")
        penalty, scores = select_penalty(*a, CLASSES, "strongest_regularization")
        fallback = penalty is None
        if fallback:
            penalty = 0.1
        scaler, model = fit_reference(
            a[0], a[1], "discrete", penalty, np.unique(a[2]), np.unique(b[2])
        )
        if np.any(model.n_iter_ >= model.max_iter):
            excluded.append(
                {"session": session, "reason": "cross_session_solver_did_not_converge"}
            )
            continue
        models[session] = (scaler, model)
        samples[session] = b
        fits.append(
            {
                "session": session,
                "fit_runs": v["fit_runs"],
                "evaluation_runs": v["evaluation_runs"],
                "fit_per_class": budget["fit"],
                "evaluation_per_class": budget["evaluation"],
                "penalty": penalty,
                "fallback_original_C0p1_due_unresolved_inner_folds": fallback,
                "inner_scores": scores,
                "train_mean": scaler.mean_.tolist(),
                "train_scale": scaler.scale_.tolist(),
            }
        )
    result = []
    for train, (scaler, model) in sorted(models.items()):
        for test, (x, y, run) in sorted(samples.items()):
            pred = model.predict(scaler.transform(x))
            prefix = [
                date.fromisoformat(dates[str(s)])
                for s in sorted(dates, key=int)
                if int(s) <= max(train, test)
            ]
            ordered = prefix == sorted(prefix)
            result.append(
                {
                    "participant": person,
                    "train_session": train,
                    "test_session": test,
                    "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
                    "test_trials": len(y),
                    "train_trials": 2 * budget["fit"],
                    "same_day_independent_runs": train == test,
                    "forward_source_order": train < test,
                    "verified_calendar_forward": train < test and ordered,
                    "decoder_fixed_verified": False,
                    "interpretation": "offline decoding transfer; does not estimate online behavior under a different decoder",
                }
            )
    return (
        result,
        fits,
        {
            "eligible_sessions": len(models),
            "excluded": excluded,
            "equal_budget_per_class": budget,
            "available_per_class": counts,
            "sampling_seed": seed,
            "budget_scope": "minimum eligible source-QC class counts; retrospective standardized offline matrix; no future outcomes in fitted models",
            "same_day_calibration_evaluation_runs_disjoint": True,
        },
    )
