import numpy as np
import pandas as pd

KEYS = ("participant", "origin", "next_session")


def secondary_prediction_metrics(cv):
    """Descriptive held-person calibration; never modifies population forecasts."""
    from scipy.optimize import minimize
    from scipy.special import expit
    from scipy.stats import spearmanr

    frame = pd.DataFrame(cv)
    if frame.empty or frame.duplicated(list(KEYS)).any():
        raise ValueError("Unique prospective rows required")
    n = frame["n"].to_numpy(float)
    k = frame["k"].to_numpy(float)
    y = k / n
    if np.any(n <= 0) or np.any(k < 0) or np.any(k > n):
        raise ValueError("Invalid aggregate endpoint")
    counts = frame.groupby("participant")["participant"].transform("size").to_numpy()
    weight = 1 / (frame["participant"].nunique() * counts)
    result = {}
    curves = []
    for model in ["b2", "f"]:
        p = frame[model].to_numpy(float)
        if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
            raise ValueError("Invalid held-person probability")
        clipped = np.clip(p, 1e-12, 1 - 1e-12)
        logits = np.log(clipped / (1 - clipped))
        logloss = float(
            np.dot(weight, -y * np.log(clipped) - (1 - y) * np.log1p(-clipped))
        )
        calibration = {"estimable": False, "intercept": None, "slope": None}
        if np.std(logits) > 1e-10 and 0 < float(np.dot(weight, y)) < 1:
            design = np.column_stack([np.ones(len(p)), logits])

            def objective(beta):
                z = design @ beta
                return float(np.dot(weight, np.logaddexp(0, z) - y * z)), design.T @ (
                    weight * (expit(z) - y)
                )

            fit = minimize(
                objective,
                [0.0, 1.0],
                jac=True,
                method="BFGS",
                options={"gtol": 1e-8, "maxiter": 2000},
            )
            hessian = design.T @ (
                (weight * expit(design @ fit.x) * (1 - expit(design @ fit.x)))[:, None]
                * design
            )
            if (
                np.isfinite(fit.x).all()
                and np.max(np.abs(fit.jac)) < 1e-6
                and np.linalg.cond(hessian) < 1e10
            ):
                calibration = {
                    "estimable": True,
                    "intercept": float(fit.x[0]),
                    "slope": float(fit.x[1]),
                }
        if not calibration["estimable"]:
            calibration["reason"] = (
                "constant_or_separated_or_unstable_descriptive_calibration"
            )
        grouped = (
            frame.assign(predicted=p, observed=y)
            .groupby("participant")[["predicted", "observed"]]
            .mean()
        )
        rho = None
        if (
            len(grouped) >= 3
            and grouped["predicted"].nunique() > 1
            and grouped["observed"].nunique() > 1
        ):
            rho = float(spearmanr(grouped["predicted"], grouped["observed"]).statistic)
        bin_index = np.minimum((p * 10).astype(int), 9)
        for index in range(10):
            mask = bin_index == index
            if not mask.any():
                continue
            total = float(weight[mask].sum())
            curves.append(
                {
                    "model": model.upper(),
                    "probability_bin": index,
                    "lower": index / 10,
                    "upper": (index + 1) / 10,
                    "transitions": int(mask.sum()),
                    "participants": int(frame.loc[mask, "participant"].nunique()),
                    "normalized_cohort_weight": total,
                    "mean_predicted": float(np.dot(weight[mask], p[mask]) / total),
                    "observed_rate": float(np.dot(weight[mask], y[mask]) / total),
                }
            )
        result[model.upper()] = {
            "participant_weighted_log_loss": logloss,
            "calibration": calibration,
            "participant_mean_prediction_observed_Spearman": rho,
        }
    return {
        "scope": "secondary_descriptive_held_participant_CV; no recalibration of forecasts",
        "log_loss_probability_clip": 1e-12,
        "reliability_bins": "10 fixed equal-width probability bins; participant-equal transition weights",
        "rank_unit": "participant mean predicted versus observed session success; no naive trial-level P value",
        "models": result,
    }, curves
