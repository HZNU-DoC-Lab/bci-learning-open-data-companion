"""Summarise the original day and episode logs while they are still in memory."""

import numpy as np

from .effects import interval

OUTCOMES = (
    "success",
    "worst_day",
    "last_day",
    "retained_change",
    "seconds_to_hit",
    "seconds_observed",
    "next_minus_update",
    "updates",
    "labeled",
    "calibration_exposure_seconds",
)


def day_metrics(trace, history):
    if len(trace) != 1500 or len(history) != 30:
        raise ValueError("Expected 30 days of 50 episodes")
    if any(r["episode"] != i or r["day"] != 1 + i // 50 for i, r in enumerate(trace)):
        raise ValueError("Episode identity or day order differs")
    if any(h["day"] != i + 1 for i, h in enumerate(history)):
        raise ValueError("Incorrect machine day order")
    outcomes = np.asarray([r["success"] for r in trace]).reshape(30, 50)
    rates = outcomes.mean(axis=1)
    if not np.isin(outcomes, [0, 1]).all() or not np.allclose(
        rates, [h["success"] for h in history]
    ):
        raise ValueError("Episode outcomes disagree with day records")
    labels = np.diff([0] + [h["labels_used"] for h in history])
    updates = np.diff([0] + [h["updates"] for h in history])
    if not (
        np.isin(labels, range(11)).all()
        and labels.sum() <= 50
        and np.isin(updates, [0, 1]).all()
    ):
        raise ValueError("Inconsistent daily budget or update counts")
    steps = np.asarray([r["steps"] for r in trace]).reshape(30, 50)
    if not np.isin(steps, range(1, 201)).all():
        raise ValueError("Episode duration outside the 50 ms step grid")
    duration = steps * 0.05
    changes = np.diff(rates)[updates[:-1] > 0]
    # A duration proxy for the labelled end-of-day episodes, not annotation time.
    exposure = sum(duration[i, -int(n) :].sum() for i, n in enumerate(labels) if n)
    return dict(
        first_day=float(rates[0]),
        last_day=float(rates[-1]),
        worst_day=float(rates.min()),
        retained_change=float(rates[-1] - rates[0]),
        seconds_observed=float(duration.mean()),
        seconds_to_hit=float(duration[outcomes == 1].mean())
        if outcomes.any()
        else None,
        update_days_followed=len(changes),
        next_minus_update=float(changes.mean()) if len(changes) else None,
        calibration_exposure_seconds=float(exposure),
    )


def surface(finite):
    """Pair finite seeds within each setting and dimension, not across settings."""
    frame = finite.copy()
    frame["success"] = frame.successes / 1500
    frame["updates"] = frame.map_updates
    frame["labeled"] = frame.label_episodes
    for (regime, role, dimension), g in frame.groupby(["regime", "role", "dimension"]):
        aware = g[(g.policy == "learning_aware") & (g.ablation == "none")].set_index(
            "seed"
        )
        for (policy, ablation), other in g.groupby(["policy", "ablation"]):
            other = other.set_index("seed")
            for key in OUTCOMES:
                if key not in frame:
                    continue
                delta = (aware[key] - other[key]).dropna().sort_index().to_numpy()
                # Preserve the original descriptive percentile output for n=1.
                # A degenerate interval has no between-seed uncertainty information.
                lo, hi = (float(delta[0]),) * 2 if len(delta) == 1 else interval(delta)
                yield dict(
                    regime=regime,
                    role=role,
                    dimension=dimension,
                    policy=policy,
                    ablation=ablation,
                    outcome=key,
                    policy_mean=other[key].mean(),
                    n=len(delta),
                    mean=float(delta.mean()) if len(delta) else None,
                    lo=lo,
                    hi=hi,
                )
