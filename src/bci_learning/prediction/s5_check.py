"""Check an aggregate Table S5 export against the paper and an optional reference.

The published targets below are transcribed from Note S3.3 and Table S5.
They are independent of the analysis code. No participant-level data are used.
"""

import csv
import math
from pathlib import Path

KEYS = ("analysis", "baseline", "model")
COUNTS = (
    "participants",
    "transitions",
    "known_trials",
    "unknown_trials",
    "improved",
    "worse",
    "tied",
)
ESTIMATES = (
    "baseline_loss",
    "model_loss",
    "absolute_gain",
    "lower_conditional_95",
    "upper_conditional_95",
    "relative_gain_percent",
)
OMISSIONS = ("min_gain_omit_one", "max_gain_omit_one")
FIELDS = KEYS + COUNTS + ESTIMATES + OMISSIONS

# People, transitions, improved, then estimates in ESTIMATES order.
# Relative changes are signed gains in percent. Positive means lower loss.
PUBLISHED = {
    ("History vs training mean", "mean", "H"): (
        19,
        144,
        13,
        0.25433,
        0.23025,
        0.02408,
        0.01029,
        0.03961,
        9.47,
    ),
    ("History vs most recent", "last", "H"): (
        19,
        144,
        11,
        0.23195,
        0.23025,
        0.00170,
        -0.00127,
        0.00480,
        0.73,
    ),
    ("Direction beyond drift", "B2", "F"): (
        10,
        73,
        2,
        0.24671,
        0.24693,
        -0.00022,
        -0.00046,
        0.00003,
        -0.09,
    ),
}


def _validate(row, target):
    counts = tuple(row[name] for name in ("participants", "transitions", "improved"))
    if counts != target[:3]:
        raise ValueError("Table S5 people, transitions or improved counts differ")
    for name, value in zip(ESTIMATES, target[3:], strict=True):
        digits = 2 if name == "relative_gain_percent" else 5
        if round(row[name], digits) != value:
            raise ValueError(f"Table S5 published estimate differs: {name}")

    people, pairs, improved = counts
    if improved + row["worse"] + row["tied"] != people:
        raise ValueError("Invalid partition of participants by improvement")
    # Six scheduled horizontal runs of 25 trials. At most one outcome is
    # unavailable across the 577 visits (86,549 known outcomes, Note S2.1).
    known, unknown = row["known_trials"], row["unknown_trials"]
    if not 150 * pairs - 1 <= known <= known + unknown <= 150 * pairs:
        raise ValueError("Inconsistent trial denominators")

    gain = row["absolute_gain"]
    if not math.isclose(
        row["baseline_loss"] - row["model_loss"], gain, rel_tol=0, abs_tol=1e-12
    ):
        raise ValueError("Absolute gain is inconsistent with the Brier losses")
    if not math.isclose(
        100 * gain / row["baseline_loss"],
        row["relative_gain_percent"],
        rel_tol=0,
        abs_tol=1e-9,
    ):
        raise ValueError("Relative gain is inconsistent with the Brier losses")

    # Leaving one person out of a participant mean bounded by [-1, 1]
    # implies bounds on the omitted person's gain.
    lo, hi = row["min_gain_omit_one"], row["max_gain_omit_one"]
    smallest = people * gain - (people - 1) * hi
    largest = people * gain - (people - 1) * lo
    if not (lo <= gain <= hi and -1 - 1e-12 <= smallest <= largest <= 1 + 1e-12):
        raise ValueError("Invalid leave-one-participant-out bounds")
    if largest <= 0 or (smallest < 0) != bool(row["worse"]):
        raise ValueError("Leave-one-participant-out range contradicts sign counts")


def _read(path):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        csv_rows = csv.reader(f, strict=True)
        header = next(csv_rows, [])
        if len(header) != len(FIELDS) or set(header) != set(FIELDS):
            raise ValueError("Missing, duplicate or unexpected Table S5 column")
        for cells in csv_rows:
            if len(cells) != len(header):
                raise ValueError("Incorrect number of Table S5 fields")
            row = dict(zip(header, cells))
            key = tuple(row[name] for name in KEYS)
            if key not in PUBLISHED or key in rows:
                raise ValueError("Duplicate or unknown Table S5 comparison")
            for name in COUNTS:
                if not row[name].isascii() or not row[name].isdigit():
                    raise ValueError(f"Invalid count in {name}")
                row[name] = int(row[name])
            for name in ESTIMATES + OMISSIONS:
                row[name] = float(row[name])
                if not math.isfinite(row[name]):
                    raise ValueError(f"Non-finite value in {name}")
            _validate(row, PUBLISHED[key])
            rows[key] = row

    if rows.keys() != PUBLISHED.keys():
        raise ValueError("Incomplete Table S5")
    mean, last, neural = [rows[key] for key in PUBLISHED]
    if any(
        mean[k] != last[k] for k in ("known_trials", "unknown_trials", "model_loss")
    ):
        raise ValueError("Different samples or estimates for the shared history model")
    if any(neural[k] > mean[k] for k in ("known_trials", "unknown_trials")):
        raise ValueError("Neural trial counts exceed the history sample")
    extra_trials = sum(mean[k] - neural[k] for k in ("known_trials", "unknown_trials"))
    if extra_trials > 150 * (mean["transitions"] - neural["transitions"]):
        raise ValueError("Impossible trial denominator for nested samples")
    return rows


def compare(directory, reference=None):
    """Check paper precision, then all fields if given an independent CSV."""
    path = Path(directory) / "table-s5.csv"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular table-s5.csv")
    rows = _read(path)
    if reference is None:
        print(
            "Table S5: all three contrasts match the paper at reported precision. "
            "No full-precision reference supplied."
        )
        return

    ref = Path(reference)
    if not ref.is_file() or ref.samefile(path):
        raise ValueError("Supply a separate, independently frozen Table S5 CSV")
    frozen = _read(ref)
    for key, row in rows.items():
        for name in FIELDS:
            a, b = row[name], frozen[key][name]
            if name in KEYS + COUNTS:
                match = a == b
            else:
                match = math.isclose(a, b, rel_tol=0, abs_tol=1e-9)
            if not match:
                raise ValueError(f"Reference mismatch for {key[0]} in {name}")
    print(
        "Table S5: matched the paper and all 54 fields of the supplied reference "
        "(absolute tolerance 1e-9 for estimates)."
    )
