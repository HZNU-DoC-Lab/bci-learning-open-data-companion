"""Marginal binomial mixed models and participant-level fallback for S1."""

from itertools import product

import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy.optimize import minimize
from scipy.special import expit, logsumexp


def fixed_design(frame, columns):
    raw = frame[columns].to_numpy(dtype=float)
    if not np.isfinite(raw).all():
        raise ValueError(
            "Trajectory covariates must be observed or explicitly excluded"
        )
    center = raw.mean(axis=0)
    scale = raw.std(axis=0)
    keep = []
    present = np.ones((len(raw), 1))
    for j in range(len(columns)):
        if scale[j] == 0:
            continue
        column = (raw[:, j] - center[j]) / scale[j]
        expanded = np.column_stack((present, column))
        if np.linalg.matrix_rank(expanded) > present.shape[1]:
            keep.append(j)
            present = expanded
    return present, {
        "columns": ["intercept", *[columns[j] for j in keep]],
        "mean": center[keep].tolist(),
        "scale": scale[keep].tolist(),
        "aliased_or_constant": [
            columns[j] for j in range(len(columns)) if j not in keep
        ],
    }


def grid(dim, order):
    positions, weights = hermgauss(order)
    nodes = np.array(list(product(positions, repeat=dim)))
    log_weights = np.sum(np.array(list(product(np.log(weights), repeat=dim))), axis=1)
    return nodes, log_weights + np.sum(nodes**2, axis=1)


def mode_and_precision(offset, effects, hits, counts):
    u = np.zeros(effects.shape[1])
    eye = np.eye(len(u))

    def objective(value):
        eta = offset + effects @ value
        return hits @ eta - counts @ np.logaddexp(0, eta) - 0.5 * np.dot(value, value)

    for _ in range(55):
        p = expit(offset + effects @ u)
        score = effects.T @ (hits - counts * p) - u
        precision = eye + effects.T @ ((counts * p * (1 - p))[:, None] * effects)
        step = np.linalg.solve(precision, score)
        if np.linalg.norm(step, ord=np.inf) < 1e-7:
            return u, np.linalg.cholesky(precision)
        old = objective(u)
        while objective(u + step) < old and np.linalg.norm(step, ord=np.inf) > 1e-8:
            step *= 0.5
        u += step
    raise FloatingPointError("Conditional random-effect mode did not converge")


def integral(offset, effects, hits, counts, nodes, log_weights):
    mode, chol = mode_and_precision(offset, effects, hits, counts)
    draws = mode + np.sqrt(2) * np.linalg.solve(chol.T, nodes.T).T
    eta = offset[:, None] + effects @ draws.T
    log_density = (
        hits @ eta - counts @ np.logaddexp(0, eta) - 0.5 * np.sum(draws**2, axis=1)
    )
    return float(
        logsumexp(log_density + log_weights)
        - np.log(np.diag(chol)).sum()
        - 0.5 * len(mode) * np.log(np.pi)
    )


def information_covariance(objective, center):
    step = 1e-3 * np.maximum(1, np.abs(center))
    directions = np.diag(step)
    info = np.empty((len(center), len(center)))
    baseline = objective(center)
    for i, di in enumerate(directions):
        info[i, i] = (
            objective(center + di) + objective(center - di) - 2 * baseline
        ) / step[i] ** 2
        for j, dj in enumerate(directions[:i]):
            info[i, j] = info[j, i] = (
                objective(center + di + dj)
                - objective(center + di - dj)
                - objective(center - di + dj)
                + objective(center - di - dj)
            ) / (4 * step[i] * step[j])
    if not np.isfinite(info).all() or np.linalg.eigvalsh(info)[0] <= 0:
        return None
    return np.linalg.inv(info)


def fit_mixed(design, practice, hits, counts, people, weights, dimension, order):
    if dimension == 2:
        random = np.column_stack((np.ones(len(practice)), practice))
        informed = sum(
            np.unique(practice[people == person]).size >= 2
            for person in np.unique(people)
        )
        if informed < 3:
            return {
                "status": "not_identifiable",
                "reason": "fewer_than_three_informative_participant_slopes",
            }
    else:
        random = np.ones((len(people), 1))
    groups = [np.flatnonzero(people == person) for person in np.unique(people)]
    if len(groups) < 3 or not (hits.sum() > 0 and (counts - hits).sum() > 0):
        return {
            "status": "not_identifiable",
            "reason": "insufficient_participants_or_outcome_variation",
        }
    nodes, log_weights = grid(dimension, order)
    p = design.shape[1]

    def unpack(values):
        positive = np.exp(values[p : p + dimension])
        chol = np.diag(positive)
        if dimension == 2:
            chol[1, 0] = values[-1]
        return chol

    def likelihood(params):
        effects = random @ unpack(params)
        eta = design @ params[:p]
        try:
            return -sum(
                integral(
                    eta[ix],
                    effects[ix],
                    hits[ix] * weights[ix],
                    counts[ix] * weights[ix],
                    nodes,
                    log_weights,
                )
                for ix in groups
            )
        except (FloatingPointError, np.linalg.LinAlgError):
            return 1e100

    covariance_parameters = [-0.7] * dimension + ([0.0] if dimension == 2 else [])
    bounds = (
        [(None, None)] * p
        + [(-8.0, 4.0)] * dimension
        + ([(-20.0, 20.0)] if dimension == 2 else [])
    )
    solution = minimize(
        likelihood,
        np.r_[np.zeros(p), covariance_parameters],
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": 250, "ftol": 1e-9, "gtol": 2e-4},
    )
    if not solution.success or not np.isfinite(solution.fun) or solution.fun >= 1e90:
        return {
            "status": "failed",
            "reason": "marginal_likelihood_optimizer",
            "detail": str(solution.message),
        }
    fixed = solution.x[:p]
    cholesky = unpack(solution.x)
    covariance = cholesky @ cholesky.T
    variances = np.linalg.eigvalsh(covariance)
    singular = variances[0] < 1e-5 or variances[0] / variances[-1] < 1e-5
    boundary = bool(singular or np.any(solution.x[p : p + dimension] >= 3.999))
    information = None if boundary else information_covariance(likelihood, solution.x)
    return {
        "status": "singular" if boundary else "converged",
        "fixed": fixed.tolist(),
        "fixed_standard_error": None
        if information is None
        else np.sqrt(information.diagonal()[:p]).tolist(),
        "random_covariance": covariance.tolist(),
        "negative_marginal_log_likelihood": float(solution.fun),
        "optimizer_iterations": int(solution.nit),
        "quadrature_nodes_per_dimension": order,
    }


def participant_fallback(frame, practice, weight_column, seed, draws):
    estimates = []
    absent = []
    for person, rows in frame.groupby("participant"):
        visits = rows.groupby(["session", practice], as_index=False).agg(
            k=("k", "sum"), n=("n", "sum")
        )
        if weight_column:
            visits = visits.merge(
                rows[["session", weight_column]].drop_duplicates(),
                on="session",
                validate="one_to_one",
            )
        x, k, n = (visits[key].to_numpy(dtype=float) for key in (practice, "k", "n"))
        w = (
            np.ones(len(visits))
            if not weight_column
            else visits[weight_column].to_numpy(dtype=float)
        )
        if np.unique(x).size < 2:
            absent.append(person)
            continue
        logit_rate = np.log((k + 0.5) / (n - k + 0.5))
        design = np.column_stack((np.ones(len(x)), x))
        scale = np.sqrt(n * w)
        slope = np.linalg.lstsq(
            design * scale[:, None], logit_rate * scale, rcond=None
        )[0][1]
        estimates.append({"participant": person, "practice_slope": float(slope)})
    if not estimates:
        return {
            "status": "not_estimable",
            "participant_slopes": [],
            "participants_without_slope": absent,
        }
    slopes = np.array([row["practice_slope"] for row in estimates])
    ci = None
    if len(slopes) > 1:
        rng = np.random.default_rng(seed)
        replicates = rng.choice(slopes, size=(draws, len(slopes))).mean(axis=1)
        ci = np.quantile(replicates, [0.025, 0.975]).tolist()
    return {
        "status": "converged",
        "method": "participant_slopes_cluster_bootstrap",
        "practice_slope": float(slopes.mean()),
        "practice_slope_ci95": ci,
        "participant_slopes": estimates,
        "participants_without_slope": absent,
        "bootstrap_seed": seed,
        "bootstrap_draws": draws,
    }


def estimate(
    frame,
    *,
    practice,
    covariates,
    order,
    seed,
    draws,
    weight_column=None,
    extra_columns=(),
):
    if frame.empty:
        return {"status": "not_estimable", "reason": "no_observed_outcome_rows"}
    columns = [practice, *extra_columns, *covariates]
    design, ident = fixed_design(frame, columns)
    if practice not in ident["columns"]:
        return {
            "status": "not_estimable",
            "reason": "no_identifiable_practice_variation",
            "fixed_design": ident,
        }
    standardized = design[:, ident["columns"].index(practice)]
    hits = frame["k"].to_numpy(dtype=float)
    counts = frame["n"].to_numpy(dtype=float)
    people = frame["participant"].to_numpy(dtype=str)
    weights = (
        np.ones(len(frame))
        if weight_column is None
        else frame[weight_column].to_numpy(dtype=float)
    )
    attempts = []
    for dimension in (2, 1):
        step = fit_mixed(
            design, standardized, hits, counts, people, weights, dimension, order
        )
        label = (
            "random_intercept_and_practice_slope"
            if dimension == 2
            else "random_intercept"
        )
        attempts.append({"model": label, **step})
        if step["status"] == "converged":
            idx = ident["columns"].index(practice)
            error = step["fixed_standard_error"]
            slope = step["fixed"][idx] / ident["scale"][0]
            radius = None if error is None else 1.96 * error[idx] / ident["scale"][0]
            return {
                "status": "converged",
                "method": label,
                "fixed_design": ident,
                "attempts": attempts,
                "practice_slope": slope,
                "practice_slope_ci95": None
                if radius is None
                else [slope - radius, slope + radius],
                "observed_participants": len(np.unique(people)),
                "observed_trials": int(counts.sum()),
            }
    fallback = participant_fallback(frame, practice, weight_column, seed, draws)
    return {
        **fallback,
        "fixed_design": ident,
        "attempts": attempts,
        "observed_participants": len(np.unique(people)),
        "observed_trials": int(counts.sum()),
    }
