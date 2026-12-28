from itertools import product

import numpy as np
from scipy.stats import binom

from bci_learning.prediction.precision import (
    expected_losses,
    group_profiles,
    profile_arrays,
)


def summarize(group, crit=None):
    valid = [r for r in group if r["estimable"]]
    d = np.array([r["absolute_difference"] for r in valid])
    lo, hi = np.array([r["absolute_ci95"] for r in valid]).T
    goal = valid[0]["target_population_difference"]
    if any(r["covers"] != bool(a <= goal <= b) for r, a, b in zip(valid, lo, hi)):
        raise ValueError("Coverage mismatch")
    half = (hi - lo) / 2
    if crit is not None:
        lo, hi = d - crit[1] * half, d - crit[0] * half
    cov = float(np.mean((lo <= goal) & (goal <= hi)))
    return dict(
        n=len(valid),
        failures=len(group) - len(valid),
        failure_rate=1 - len(valid) / len(group),
        target=goal,
        bias=float(d.mean() - goal),
        mcse_bias=float(d.std(ddof=1) / np.sqrt(len(d))),
        coverage=cov,
        mcse=float(np.sqrt(cov * (1 - cov) / len(d))),
        width=float(np.mean(hi - lo)),
        median_width=float(np.median(hi - lo)),
        too_low=int(sum(hi < goal)),
        too_high=int(sum(lo > goal)),
        effective_n=float(np.mean([r["paired_participants"] for r in valid])),
    )


def exact(plan, bps):
    # Finite random denominator vs ratio of expectations, conditional on >=2 observed people.
    pools = group_profiles(plan["profiles"], plan["group_sizes"])
    counts = []
    means = []
    for key, profiles in pools.items():
        ds = []
        for f in profiles:
            p, c, r, n, _ = profile_arrays(
                f,
                plan["compatibility_center"],
                plan["compatibility_scale"],
                plan["discovery_logit_difference_projection"],
            )
            if len(n):
                ds.append(
                    expected_losses(p, c, r, plan["effects"][str(bps)]["logit_effect"])[
                        3
                    ].mean()
                )
        m = plan["group_sizes"][key]
        counts.append(binom.pmf(np.arange(m + 1), m, len(ds) / len(profiles)))
        means.append(np.mean(ds))
    mass = num = 0.0
    for ix in product(*[range(len(x)) for x in counts]):
        if sum(ix) < 2:
            continue
        prob = np.prod([a[i] for a, i in zip(counts, ix)])
        num += prob * np.dot(ix, means) / sum(ix)
        mass += prob
    return float(num / mass)
