"""Table S3 exploratory contrasts from three locally supplied intermediate CSVs.

Use the original masked participant order within each cohort for the seeded
resamples. No intermediate records or individual estimates enter the output.
"""

import csv
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261209
DRAWS = 2000
COHORTS = {"BCI2000Control": 8, "JointLearning": 15, "TactileControl": 8}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _interval(values):
    x = np.asarray(values, dtype=float)
    _require(len(x) > 1 and np.isfinite(x).all(), "Invalid resampling units")
    boot = np.random.default_rng(SEED).choice(x, (DRAWS, len(x))).mean(axis=1)
    low, high = np.quantile(boot, [0.025, 0.975])
    return dict(n=len(x), mean=float(x.mean()), lo=float(low), hi=float(high))


def _unique_people(frame):
    p = frame.participant
    _require(
        p.notna().all() and not p.duplicated().any(), "Missing or duplicate participant"
    )


def _d6(frame):
    """Predict visit 2 using visit 1, excluding self from the peer mean."""
    _unique_people(frame)
    _require(
        frame.source_cohort.value_counts(dropna=False).to_dict() == COHORTS
        and frame.task_stratum.eq("LR").all()
        and frame.first_shared_session.eq(1).all()
        and frame.last_shared_session.eq(2).all(),
        "Expected the original three cohorts and ordered LR visits",
    )
    x, y = frame.first_online_accuracy, frame.last_online_accuracy
    _require((x.between(0, 1) & y.between(0, 1)).all(), "Invalid D6 fractions")
    pieces = []
    for cohort, g in frame.sort_values("participant").groupby("source_cohort"):
        x, y = g.first_online_accuracy, g.last_online_accuracy
        others = (x.sum() - x) / (len(x) - 1)
        pieces.append(
            pd.DataFrame(dict(cohort=cohort, own=(x - y) ** 2, peers=(others - y) ** 2))
        )
    scores = pd.concat(pieces, ignore_index=True)
    results = {}
    for name, g in [("all", scores), *scores.groupby("cohort")]:
        results[name] = dict(
            own_mse=float(g.own.mean()),
            others_mse=float(g.peers.mean()),
            **_interval(g.peers - g.own),
        )
    return dict(
        endpoint="Window accuracy under assistance. Peer MSE minus personal MSE.",
        unit="participant",
        cohorts=results,
        limit="No withdrawal test or transfer to online target hits.",
    )


def _d7(frame):
    """Difference of within-person changes from first to last perturbation run."""
    _unique_people(frame)
    g = frame.sort_values("participant")
    _require(
        len(g) == 17
        and g.source_order_verified_by_tracker.eq(True).all()
        and (
            (g.WMP_session.eq(3) & g.OMP_session.eq(4))
            | (g.WMP_session.eq(4) & g.OMP_session.eq(3))
        ).all()
        and g.WMP_after_OMP.eq(g.WMP_session > g.OMP_session).all(),
        "Expected 17 tracker-confirmed WMP/OMP pairs",
    )
    for field in ("WMP_early", "WMP_late", "OMP_early", "OMP_late"):
        _require(g[field].between(0, 1).all(), "Invalid D7 BrainControl fraction")
    w = g.WMP_late - g.WMP_early
    o = g.OMP_late - g.OMP_early
    x = (w - o).to_numpy(float)
    n = len(x)
    codes = np.arange(2**n, dtype=np.uint32)[:, None]
    signs = 2 * ((codes >> np.arange(n, dtype=np.uint32)) & 1).astype(float) - 1
    null = signs @ x / n
    p = float(np.mean(np.abs(null) >= abs(x.mean()) - 1e-14))
    return dict(
        endpoint="WMP minus OMP recovery in BrainControl percentage points.",
        unit="paired participant",
        recovery_pp=_interval(x * 100),
        exact_patterns=len(null),
        two_sided_sign_flip_p=p,
        holm_p=p,
        family="One estimable perturbation contrast under sign exchangeability.",
        limit="Only qualified pairs. No prospective neural prediction.",
    )


def _schedule():
    """Original six protocol days. The first day lacks a PRIT arm."""
    for day, rounds in enumerate((2, 3, 4, 4, 4, 4)):
        methods = ("stale", "FA") if day == 0 else ("stale", "PRIT", "FA")
        for i in range(rounds):
            for offset, method in enumerate(methods):
                block = (
                    (6 if day == 0 else 2 if day == 1 else 1)
                    + len(methods) * i
                    + offset
                )
                if day == 2 and block == 12:
                    block = 13
                yield day, block, method, i


def _d9(frame):
    """Changes in hit fraction within each condition and concurrent fixed arm."""
    _require(
        len(frame) == 97
        and frame.day.notna().all()
        and frame.day.nunique() == 11
        and not frame.duplicated(["day", "block"]).any()
        and frame.method.isin(["other", "stale", "PRIT", "FA"]).all(),
        "Expected the original 97 distinct D9 blocks over 11 days",
    )
    n, hits = frame.n, frame.hits
    _require(
        (n.gt(0) & n.mod(1).eq(0) & hits.between(0, n) & hits.mod(1).eq(0)).all()
        and np.allclose(hits / n, frame.fraction, atol=1e-12, rtol=0),
        "Inconsistent D9 block hits or denominators",
    )
    g = frame[frame.method != "other"].sort_values(["day", "block"])
    _require(
        g.protocol.eq(True).all()
        and g.matching_files.eq(1).all()
        and g.verified_deployment.eq(False).all(),
        "Expected file-supported protocol assignments only",
    )
    observed = list(zip(pd.factorize(g.day)[0], g.block, g.method, g["round"]))
    _require(observed == list(_schedule()), "Inconsistent method, block or round order")
    # Omit the two-arm setup day, as in the original protocol comparison.
    pivot = g[g.day != g.day.iloc[0]].pivot(
        index=["day", "round"], columns="method", values="fraction"
    )
    changes = pivot.groupby(level="day").diff().dropna()
    _require(len(changes) == 14, "Incomplete D9 within-day comparisons")
    results = {}
    for arm in ("FA", "PRIT"):
        daily = changes.groupby(level="day").mean()
        results[arm] = dict(
            transitions=len(changes),
            raw_pp=_interval(daily[arm] * 100),
            adjusted_pp=_interval((daily[arm] - daily.stale) * 100),
        )
    return dict(
        endpoint="Within-day change in hit rate in percentage points. Adjusted changes subtract the concurrent stale-arm change.",
        unit="day within one case",
        blocks=len(frame),
        protocol_blocks=len(g),
        hits=int(hits.sum()),
        attempts=int(n.sum()),
        arms=results,
        limit="Protocol contrasts only. Deployment times and causal effects remain unknown.",
    )


def _check(result):
    """Reconcile displayed precision and original supporting aggregate tables."""

    def compare(x, y, tolerance=1e-10):
        _require(np.allclose(x, y, rtol=0, atol=tolerance), "Table S3 discrepancy")

    d6 = result["D6"]["cohorts"]["all"]
    compare(
        [d6["n"], d6["own_mse"], d6["others_mse"], d6["mean"], d6["lo"], d6["hi"]],
        [
            31,
            0.00398969076412,
            0.00603948639679,
            0.00204979563267,
            -0.00119990104782,
            0.00520549455633,
        ],
    )
    d7 = result["D7"]
    compare(d7["holm_p"], 0.095306396484375)
    compare(
        [d7["recovery_pp"][k] for k in ("mean", "lo", "hi")],
        [8.72, -0.74, 18.30],
        0.005,
    )
    d9 = result["D9"]
    compare([d9["attempts"], d9["hits"]], [6190, 5659])
    for arm, expected in (
        (
            "PRIT",
            [
                8.044616673649,
                1.796536796537,
                14.938556067588,
                -0.583645555717,
                -9.280846749474,
                8.782422742035,
            ],
        ),
        (
            "FA",
            [
                -1.124959206138,
                -15.658508158508,
                12.827351375964,
                -9.753221435504,
                -31.919138610567,
                7.181747513667,
            ],
        ),
    ):
        compare(
            [
                d9["arms"][arm][outcome][field]
                for outcome in ("raw_pp", "adjusted_pp")
                for field in ("mean", "lo", "hi")
            ],
            expected,
        )


def run(source, out, check=False):
    """Recompute from intermediate tables. Return and write aggregate data only."""
    source, out = Path(source), Path(out)
    result = dict(
        scope="Table S3 exploratory screening from intermediate records",
        bootstrap=dict(seed=SEED, draws=DRAWS, percentiles=[2.5, 97.5]),
        sha256={},
    )
    for dataset, name, analyze in (
        ("D6", "D6_units.csv", _d6),
        ("D7", "D7_paired_recovery.csv", _d7),
        ("D9", "blocks.csv", _d9),
    ):
        content = (source / name).read_bytes()
        names = next(csv.reader(io.StringIO(content.decode("utf-8-sig"))), [])
        if not names or len(names) != len(set(names)):
            raise ValueError("Missing or duplicate source columns")
        result["sha256"][name] = hashlib.sha256(content).hexdigest()
        result[dataset] = analyze(
            pd.read_csv(io.BytesIO(content), float_precision="round_trip")
        )
    if check:
        _check(result)
    result["checked"] = bool(check)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "screening.json").open("x", encoding="utf8") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result
