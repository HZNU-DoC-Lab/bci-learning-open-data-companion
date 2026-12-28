import numpy as np


def brier(k, n, p):
    k, n, p = np.broadcast_arrays(k, n, p)
    if not (np.isfinite(k).all() and np.isfinite(n).all() and np.isfinite(p).all()):
        raise ValueError("Nonfinite trial counts or predictions")
    if (
        (n <= 0) | (k < 0) | (k > n) | (p < 0) | (p > 1) | (k % 1 != 0) | (n % 1 != 0)
    ).any():
        raise ValueError("Invalid binomial counts or probabilities")
    return (k * (1 - p) ** 2 + (n - k) * p**2) / n


def paired_primary(rows, conditional_slope):
    if not np.isfinite(conditional_slope):
        raise ValueError("The secondary conditional slope is required")
    keys = set()
    participants = {}
    for row in rows:
        key = (row["participant"], row["origin"], row["next_session"])
        if key in keys or row["origin"] >= row["next_session"]:
            raise ValueError(f"Duplicate or non-forward transition: {key}")
        keys.add(key)
        losses = brier(row["k"], row["n"], [row["b2"], row["f"]])
        participants.setdefault(row["participant"], []).append(losses)
    if not participants:
        raise ValueError("No paired transitions")
    per_person = {
        key: np.mean(values, axis=0) for key, values in sorted(participants.items())
    }
    losses = np.array(list(per_person.values()))
    baseline, full = losses.mean(axis=0)
    delta = losses[:, 0] - losses[:, 1]
    rng = np.random.default_rng(20261209)
    samples = rng.integers(len(delta), size=(2000, len(delta)))
    low, high = np.quantile(delta[samples].mean(axis=1), [0.025, 0.975])
    gain = float((baseline - full) / baseline) if baseline > 0 else None
    return {
        "n_participants": len(delta),
        "n_transitions": len(keys),
        "b2": float(baseline),
        "f": float(full),
        "relative_gain": gain,
        "difference_ci95": [float(low), float(high)],
        "deltas": {
            key: float(value[0] - value[1]) for key, value in per_person.items()
        },
        "meets_loss_and_direction_rule": bool(
            gain is not None and gain >= 0.05 and low > 0 and conditional_slope > 0
        ),
    }
