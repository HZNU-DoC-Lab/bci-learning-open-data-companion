"""Verify the planned simulation cells before any finite-run filtering."""

import itertools

import numpy as np

from .calibration import protocol
from .tasks import ALL_POLICIES

ABLATIONS = (
    "none",
    "without_signed",
    "without_prediction_trigger",
    "without_preservation",
)
KEYS = ["dimension", "seed", "regime", "policy", "ablation"]
ROLES = {r["regime"]: r["role"] for r in protocol()["regimes"]}
RANGES = {
    "episodes": (1500, 1500),
    "successes": (0, 1500),
    "label_episodes": (0, 50),
    "map_updates": (0, 30),
}


def variants(architecture):
    if architecture not in ("matrix", "gru"):
        raise ValueError("Expected matrix or gru")
    return [(p, "none") for p in ALL_POLICIES] + (
        [("learning_aware", a) for a in ABLATIONS[1:]]
        if architecture == "matrix"
        else []
    )


def planned_cells(architecture):
    return {
        (d, s, r, p, a)
        for d, s, r, (p, a) in itertools.product(
            (2, 4), range(30), ROLES, variants(architecture)
        )
    }


def validate(frame, architecture, *, legacy=False):
    """Require the Cartesian design even when some runs diverged.

    The early matrix CSV had only complete rows, with a success fraction
    instead of counts. Never infer numerical divergence from a missing row.
    """
    required = {
        *KEYS,
        "role",
        "net_reward_per_episode",
        "label_episodes",
        "map_updates",
    }
    if not legacy:
        required.update(("architecture", "status", "initial_state_sha256", *RANGES))
    if required - set(frame.columns):
        raise ValueError(
            f"Missing simulation columns: {sorted(required - set(frame.columns))}"
        )
    if "architecture" in frame and not frame.architecture.eq(architecture).all():
        raise ValueError("Mixed or incorrect architecture")
    if frame.duplicated(KEYS).any():
        raise ValueError("Duplicate simulation cell")
    if "task_id" in frame and (
        frame.task_id.isna().any() or frame.task_id.duplicated().any()
    ):
        raise ValueError("Invalid task identity")
    expected = planned_cells(architecture)
    actual = set(frame[KEYS].itertuples(index=False, name=None))
    if expected != actual:
        raise ValueError(
            f"Simulation design differs: missing {len(expected - actual)}, extra {len(actual - expected)}"
        )
    if not frame.regime.map(ROLES).eq(frame.role).all():
        raise ValueError("Regime role differs from the protocol")
    if "status" in frame:
        if not frame.status.isin(("finite", "nonfinite")).all():
            raise ValueError("Incomplete or technical failure in ledger")
        failed = frame[frame.status == "nonfinite"]
        if not failed.empty:
            if (
                "reason" not in failed
                or not failed.reason.fillna("")
                .str.contains(r"non[- ]?finite|diverg|overflow|nan\b", case=False)
                .all()
            ):
                raise ValueError("Missing numerical failure explanation")
            if (
                failed[["net_reward_per_episode", "label_episodes", "map_updates"]]
                .notna()
                .any()
                .any()
            ):
                raise ValueError("Nonfinite row contains completed outcomes")
            if (
                "episode" in failed
                and not failed.episode.dropna().between(0, 1499).all()
            ):
                raise ValueError("Failure episode outside the horizon")
        valid = frame[frame.status == "finite"]
    else:
        valid = frame
    if not np.isfinite(valid.net_reward_per_episode.to_numpy(dtype=float)).all():
        raise ValueError("Invalid finite net reward")
    for key, (lo, hi) in RANGES.items():
        if key not in valid and legacy:
            continue
        x = valid[key]
        if not (x.between(lo, hi) & x.mod(1).eq(0)).all():
            raise ValueError(f"Invalid {key}")
    if "initial_state_sha256" in valid:
        if (
            not valid.initial_state_sha256.astype(str)
            .str.fullmatch("[a-f0-9]{64}")
            .all()
        ):
            raise ValueError("Missing or malformed initial state digest")
        paired = frame.dropna(subset=["initial_state_sha256"])
        groups = paired.groupby(["dimension", "seed"]).initial_state_sha256
        if (groups.nunique() != 1).any() or groups.first().duplicated().any():
            raise ValueError("Unpaired initial state or reused seed calibration")
    labels, updates = valid.label_episodes, valid.map_updates
    fixed = valid.policy == "fixed"
    align = valid.policy == "unsupervised_alignment"
    if ((fixed & updates.ne(0)) | ((fixed | align) & labels.ne(0))).any():
        raise ValueError("Invalid fixed or unlabelled policy cost")
    if ((valid.policy == "periodic") & ((updates != 5) | (labels != 50))).any() or (
        (valid.policy == "supervised_daily") & ((updates != 30) | (labels != 50))
    ).any():
        raise ValueError("Incorrect scheduled update budget")
    triggered = valid.policy.isin(("performance_triggered", "unsigned_drift_triggered"))
    adaptive = valid.policy == "learning_aware"
    if (
        (triggered & (labels != 10 * updates))
        | (adaptive & ((labels < 10 * updates) | (labels % 10 != 0)))
    ).any():
        raise ValueError("Inconsistent label and map counts")
    return valid
