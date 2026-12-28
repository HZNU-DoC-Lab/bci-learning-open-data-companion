import numpy as np
from sklearn.metrics import balanced_accuracy_score

from bci_learning.eeg.reference import compatibility, discrete_readout, drift

TRIAL_FIELDS = {"x", "target", "run", "trial", "channel_ids"}


def evaluate_reference(state, x, labels, runs, design):
    z, margins, predicted = discrete_readout(state, x, labels)
    classes = set(state["classes"])
    if set(labels) != classes:
        raise ValueError("Independent reference evaluation requires all frozen classes")
    score = float(balanced_accuracy_score(labels, predicted))
    blocks = [np.flatnonzero(runs == run) for run in np.unique(runs)]
    rng = np.random.default_rng(design["reliability_seed"])
    draws = []
    if len(blocks) > 1:
        for indices in rng.integers(
            len(blocks), size=(design["reliability_draws"], len(blocks))
        ):
            sampled = np.concatenate([blocks[i] for i in indices])
            if set(labels[sampled]) == classes:
                draws.append(
                    balanced_accuracy_score(labels[sampled], predicted[sampled])
                )
    threshold = 1 / len(classes) + 0.05
    report = {
        "qualified": score >= threshold,
        "balanced_accuracy": score,
        "threshold": threshold,
        "run_bootstrap_ci95": np.quantile(draws, [0.025, 0.975]).tolist()
        if len(draws) > 1
        else None,
        "usable_bootstrap_draws": len(draws),
    }
    rows = [
        {"target": label, "margin": float(value), "features": row.tolist()}
        for label, value, row in zip(labels, margins, z)
    ]
    return rows, report


def matched_features(state, reference, x, target, design):
    z, margins, _ = discrete_readout(state, x, target)
    rng = np.random.default_rng(design["matching_seed"])
    matched = {}
    labels = reference["target"].to_numpy()
    for label in design["classes"]:
        a, b = np.flatnonzero(labels == label), np.flatnonzero(target == label)
        count = min(len(a), len(b))
        if count >= 5:
            matched[label] = (
                rng.choice(a, count, replace=False),
                rng.choice(b, count, replace=False),
            )
    if not matched:
        return {}, {}
    ref_margin = reference["margin"].to_numpy()
    baseline_sd = float(np.std(ref_margin, ddof=1))
    values = compatibility(
        {k: ref_margin[a] for k, (a, _) in matched.items()},
        {k: margins[b] for k, (_, b) in matched.items()},
        0.1,
        baseline_sd=baseline_sd,
    )
    left = np.concatenate([a for a, _ in matched.values()])
    right = np.concatenate([b for _, b in matched.values()])
    ref_z = np.stack(reference["features"])
    unsigned = drift(ref_z[left], z[right], labels[left], target[right])
    return {**values, "baseline_margin_sd": baseline_sd}, {
        **unsigned,
        "C_s": values["C_s"],
    }
