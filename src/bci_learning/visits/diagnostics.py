import numpy as np

CLASSES = ("left", "right")

SEED = 20261209

DRAWS = 2000


def balanced(frame, value, minimum=1):
    groups = [frame.loc[frame.target == c, value].dropna().to_numpy() for c in CLASSES]
    if any(len(g) < minimum for g in groups):
        return None
    return float(np.mean([np.mean(g) for g in groups]))


def mean_interval(values):
    values = np.asarray(values, float)
    if not len(values):
        return {"estimate": None, "ci95": None, "participants": 0}
    rng = np.random.default_rng(SEED)
    means = [
        values[rng.integers(len(values), size=len(values))].mean() for _ in range(DRAWS)
    ]
    return {
        "estimate": float(values.mean()),
        "ci95": np.quantile(means, [0.025, 0.975]).tolist()
        if len(values) > 1
        else None,
        "participants": len(values),
    }


def slope(frame):
    names = [
        "error",
        "current_C",
        "run",
        "artifact_fraction",
        "feature_missing_fraction",
    ]
    a = frame[names].astype(float).copy()
    y = frame.delta_C.astype(float).copy()
    # Participant fixed intercept via within-person centering; target/session covariates explicit.
    a["target_right"] = (frame.target == "right").astype(float)
    a["session"] = frame.session.astype(float)
    a = a - a.groupby(frame.participant).transform("mean")
    y = y - y.groupby(frame.participant).transform("mean")
    nonconstant = [n for n in a if np.std(a[n]) > 1e-12]
    if "error" not in nonconstant:
        return None
    x = a[nonconstant].to_numpy()
    if np.linalg.matrix_rank(x) != x.shape[1] or len(y) <= x.shape[1]:
        return None
    return float(
        np.linalg.lstsq(x, y.to_numpy(), rcond=None)[0][nonconstant.index("error")]
    )
