"""Private local hand-off from recording processing to statistical analysis.

Only development features are used for forecasting. The extra behavioural
and paired replay records are assigned local aliases by the source reader.
"""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .prediction.control_features import RAW_CONTROLS
from .prediction.evaluation import F, H

# Single fingerprint of the complete ordered development split, no identifiers.
SPLIT = "5ec962d7935e4e86049442e5854387bbb2dce203dc7f690d7a7d9d5f2f189622"
KEY = ("participant", "origin", "next_session")


def split_check(dev):
    digest = hashlib.sha256("\n".join(sorted(dev)).encode()).hexdigest()
    if len(set(dev)) != 42 or digest != SPLIT:
        raise ValueError("Expected the original development allocation")


def align(rows, dev, fields, people, count):
    by_key = {}
    for row in rows:
        key = tuple(row[k] for k in KEY)
        person, start, end = key
        if (
            person not in dev
            or end != start + 1
            or row["latest_feature_session"] > start
        ):
            raise ValueError("Non-development participant or invalid forecast time")
        if key in by_key or not 0 <= row["k"] <= row["n"] or row["n"] <= 0:
            raise ValueError("Duplicate transition or invalid trial count")
        if not np.isfinite([row[k] for k in fields]).all():
            raise ValueError("Nonfinite feature")
        by_key[key] = row
    if len(by_key) != count or len({key[0] for key in by_key}) != people:
        raise ValueError("Incomplete transition cohort")
    return by_key


def validate(parts):
    visits, replay, history, broad, primary, dev, sizes = parts
    split_check(dev)
    if sizes != {"0": 10, "1": 10}:
        raise ValueError("Changed allocation strata")
    aliases = {f"Z{i:02d}" for i in range(20)}
    if set(visits.participant) != dev | aliases or len(visits) != 577:
        raise ValueError("Invalid behaviour cohort or alias set")
    index = ["participant", "session"]
    strata = visits.loc[visits.participant.isin(dev), ["participant", "group"]]
    if (
        not strata.group.isin([0, 1]).all()
        or not strata.groupby("participant").group.nunique().eq(1).all()
    ):
        raise ValueError("Changed or missing development strata")
    v = visits.set_index(index, verify_integrity=True)
    o = replay.set_index(index, verify_integrity=True)
    if (
        not o.index.isin(v.index).all()
        or len(o) != 418
        or replay.participant.nunique() != 58
    ):
        raise ValueError("Unexpected replay visits")
    if (
        not np.isfinite(o[["first", "recent", "same"]]).all().all()
        or not (
            (o[["first", "recent", "same"]] >= 0)
            & (o[["first", "recent", "same"]] <= 1)
        )
        .all()
        .all()
    ):
        raise ValueError("Invalid balanced accuracy")
    if (
        (v.n <= 0).any()
        or (v.k < 0).any()
        or (v.k > v.n).any()
        or not np.allclose(v.success, v.k / v.n, atol=1e-12, rtol=0)
    ):
        raise ValueError("Inconsistent hit counts")
    h = align(history, dev, H, 41, 307)
    b = align(broad, dev, F, 28, 174)
    p = align(primary, dev, [*F, *RAW_CONTROLS], 27, 165)
    if not p.keys() <= b.keys() <= h.keys():
        raise ValueError("Analysis cohorts must be nested by transition")
    for (person, start, end), r in h.items():
        key = person, start, end
        future = v.loc[(person, end)]
        prior = v.loc[(person, start)]
        if (r["k"], r["n"]) != (future.k, future.n) or not np.isclose(
            r["past_hit_shrunk"], (prior.k + 0.5) / (prior.n + 1), rtol=0, atol=1e-12
        ):
            raise ValueError("Visit and forecast history mismatch")
        for parent, subset, fields in ((h, b, H), (b, p, F)):
            if key in subset and any(
                parent[key][k] != subset[key][k] for k in (*fields, "k", "n")
            ):
                raise ValueError("Predictors or targets differ on shared transitions")


def write_cache(path, parts):
    """An opt-in, local-only, non-overwriting checkpoint. Never distribute it."""
    validate(parts)
    visits, replay, history, broad, primary, dev, sizes = parts
    fields = [
        "participant",
        "session",
        "success_first",
        "success_last",
        "n",
        "k",
        "success",
        "unknown",
        "group",
    ]
    records = visits[fields].to_dict("records")
    # Only development strata enter interval calibration. Never infer an
    # individual's group from the archived behavioural extension.
    for row in records:
        if row["participant"] not in dev:
            row.pop("group")
    obj = dict(
        visits=records,
        replay=replay[["participant", "session", "first", "recent", "same"]].to_dict(
            "records"
        ),
        history=history,
        broad=broad,
        primary=primary,
        dev=sorted(dev),
        sizes=sizes,
    )
    target = Path(path).resolve()
    if target.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Place the private cache outside the checkout")
    payload = json.dumps(obj, allow_nan=False, default=lambda a: a.tolist()).encode()
    with target.open("xb") as stream:
        target.chmod(0o600)
        stream.write(payload)
    print("Local cache SHA-256", hashlib.sha256(payload).hexdigest())


def run(path, out, digest):
    from .human import summarise
    from .verify import read_json

    source = Path(path)
    payload = source.read_bytes()
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Unexpected private cache SHA-256")
    obj = read_json(source, payload)
    if len(obj["dev"]) != len(set(obj["dev"])):
        raise ValueError("Duplicate development identifier")
    parts = (
        pd.DataFrame(obj["visits"]),
        pd.DataFrame(obj["replay"]),
        obj["history"],
        obj["broad"],
        obj["primary"],
        set(obj["dev"]),
        obj["sizes"],
    )
    validate(parts)
    Path(out).mkdir(parents=True, exist_ok=False)
    summarise(Path(out), parts)
