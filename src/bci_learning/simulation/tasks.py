import numpy as np

BASE_POLICIES = (
    "fixed",
    "periodic",
    "performance_triggered",
    "unsigned_drift_triggered",
    "supervised_daily",
    "unsupervised_alignment",
)

ALL_POLICIES = (*BASE_POLICIES, "learning_aware")

LEVELS = {
    "learning_rate": [0.0, 0.001, 0.01, 0.05],
    "rotation_per_day": [0.0, 0.002, 0.01],
    "gain_log_sd": [0.0, 0.005, 0.02],
    "dropout": [0.0, 0.05, 0.2],
    "noise_sd": [0.01, 0.05],
}


def goal(rng, dimension):
    if dimension == 2:
        angle = float(rng.integers(8)) * np.pi / 4
        return np.array([np.cos(angle), np.sin(angle)]), np.ones(2, dtype=bool)
    active = np.ones(4, dtype=bool)
    if rng.random() < 0.5:
        active[:2] = rng.random() < 0.5
        active[2:] = ~active[:2]
    target = np.zeros(4)
    for start in [0, 2]:
        if active[start]:
            angle = float(rng.integers(8)) * np.pi / 4
            target[start : start + 2] = [np.cos(angle), np.sin(angle)]
    return target, active
