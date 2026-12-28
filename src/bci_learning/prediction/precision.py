import numpy as np
from scipy.optimize import brentq
from scipy.special import expit, logit, ndtr
from scipy.stats import binom

from bci_learning.prediction.losses import brier

EFFECTS_BPS = (0, 200, 500, 1000)

REPLICATES = 500

BOOTSTRAP_DRAWS = 2000

BOOTSTRAP_SEED = 20261209


def synthetic_units():
    return [
        {
            "analysis_kind": "precision_replicate",
            "effect_bps": effect,
            "replicate": repeat,
        }
        for effect in EFFECTS_BPS
        for repeat in range(1, REPLICATES + 1)
    ]


def group_profiles(profiles, group_sizes):
    pools = {
        key: [row for row in profiles if row["group"] == key] for key in group_sizes
    }
    if (
        not group_sizes
        or set(row["group"] for row in profiles) != set(group_sizes)
        or any(type(n) is not int or n < 1 for n in group_sizes.values())
        or any(not rows for rows in pools.values())
    ):
        raise ValueError(
            "Observed discovery profiles and reviewed group counts must agree"
        )
    return pools


def profile_arrays(profile, center, scale, coefficient):
    origins = profile["origins"]
    observed = [i for i, row in enumerate(origins) if row["paired"]]
    rows = [origins[i] for i in observed]
    if not rows:
        return np.empty(0), np.empty(0), np.empty(0), np.empty(0, dtype=int), observed
    p = np.clip(np.array([row["b2"] for row in rows]), 1e-6, 1 - 1e-6)
    signed = (np.array([row["C_s"] for row in rows]) - center) / scale
    f = np.clip(np.array([row["f"] for row in rows]), 1e-6, 1 - 1e-6)
    logit_residual = logit(f) - logit(p) - coefficient * signed
    n = np.array([row["n"] for row in rows], dtype=int)
    return p, signed, logit_residual, n, observed


def expected_losses(p, signed, residual, amplitude):
    signal = logit(p) + amplitude * signed
    q, forecast = expit(signal), expit(signal + residual)
    baseline = q * (1 - p) ** 2 + (1 - q) * p**2
    return q, forecast, baseline, (p - q) ** 2 - (forecast - q) ** 2


def expected_population(effect, pools, group_sizes, center, scale, coefficient):
    loss_b2, loss_delta, weight = 0.0, 0.0, 0.0
    for group, profiles in pools.items():
        profile_weight = group_sizes[group] / len(profiles)
        for profile in profiles:
            p, signed, residual, _, _ = profile_arrays(
                profile, center, scale, coefficient
            )
            if not len(p):
                continue
            _, _, base, delta = expected_losses(p, signed, residual, effect)
            loss_b2 += profile_weight * float(base.mean())
            loss_delta += profile_weight * float(delta.mean())
            weight += profile_weight
    if not weight or loss_b2 <= 0:
        raise ValueError("No paired discovery profile can inform precision planning")
    return {
        "relative_gain": loss_delta / loss_b2,
        "absolute_loss_difference": loss_delta / weight,
        "baseline_expected_brier": loss_b2 / weight,
        "expected_paired_participants": weight,
    }


def discovery_correlation(profiles):
    successive = []
    for profile in profiles:
        series = {}
        for i, row in enumerate(profile["origins"]):
            if row["paired"]:
                p = float(np.clip(row["b2"], 1e-6, 1 - 1e-6))
                series[i] = (row["k"] - row["n"] * p) / np.sqrt(row["n"] * p * (1 - p))
        successive.extend(
            (value, series[i + 1]) for i, value in series.items() if i + 1 in series
        )
    if len(successive) < 3:
        return None, len(successive)
    arrays = np.array(successive)
    if np.any(arrays.std(axis=0) == 0):
        return None, len(successive)
    return float(np.corrcoef(arrays.T)[0, 1]), len(successive)


def make_plan(profiles, group_sizes, seed, undefined_correlation=None):
    pools = group_profiles(profiles, group_sizes)
    values = [
        row["C_s"]
        for profile in profiles
        for row in profile["origins"]
        if row["paired"]
    ]
    if len(values) < 2 or not np.isfinite(values).all() or np.std(values) == 0:
        raise ValueError(
            "Observed paired compatibility needs variation to inject a precision effect"
        )
    center, scale = float(np.mean(values)), float(np.std(values))
    paired = [
        row for profile in profiles for row in profile["origins"] if row["paired"]
    ]
    logits = logit(np.clip([[row["b2"], row["f"]] for row in paired], 1e-6, 1 - 1e-6))
    signed = (np.asarray(values) - center) / scale
    observed_shift = logits[:, 1] - logits[:, 0]
    coefficient = float(signed @ observed_shift / (signed @ signed))
    if np.allclose(observed_shift - coefficient * signed, 0, rtol=0, atol=1e-10):
        raise ValueError(
            "Observed B2/F prediction differences do not support a nondegenerate precision model"
        )
    measured, pairs = discovery_correlation(profiles)
    rho = measured
    if rho is None:
        if undefined_correlation != "independent_within_participant_reviewed":
            raise ValueError(
                "Empirical residual correlation is not estimable; a reviewed disposition is required"
            )
        rho = 0.0
    bounded = float(np.clip(rho, -0.99, 0.99))
    effects = {}
    for bps in EFFECTS_BPS:
        goal = bps / 10000

        def gain(a):
            return (
                expected_population(a, pools, group_sizes, center, scale, coefficient)[
                    "relative_gain"
                ]
                - goal
            )

        bounds = np.r_[0.0, np.geomspace(0.01, 64, 24)]
        upper = next((index for index, a in enumerate(bounds) if gain(a) >= 0), None)
        if upper is None or upper == 0:
            raise ValueError(
                f"The discovery profiles cannot support the declared precision effect {bps} bps"
            )
        amplitude = float(brentq(gain, bounds[upper - 1], bounds[upper]))
        effects[str(bps)] = {
            "logit_effect": amplitude,
            **expected_population(
                amplitude, pools, group_sizes, center, scale, coefficient
            ),
        }
    return {
        "group_sizes": group_sizes,
        "seed": seed,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "replicates_per_effect": REPLICATES,
        "compatibility_center": center,
        "compatibility_scale": scale,
        "observed_residual_lag1": measured,
        "discovery_logit_difference_projection": coefficient,
        "simulation_residual_lag1": bounded,
        "adjacent_residual_pairs": pairs,
        "correlation_disposition": undefined_correlation,
        "effects": effects,
        "profiles": profiles,
        "method": "stratified_whole_profile_resampling_with_binomial_gaussian_copula",
    }


def simulate(plan, effect_bps, replicate):
    if (
        type(effect_bps) is not int
        or effect_bps not in EFFECTS_BPS
        or type(replicate) is not int
        or not 1 <= replicate <= REPLICATES
    ):
        raise ValueError("Unknown precision effect or replicate")
    rng = np.random.default_rng(
        np.random.SeedSequence([plan["seed"], effect_bps, replicate])
    )
    pools = group_profiles(plan["profiles"], plan["group_sizes"])
    rho = plan["simulation_residual_lag1"]
    effect = plan["effects"][str(effect_bps)]
    results = []
    missing = 0
    for group, pool in sorted(pools.items()):
        for i in rng.integers(len(pool), size=plan["group_sizes"][group]):
            profile = pool[i]
            p, signed, residual, n, positions = profile_arrays(
                profile,
                plan["compatibility_center"],
                plan["compatibility_scale"],
                plan["discovery_logit_difference_projection"],
            )
            missing += len(profile["origins"]) - len(positions)
            if not len(p):
                continue
            q, forecast, _, _ = expected_losses(
                p, signed, residual, effect["logit_effect"]
            )
            path = rng.normal(size=len(profile["origins"]))
            innovation_scale = np.sqrt(1 - rho**2)
            for t in range(1, len(path)):
                path[t] = rho * path[t - 1] + innovation_scale * path[t]
            cdf = np.clip(
                ndtr(path[positions]), np.finfo(float).eps, 1 - np.finfo(float).eps
            )
            k = binom.ppf(cdf, n, q)
            base = brier(k, n, p)
            full = brier(k, n, forecast)
            results.append((float(base.mean()), float((base - full).mean())))
    receipt = {
        "effect_bps": effect_bps,
        "replicate": replicate,
        "target_population_difference": effect["absolute_loss_difference"],
        "sampled_participants": sum(plan["group_sizes"].values()),
        "paired_participants": len(results),
        "unpaired_origins": missing,
    }
    if len(results) < 2:
        return {
            **receipt,
            "estimable": False,
            "reason": "fewer_than_two_paired_profiles",
        }
    base, delta = np.array(results).T
    bootstrap = np.random.default_rng(BOOTSTRAP_SEED)
    index = bootstrap.integers(len(delta), size=(BOOTSTRAP_DRAWS, len(delta)))
    low, high = np.quantile(delta[index].mean(axis=1), [0.025, 0.975])
    target = effect["absolute_loss_difference"]
    return {
        **receipt,
        "estimable": True,
        "absolute_difference": float(delta.mean()),
        "relative_gain": float(delta.mean() / base.mean()) if base.mean() > 0 else None,
        "absolute_ci95": [float(low), float(high)],
        "covers": bool(low <= target <= high),
        "detects_positive": bool(low > 0),
    }


def aggregate(plan, rows):
    expected = {(unit["effect_bps"], unit["replicate"]) for unit in synthetic_units()}
    received = {(row["effect_bps"], row["replicate"]) for row in rows}
    if len(rows) != len(received) or received != expected:
        raise ValueError(
            "Precision summary requires all 500 units per effect exactly once"
        )
    results = []
    for effect in EFFECTS_BPS:
        subset = [row for row in rows if row["effect_bps"] == effect]
        valid = [row for row in subset if row["estimable"]]
        target = plan["effects"][str(effect)]["absolute_loss_difference"]
        if any(row["target_population_difference"] != target for row in subset):
            raise ValueError(
                "Precision unit did not use the declared population loss difference"
            )
        results.append(
            {
                "effect_bps": effect,
                "replicates": REPLICATES,
                "estimable": len(valid),
                "nonestimable": REPLICATES - len(valid),
                "target_absolute_difference": target,
                "coverage": float(np.mean([row["covers"] for row in valid]))
                if valid
                else None,
                "detects_positive_fraction": float(
                    np.mean([row["detects_positive"] for row in valid])
                )
                if valid
                else None,
                "median_interval_half_width": float(
                    np.median(
                        [
                            (row["absolute_ci95"][1] - row["absolute_ci95"][0]) / 2
                            for row in valid
                        ]
                    )
                )
                if valid
                else None,
            }
        )
    return {
        "scope": "pre_freeze_planning_only",
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "effects": results,
    }
