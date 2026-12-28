import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from bci_learning.prediction.losses import brier

PENALTIES = (0.001, 0.01, 0.1, 1, 10)


def validate_history(rows, feature_names):
    for feature in feature_names:
        if feature.startswith(("future_", "next_")):
            raise ValueError(f"Future information in {feature}")
    seen = set()
    for row in rows:
        key = (row["participant"], row["origin"], row["next_session"])
        if (
            key in seen
            or row["origin"] >= row["next_session"]
            or row["latest_feature_session"] > row["origin"]
        ):
            raise ValueError(f"Invalid time or duplicate transition: {key}")
        seen.add(key)


class NonestimableFit(ValueError):
    """A complete, verified fit lacks estimable training data or convergence."""


def fit(rows, feature_names, penalty):
    if not rows or not feature_names or penalty not in PENALTIES:
        raise ValueError("No training data or invalid prediction configuration")
    validate_history(rows, feature_names)
    x = np.array(
        [[row.get(name, np.nan) for name in feature_names] for row in rows], float
    )
    missing = ~np.isfinite(x)
    if missing.all(axis=0).any():
        raise NonestimableFit(
            "Completely missing training variable needs a frozen reduced model"
        )
    centers = np.nanmedian(np.where(missing, np.nan, x), axis=0)
    filled = np.where(missing, centers, x)
    means = filled.mean(axis=0)
    scale = filled.std(axis=0)
    scale[scale == 0] = 1
    design = np.column_stack(
        (np.ones(len(x)), (filled - means) / scale, missing.astype(float))
    )
    groups, index, counts = np.unique(
        [row["participant"] for row in rows], return_inverse=True, return_counts=True
    )
    weights = 1 / (len(groups) * counts[index])
    k = np.asarray([row["k"] for row in rows], float)
    n = np.asarray([row["n"] for row in rows], float)
    brier(k, n, 0.5)
    y = k / n

    def objective(coef):
        logits = design @ coef
        loss = np.dot(
            weights, np.logaddexp(0, logits) - y * logits
        ) + 0.5 * penalty * np.dot(coef[1:], coef[1:])
        gradient = design.T @ (weights * (expit(logits) - y))
        gradient[1:] += penalty * coef[1:]
        return loss, gradient

    solved = minimize(objective, np.zeros(design.shape[1]), jac=True, method="L-BFGS-B")
    if not solved.success or not np.isfinite(solved.x).all():
        raise NonestimableFit(f"Penalized binomial fit failed: {solved.message}")
    return {
        "features": feature_names,
        "median": centers.tolist(),
        "mean": means.tolist(),
        "scale": scale.tolist(),
        "coefficient": solved.x.tolist(),
        "penalty": penalty,
        "participants": len(groups),
    }


def predict(model, rows):
    features = model["features"]
    validate_history(rows, features)
    x = np.asarray([[row.get(name, np.nan) for name in features] for row in rows])
    missing = ~np.isfinite(x)
    design = np.column_stack(
        (
            np.ones(len(x)),
            (np.where(missing, model["median"], x) - model["mean"]) / model["scale"],
            missing.astype(float),
        )
    )
    return expit(design @ model["coefficient"])
