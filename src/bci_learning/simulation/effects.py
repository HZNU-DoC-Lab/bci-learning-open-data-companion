"""Paired net reward and held-setting summaries with intact seed clusters."""

import numpy as np

from .design import ROLES, validate, variants


def interval(values):
    if len(values) < 2:
        return None, None
    draws = np.random.default_rng(20261209).integers(
        len(values), size=(2000, len(values))
    )
    return tuple(
        float(x) for x in np.quantile(values[draws].mean(axis=1), [0.025, 0.975])
    )


def matched_policies(finite, architecture):
    index = ["regime", "dimension", "seed"]
    treat = finite[(finite.policy == "learning_aware") & (finite.ablation == "none")]
    for p, a in sorted(variants(architecture)):
        if p == "learning_aware" and a == "none":
            continue
        comp = finite[(finite.policy == p) & (finite.ablation == a)]
        matched = treat.merge(
            comp, on=index, suffixes=("_F", "_B"), validate="one_to_one"
        )
        yield p, a, matched


def complete_groups(paired, regimes):
    g = paired[paired.regime.isin(regimes)]
    # Both dimensions in EVERY planned regime must be present on both sides.
    expected = 2 * len(regimes)
    counts = g.groupby("seed").size().reindex(range(30), fill_value=0)
    excluded = list(counts[counts != expected].index)
    return g[~g.seed.isin(excluded)], excluded, 30 * expected - len(g)


def effects(frame, multipliers=(0.5, 1.0, 2.0), allow_recorded_failures=False):
    """Retain nonfinite records in the input. Missing rows are never failures."""
    if "architecture" in frame:
        if frame.empty:
            raise ValueError("Missing simulation ledger")
        arch = frame.architecture.iloc[0]
    else:
        arch = "matrix"
    finite = validate(frame, arch, legacy="architecture" not in frame)
    if len(finite) != len(frame) and not allow_recorded_failures:
        raise ValueError(
            "Numerical divergence present; request finite-pair summaries explicitly"
        )
    roles = {
        k: [r for r, v in ROLES.items() if v == k] for k in sorted(set(ROLES.values()))
    }
    strata = [("role", k, rs) for k, rs in roles.items()] + [
        ("regime", r, [r]) for r in sorted(ROLES)
    ]
    source = finite.copy()
    source["cost"] = (0.01 * source.label_episodes + 0.05 * source.map_updates) / 1500
    results = []
    for p, a, paired in matched_policies(source, arch):
        for kind, label, regimes in strata:
            g, excluded, missing = complete_groups(paired, regimes)
            cluster = g.groupby("seed", sort=True)[
                [
                    "net_reward_per_episode_F",
                    "net_reward_per_episode_B",
                    "cost_F",
                    "cost_B",
                ]
            ].mean()
            for multiplier in multipliers:
                # Start from net reward; restore or subtract only the cost difference.
                values = (
                    (
                        cluster.net_reward_per_episode_F
                        - cluster.net_reward_per_episode_B
                    )
                    + (1.0 - multiplier) * (cluster.cost_F - cluster.cost_B)
                ).to_numpy()
                lo, hi = interval(values)
                results.append(
                    dict(
                        cost_multiplier=float(multiplier),
                        stratum_kind=kind,
                        stratum=label,
                        comparator=p,
                        ablation=a,
                        mean_delta_net_reward_per_episode=float(values.mean())
                        if len(values)
                        else None,
                        ci95_low=lo,
                        ci95_high=hi,
                        seed_clusters=len(values),
                        paired_units=len(g),
                        planned_seed_clusters=30,
                        planned_paired_units=60 * len(regimes),
                        excluded_seed_clusters=excluded,
                        missing_paired_units=missing,
                        excluded_incomplete_cluster_pairs=60 * len(regimes)
                        - missing
                        - len(g),
                        interpretation="conditional on complete finite planned cells"
                        if excluded
                        else "complete planned seed clusters",
                        bootstrap_draws=2000 if len(values) > 1 else 0,
                        bootstrap_seed=20261209,
                        role="exploratory simulation",
                    )
                )
    return sorted(
        results,
        key=lambda x: (
            x["cost_multiplier"],
            x["comparator"],
            x["ablation"],
            x["stratum_kind"] != "role",
            x["stratum"],
        ),
    )


def held_pairs(finite, architecture):
    """Descriptive matched outcomes from trajectories, using the same exclusion rule."""
    source = finite.copy()
    source["success"] = source.successes / 1500
    source["updates"] = source.map_updates
    source["labeled"] = source.label_episodes
    metrics = [
        "success",
        "first_day",
        "last_day",
        "worst_day",
        "retained_change",
        "labeled",
        "updates",
        "calibration_exposure_seconds",
    ]
    regimes = [k for k, v in ROLES.items() if v == "held_regime"]
    for policy, ablation, paired in matched_policies(source, architecture):
        g, excluded, missing = complete_groups(paired, regimes)
        for metric in metrics:
            if metric not in source:  # Older ledgers did not save day endpoints.
                continue
            aware, other = g[metric + "_F"], g[metric + "_B"]
            values = (aware - other).groupby(g.seed).mean().to_numpy()
            lo, hi = interval(values)
            yield dict(
                architecture=architecture,
                comparator=policy,
                ablation=ablation,
                outcome=metric,
                seeds=30 - len(excluded),
                pairs=len(g),
                aware=aware.mean(),
                other=other.mean(),
                difference=(aware - other).mean(),
                ci95_low=lo,
                ci95_high=hi,
                excluded_seeds=excluded,
                missing_pairs=missing,
            )
