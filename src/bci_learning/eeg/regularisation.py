import numpy as np
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import GroupKFold

from bci_learning.eeg.reference import fit_reference

PENALTIES = (0.01, 0.1, 1.0, 10.0)

NEURAL = ("C_s", "D_mean", "D_cov")


def select_penalty(x, target, runs, classes, tie_policy):
    grouped = np.unique(runs)
    if len(grouped) < 2:
        return None, []
    splits = list(GroupKFold(min(4, len(grouped))).split(x, target, runs))
    if any(set(target[i]) != classes for fold in splits for i in fold):
        return None, []
    scores = []
    for penalty in PENALTIES:
        accuracies = []
        for train, valid in splits:
            scaler, model = fit_reference(
                x[train], target[train], "discrete", penalty, runs[train], runs[valid]
            )
            if np.any(model.n_iter_ >= model.max_iter):
                break
            accuracies.append(
                float(
                    balanced_accuracy_score(
                        target[valid], model.predict(scaler.transform(x[valid]))
                    )
                )
            )
        if len(accuracies) == len(splits):
            scores.append(
                {
                    "penalty": penalty,
                    "mean_balanced_accuracy": float(np.mean(accuracies)),
                    "fold_balanced_accuracy": accuracies,
                }
            )
    if not scores:
        return None, []
    best = max(row["mean_balanced_accuracy"] for row in scores)
    winners = [
        row["penalty"] for row in scores if row["mean_balanced_accuracy"] == best
    ]
    if len(winners) > 1 and tie_policy != "strongest_regularization":
        return None, scores
    return min(winners), scores
