"""Read the published tables without loading EEG files or fitting models."""

import csv
import hashlib
from math import isclose, isfinite
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]

# Pins from the original release, independent of any local rerun or archive manifest.
FIGURE_INPUTS = {
    "diagnostics.csv": "8b112d7a722a6d7c2514f22171e863b3e96a6c1210de3817b3d0ed0e6a48b5df",
    "key-estimates.csv": "6aa102dd86b3b9d2dd4370f3f8e9a343a2320456eb7b71126dc04771f7ad4c2f",
    "outcomes.csv": "cd531399f76911aed36ebb837974f851567e0ad3f37f200ee4e6c2c086109742",
    "policy.csv": "c2f2d8d55d25cf1d263fe4ad52c90fd5f4ae813fc5fd83ae0130721939c2f60e",
    "resources.csv": "52e03ebfbb2d8fb7d3d883e01e22f11d9745df121bc8d5ca27dea610c6d8ef11",
    "return.csv": "1325016bf526f047ae3706e42ff2f64caeec1aae624298c06fad289a80c60ccb",
    "sample.csv": "6f669c59de1897c880144e0c6c27291e49fbed89602c9d7be8796d3344497c74",
    "visits.csv": "6fe89c00ee7b0dea0ab2f0185ab8011f6c07fa4f470a5e71c0e7bcfd6d75ee61",
}


def frozen(path):
    if (
        hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        != FIGURE_INPUTS[path.name]
    ):
        raise ValueError(f"{path.name}: expected the original published table")
    return path


# The evaluation code returns these contrasts in this order.
OUTCOMES = {
    "practice": ("Last vs first", "Start vs prior start", "Start vs prior end"),
    "replay": ("Initial", "Most recent prior", "Same day"),
    "advantage": ("Over initial", "Over most recent"),
    "loss": (
        "Training mean",
        "Previous visit",
        "History + quality",
        "Add magnitude",
        "Add direction",
    ),
    "gain": (
        "Previous visit",
        "History + quality",
        "Drift magnitude",
        "Signed direction",
    ),
    "sensitivity": ("Primary", "Broader set"),
    "controls": (
        "Blocked rotation",
        "Permutation",
        "Random projection",
        "Nuisance only",
        "Shuffled labels",
        "Time shift",
        "Time reversal",
    ),
}
ARCHITECTURES = ("Matrix", "GRU")
POLICIES = (
    "Fixed",
    "Performance trigger",
    "Periodic",
    "Drift trigger",
    "Daily supervised",
    "Unsupervised alignment",
)
EXPLORATORY = ("all_slope", "train_opening", "train_close", "train_slope")
ENDPOINTS = ("all_opening", "all_close", *EXPLORATORY)


def indexed(path, *fields):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.DictReader(src, strict=True)
        if not reader.fieldnames or len(reader.fieldnames) != len(
            set(reader.fieldnames)
        ):
            raise ValueError(f"{path.name}: missing or duplicate column names")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name}: wrong number of fields")
            key = tuple(row[k] for k in fields)
            if key in rows or not all(key):
                raise ValueError(f"{path.name}: duplicate or empty key {key}")
            rows[key] = row
    if not rows:
        raise ValueError(f"Empty table: {path.name}")
    return rows


def required(rows, expected, name):
    difference = set(rows).symmetric_difference(expected)
    if difference:
        raise ValueError(f"{name}: missing or unexpected keys {sorted(difference)}")


def check_value(metric, actual, reference):
    if not isfinite(actual) or not isclose(
        actual, reference, rel_tol=1e-5, abs_tol=1e-7
    ):
        raise ValueError(f"{metric}: calculated {actual}, expected {reference}")


def summary(root=ROOT):
    """Recompute the same eleven estimates as analyse.R, leaving all files intact."""
    data = root / "data" / "figures"
    sample = indexed(data / "sample.csv", "label")
    visits = indexed(data / "visits.csv", "visit")
    outcomes = indexed(data / "outcomes.csv", "group", "label")
    returns = indexed(data / "return.csv", "endpoint")
    resources = indexed(data / "resources.csv", "architecture")
    policy = indexed(data / "policy.csv", "architecture", "label")
    diagnostics = indexed(data / "diagnostics.csv", "scenario")

    required(
        sample,
        [
            (k,)
            for k in (
                "Online success",
                "Offline replay",
                "Forecast cohort",
                "Primary forecast",
                "Improved",
                "Reserved",
            )
        ],
        "sample",
    )
    required(visits, [(str(i),) for i in range(1, 12)], "visits")
    required(
        outcomes, [(g, k) for g, labels in OUTCOMES.items() for k in labels], "outcomes"
    )
    required(returns, [(k,) for k in ENDPOINTS], "return")
    required(resources, [(a,) for a in ARCHITECTURES], "resources")
    required(policy, [(a, k) for a in ARCHITECTURES for k in POLICIES], "policy")
    required(diagnostics, [(k,) for k in ("0", "2", "5", "10")], "diagnostics")

    def count(label):
        return int(sample[label,]["n"])

    def value(group, label):
        return float(outcomes[group, label]["value"])

    def coverage(kind):
        return fmean(
            [float(r["coverage_" + kind]) for r in diagnostics.values()],
            weights=[int(r["replicates"]) for r in diagnostics.values()],
        )

    people = count("Online success")
    total = sum(int(row["users"]) for row in visits.values())
    if people != count("Reserved") + count("Forecast cohort") or people != int(
        visits["1",]["users"]
    ):
        raise ValueError("Cohort counts disagree")
    # Benjamini–Hochberg within the four exploratory return contrasts only.
    ordered = sorted(EXPLORATORY, key=lambda k: float(returns[k,]["p"]))
    adjusted = {}
    q = 1.0
    for rank, key in reversed(list(enumerate(ordered, 1))):
        raw = float(returns[key,]["p"])
        if not 0 <= raw <= 1:
            raise ValueError(f"Invalid P value for {key}")
        q = min(q, raw * len(ordered) / rank)
        check_value(key, q, float(returns[key,]["q"]))
        adjusted[key] = q

    gru = resources["GRU",]
    estimates = {
        "visits": total,
        "pairs": total - people,
        "improved_percent": 100 * count("Improved") / people,
        "history_reduction_pct": 100
        * (1 - value("loss", "History + quality") / value("loss", "Training mean")),
        "direction_increase_pct": 100
        * (value("loss", "Add direction") / value("loss", "Add magnitude") - 1),
        "replay_vs_initial_pp": value("replay", "Same day")
        - value("replay", "Initial"),
        "replay_vs_recent_pp": value("replay", "Same day")
        - value("replay", "Most recent prior"),
        "original_coverage_pct": coverage("original"),
        "corrected_coverage_pct": coverage("corrected"),
        "nonfinite_gru": int(gru["trajectories"]) - int(gru["finite"]),
        "training_slope_adjusted_p": adjusted["train_slope"],
    }
    reference = indexed(data / "key-estimates.csv", "metric")
    required(reference, [(k,) for k in estimates], "key estimates")
    for key, val in estimates.items():
        check_value(key, val, float(reference[key,]["value"]))
    for name in FIGURE_INPUTS:
        frozen(data / name)
    return estimates
