"""Rebuild simulation summaries from completed JSONL logs, without training."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .design import KEYS, planned_cells, validate
from .effects import effects, held_pairs
from .trajectories import surface

DAILY = (
    "first_day",
    "last_day",
    "worst_day",
    "retained_change",
    "calibration_exposure_seconds",
    "seconds_observed",
    "update_days_followed",
)


def _unique(fields):
    record = dict(fields)
    if len(record) != len(fields):
        raise ValueError("Duplicate JSON field in simulation ledger")
    return record


def validate_daily(finite):
    """Older public ledgers omit all day metrics. Never silently mix formats."""
    if not set(DAILY).intersection(finite.columns):
        return False
    if set(DAILY) - set(finite.columns):
        raise ValueError("Incomplete set of trajectory measures")
    if not np.isfinite(finite[list(DAILY)].to_numpy(float)).all():
        raise ValueError("Missing or nonfinite trajectory endpoint")
    for key in ("first_day", "last_day", "worst_day"):
        x = finite[key]
        if not x.between(0, 1).all() or not np.allclose(x * 50, np.rint(x * 50)):
            raise ValueError("Invalid daily hit fraction")
    if (
        finite.worst_day > finite[["first_day", "last_day"]].min(axis=1)
    ).any() or not np.allclose(
        finite.last_day - finite.first_day, finite.retained_change, atol=1e-12, rtol=0
    ):
        raise ValueError("Inconsistent daily endpoint")
    exposure = finite.calibration_exposure_seconds
    if (
        (exposure < finite.label_episodes * 0.05 - 1e-9)
        | (exposure > finite.label_episodes * 10 + 1e-9)
    ).any():
        raise ValueError("Inconsistent labelled duration")
    if not finite.seconds_observed.between(0.05, 10).all():
        raise ValueError("Duration outside the 50 ms step grid")
    if not (
        finite.update_days_followed.between(0, 29)
        & (finite.map_updates - finite.update_days_followed).isin([0, 1])
    ).all():
        raise ValueError("Inconsistent update-day count")
    for name, eligible, lo, hi in (
        ("seconds_to_hit", finite.successes.gt(0), 0.05, 10),
        ("next_minus_update", finite.update_days_followed.gt(0), -1, 1),
    ):
        if (
            name not in finite
            or not finite[name].notna().eq(eligible).all()
            or not finite.loc[eligible, name].between(lo, hi).all()
        ):
            raise ValueError(f"Inconsistent availability or range of {name}")
    return True


def audit_ledger(path, architecture):
    """Return all rows, the audit record and paired comparisons."""
    path = Path(path)
    rows = []
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for number, line in enumerate(stream, 1):
            digest.update(line)
            row = json.loads(line, object_pairs_hook=_unique)
            if not isinstance(row, dict) or any(
                type(row.get(k)) is not int for k in ("dimension", "seed")
            ):
                raise ValueError(f"Malformed simulation key at line {number}")
            if row.get("status") == "finite":
                for key in (
                    "episodes",
                    "successes",
                    "label_episodes",
                    "map_updates",
                    "net_reward_per_episode",
                ):
                    if type(row.get(key)) not in (float, int) or not np.isfinite(
                        row[key]
                    ):
                        raise ValueError(f"Invalid finite {key} at line {number}")
            rows.append(row)
    ledger = pd.DataFrame(rows)
    finite = validate(ledger, architecture)
    daily = validate_daily(finite)
    failures = ledger[ledger.status == "nonfinite"]
    failure_columns = KEYS + ["role", "reason"]
    failed = (
        []
        if failures.empty
        else failures[failure_columns].sort_values(KEYS).to_dict("records")
    )
    distribution = []
    for keys, g in ledger.groupby(["role", "policy", "ablation"], sort=True):
        distribution.append(
            dict(
                role=keys[0],
                policy=keys[1],
                ablation=keys[2],
                planned=len(g),
                finite=int((g.status == "finite").sum()),
                nonfinite=int((g.status == "nonfinite").sum()),
            )
        )
    audit = dict(
        architecture=architecture,
        ledger_sha256=digest.hexdigest(),
        planned=len(planned_cells(architecture)),
        recorded=len(ledger),
        finite=len(finite),
        nonfinite=len(failures),
        failures=failed,
        counts=distribution,
        day_endpoints=daily,
    )
    comparisons = pd.DataFrame(effects(ledger, allow_recorded_failures=True))
    return ledger, audit, comparisons


def export_audit(path, architecture, out):
    ledger, audit, comparisons = audit_ledger(path, architecture)
    out = Path(out)
    finite = ledger[ledger.status == "finite"]
    pairs = pd.DataFrame(held_pairs(finite, architecture))
    comparisons.to_csv(out / (architecture + "-effects.csv"), index=False)
    pairs.to_csv(out / (architecture + "-paired.csv"), index=False)
    if audit["day_endpoints"]:
        pd.DataFrame(surface(finite)).to_csv(
            out / (architecture + "-trajectories.csv"), index=False
        )
    (out / (architecture + "-audit.json")).write_text(
        json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulation", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for arch in ("matrix", "gru"):
        report = export_audit(args.simulation / (arch + ".jsonl"), arch, args.out)
        print(
            f"{arch}: {report['finite']} finite, {report['nonfinite']} nonfinite, {report['planned']} planned"
        )


if __name__ == "__main__":
    main()
