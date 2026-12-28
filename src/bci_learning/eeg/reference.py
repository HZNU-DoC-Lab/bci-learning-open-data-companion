import numpy as np
from scipy.special import logsumexp
from sklearn.covariance import LedoitWolf
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler


def fit_reference(x, target, mode, penalty, train_runs, eval_runs):
    if set(train_runs) & set(eval_runs) or not len(train_runs) or not len(eval_runs):
        raise ValueError("Training and calibration evaluation runs must be disjoint")
    scaler = StandardScaler().fit(x)
    if mode == "discrete" and penalty in (0.01, 0.1, 1, 10):
        model = LogisticRegression(C=penalty, class_weight="balanced", max_iter=2000)
    elif mode == "continuous" and penalty in (0.01, 0.1, 1, 10, 100):
        model = Ridge(alpha=penalty)
    else:
        raise ValueError("Unknown reference mode or penalty")
    model.fit(scaler.transform(x), target)
    return scaler, model


def compatibility(reference_trials, current_trials, floor, *, baseline_sd=None):
    # Input maps already summarize time windows within independently identified trials.
    shared = [
        key
        for key in sorted(reference_trials.keys() & current_trials.keys())
        if len(reference_trials[key]) >= 5 and len(current_trials[key]) >= 5
    ]
    if not shared:
        raise ValueError(
            "No matched target strata with at least five trials in each session"
        )
    ref = [np.asarray(reference_trials[key], float) for key in shared]
    cur = [np.asarray(current_trials[key], float) for key in shared]
    if not np.isfinite(np.concatenate(ref + cur)).all():
        raise ValueError("Missing trial margins must be recorded before aggregation")
    difference = np.mean([x.mean() - y.mean() for x, y in zip(cur, ref)])
    scale = np.std(np.concatenate(ref), ddof=1) if baseline_sd is None else baseline_sd
    if not np.isfinite(scale) or scale < 0:
        raise ValueError("Invalid reference-only margin dispersion")
    return {
        "C_s": float(difference / max(scale, floor)),
        "reference_trials": sum(map(len, ref)),
        "current_trials": sum(map(len, cur)),
        "strata": shared,
    }


def drift(ref, current, y_ref, y_current):
    classes = sorted(set(y_ref))
    if not classes or set(y_current) != set(classes):
        raise ValueError("Drift requires identical matched target strata")
    ref_means = np.stack([ref[y_ref == category].mean(0) for category in classes])
    cur_means = np.stack(
        [current[y_current == category].mean(0) for category in classes]
    )
    def residual(x, y, centers):
        return np.vstack(
            [x[y == label] - center for label, center in zip(classes, centers)]
        )
    r = residual(ref, y_ref, ref_means)
    c = residual(current, y_current, cur_means)
    cov = LedoitWolf().fit(r).covariance_
    delta = cur_means - ref_means
    whitened = np.linalg.solve(cov + 0.001 * np.eye(cov.shape[0]), delta.T).T
    d_mean = np.sqrt(np.mean(np.sum(delta * whitened, axis=1)) / delta.shape[1])
    if r.shape[1] > 50:
        pca = PCA(
            n_components=min(20, r.shape[1], r.shape[0] - 1), svd_solver="full"
        ).fit(r)
        r, c = pca.transform(r), pca.transform(c)
    rcov = LedoitWolf().fit(r).covariance_
    ccov = LedoitWolf().fit(c).covariance_
    d_cov = np.linalg.norm(ccov - rcov) / max(np.linalg.norm(rcov), 1e-6)
    return {"D_mean": float(d_mean), "D_cov": float(d_cov)}


def discrete_state(scaler, model):
    """Store the calibration coordinate system and the fitted discrete readout."""
    if np.any(model.n_iter_ >= model.max_iter):
        raise ValueError("Personal reference solver did not converge")
    return {
        "mean": scaler.mean_.tolist(),
        "scale": scaler.scale_.tolist(),
        "coefficient": model.coef_.tolist(),
        "intercept": model.intercept_.tolist(),
        "classes": model.classes_.tolist(),
        "iterations": model.n_iter_.tolist(),
    }


def discrete_readout(state, x, targets):
    features = (x - np.asarray(state["mean"])) / np.asarray(state["scale"])
    linear = features @ np.asarray(state["coefficient"]).T + np.asarray(
        state["intercept"]
    )
    classes = np.asarray(state["classes"])
    logits = (
        np.column_stack((np.zeros(len(x)), linear[:, 0]))
        if len(classes) == 2
        else linear
    )
    match = targets[:, None] == classes[None, :]
    if not np.all(match.sum(axis=1) == 1):
        raise ValueError("Recorded target is outside the frozen class set")
    scores = logits[match] - logsumexp(np.where(match, -np.inf, logits), axis=1)
    return features, scores, classes[logits.argmax(axis=1)]
