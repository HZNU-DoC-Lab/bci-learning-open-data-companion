"""Data-free integration checks and published table comparisons."""

import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.io import savemat

from bci_learning.eeg import cross_session as cs
from bci_learning.human import cfg, forecast_rows, offline_many, session
from bci_learning.prediction.evaluation import (
    B,
    F,
    H,
    CONTROL_NAMES,
    diagnostics,
    nested,
    scores,
)
from bci_learning.simulate import protocol, sf, trajectory
from bci_learning.tables import (
    ARCHITECTURES,
    ENDPOINTS,
    OUTCOMES,
    POLICIES,
    required,
    frozen,
)
from bci_learning.visits.allocation import allocate


def test(gru=False):
    rng = np.random.default_rng(401)
    people = [
        dict(participant="S" + str(i + 1), n_sessions=7, source_group=i % 2)
        for i in range(62)
    ]
    assert allocate(people)[1]["role_counts"] == dict(discovery=42, lockbox=20)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "fixture_Session_1.mat"
        trial, data, time = [np.empty(2, dtype=object) for _ in range(3)]
        for i in range(2):
            trial[i] = dict(
                tasknumber=1,
                runnumber=1,
                trialnumber=i + 1,
                targetnumber=i + 1,
                resultind=5000,
                artifact=0,
                triallength=1,
                result=1 if i == 0 else np.nan,
                targethitnumber=1 if i == 0 else np.nan,
            )
            data[i] = rng.normal(size=(62, 5000)).astype("f")
            time[i] = np.arange(5000) - 2000
        savemat(
            path,
            dict(
                BCI=dict(
                    SRATE=1000,
                    chaninfo=dict(
                        label=np.array(cfg["scalp_channels"], dtype=object),
                        noisechan=[],
                    ),
                    metadata=dict(date=20200101, MBSRsubject=0),
                    TrialData=trial,
                    data=data,
                    time=time,
                )
            ),
        )
        b, a, shift = session(path, True)
        assert b["n"] == 2 and b["k"] == 1 and a[0].shape == shift.shape == (2, 16)
        assert session(path, False)[2] is None
    rows = []
    for k in range(6):
        visits = []
        for i in range(6):
            y = np.tile(["left", "right"], 45)
            runs = np.repeat([1, 2, 3], 30)
            x = rng.normal(size=(90, 16))
            x[:, 0] += np.where(y == "left", 3, -3)
            visits.append(
                (
                    dict(
                        qc=True,
                        runs=[1, 2, 3],
                        session=i + 1,
                        date=f"2020-01-0{i + 1}",
                        success=rng.uniform(0.3, 0.7),
                        n=90,
                        k=int(rng.integers(30, 60)),
                        count=90,
                        group=k % 2,
                        seconds=95,
                        left=45,
                        artifact=0,
                        missing=0,
                        usable=90,
                    ),
                    (x, y, runs),
                    x[::-1],
                )
            )
        person = "fixture" + str(k)
        if k == 0:
            cells, _, _ = cs.calculate(
                {j + 1: v[1] for j, v in enumerate(visits)},
                person,
                {str(j + 1): v[0]["date"] for j, v in enumerate(visits)},
            )
            assert len(offline_many(cells)[0]) == 5
        rows.extend(forecast_rows(person, visits)[2])
    assert len(rows) == 24
    predictions = nested(rows, dict(h=H, b2=B, f=F))
    assert scores(predictions, ["h", "b2", "f"])["people"] == 6
    assert len(diagnostics(rows)) == 7
    assert len(protocol()["regimes"]) == 28
    r, t = trajectory("matrix", 2, 0, 0, "fixed")
    assert len(t) == 29
    np.testing.assert_allclose(
        r["net_reward_per_episode"], -9.466264792437661, atol=1e-6
    )
    stub = dict(
        B2_all=dict(
            features=sf.BASE,
            median=[0] * 4,
            mean=[0] * 4,
            scale=[1] * 4,
            coefficient=[0] * 9,
        )
    )
    for arch in ["matrix", "gru"] if gru else ["matrix"]:
        result, _ = trajectory(arch, 2, 0, 0, "learning_aware", stub, steps=50)
        assert result["status"] == "fixture" and result["label_episodes"] <= 10
    print(
        "Passed: synthetic MAT, EEG, replay, grouped prediction, seven controls, simulation and update"
        + (" including GRU" if gru else "")
    )


def ordered(frame, column, labels):
    """Align to the model output order and reject omitted or repeated rows."""
    rows = frame.set_index(column, verify_integrity=True)
    required(rows.index, labels, column)
    return rows.loc[list(labels)].reset_index()


def read_json(path, payload=None):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError(f"{path.name}: duplicate key")
        return obj

    def reject(value):
        raise ValueError(f"{path.name}: invalid number {value}")

    return json.loads(
        path.read_bytes() if payload is None else payload,
        object_pairs_hook=unique,
        parse_constant=reject,
    )


def compare(human=None, simulation=None):
    ref = Path(__file__).resolve().parents[1] / "data" / "figures"

    def table(name):
        return pd.read_csv(frozen(ref / (name + ".csv")))

    def check(a, b):
        np.testing.assert_allclose(a, b, rtol=0, atol=1e-9, equal_nan=False)

    if human:

        def read(k):
            return read_json(Path(human) / (k + ".json"))

        d = read("development")
        for k, val in dict(
            people=42,
            visits=391,
            trials=58649,
            hits=30774,
            unknown=0,
            matched=277,
            all_pairs=349,
            train_pairs=307,
        ).items():
            check(d[k], val)
        check(d["first"]["n"], 40)
        # Note S2.1, original development estimates at printed precision.
        np.testing.assert_allclose(
            [d[k]["mean"] for k in ("change", "vs_first", "vs_recent")],
            [11.57, 5.61, 4.26],
            atol=0.005,
            rtol=0,
            equal_nan=False,
        )

        x = read("expanded")
        p = read("prediction")
        controls = read("controls")
        check(
            [
                x["people"],
                x["visits"],
                x["trials"],
                x["matched"],
                x["change"]["positive"],
            ],
            [62, 577, 86549, 418, 44],
        )
        check(
            [x["all_pairs"], x["train_pairs"], x["hits"], x["unknown"]],
            [515, 453, 44314, 0],
        )
        check(
            ordered(pd.DataFrame(x["attend"]), "visit", range(1, 12))[["mean", "n"]],
            table("visits")[["success", "users"]],
        )
        for r in ordered(table("return"), "endpoint", ENDPOINTS).itertuples():
            for k in ("n", "mean", "lo", "hi", "positive", "negative", "p", "q"):
                check(x[r.endpoint][k], getattr(r, k))
        raw = table("outcomes")
        required(raw.group, OUTCOMES, "outcomes")
        groups = {
            key: ordered(raw[raw.group == key], "label", labels)
            for key, labels in OUTCOMES.items()
        }
        observed = pd.concat([groups[k] for k in ("practice", "replay", "advantage")])
        for k, r in zip(
            [
                "change",
                "all_opening",
                "all_close",
                "first",
                "recent",
                "same",
                "vs_first",
                "vs_recent",
            ],
            observed.itertuples(),
            strict=True,
        ):
            check(
                [x[k][a] for a in ("mean", "lo", "hi", "n")], [r.value, r.lo, r.hi, r.n]
            )
        check(
            [p["primary"]["loss"][k] for k in ["pop", "last", "h", "b2", "f"]],
            groups["loss"].value,
        )

        def gain(obj, r):
            check(
                [
                    obj["population_mean_loss_difference"],
                    *obj["ci95"],
                    obj["participants"],
                ],
                [r.value, r.lo, r.hi, r.n],
            )

        for obj, r in zip(p["increments"], groups["gain"].itertuples(), strict=True):
            gain(obj, r)
            check(obj["transitions"], 165)
        gain(p["gain"], groups["sensitivity"].iloc[0])
        gain(p["sensitivity"], groups["sensitivity"].iloc[-1])
        check(
            [p["primary"]["transitions"], p["sensitivity"]["transitions"]], [165, 174]
        )
        for k, r in zip(
            [
                "blocked_signed_rotation",
                "direction_permutation",
                "matched_random_projection",
                "nuisance_only",
                "reference_label_shuffle",
                "temporal_shift",
                "time_reversed",
            ],
            groups["controls"].itertuples(),
            strict=True,
        ):
            gain(controls[k], r)
            check(controls[k]["transitions"], 165)
        if set(controls) != set(CONTROL_NAMES):
            raise ValueError("Unexpected control identity")
        check(
            [
                p["primary"]["people"],
                p["history"]["people"],
                p["history"]["transitions"],
            ],
            [27, 41, 307],
        )
        check(
            [p["history"]["loss"][k] for k in ("pop", "last", "h")],
            [0.24780722377587036, 0.22560597511657135, 0.2226083772771587],
        )
        # Aggregate secondary diagnostics from the archived development fits.
        models = p["diagnostics"][0]["models"]
        for key, values in {
            "B2": (
                0.6327743608652763,
                0.02208779878830819,
                0.9543767705883117,
                0.9420024420024419,
            ),
            "F": (
                0.6376801073741707,
                0.049234970671819415,
                0.9356860783675739,
                0.9084249084249084,
            ),
        }.items():
            info = models[key]
            if info["calibration"]["estimable"] is not True:
                raise ValueError("Missing calibration fit")
            check(
                [
                    info["participant_weighted_log_loss"],
                    info["calibration"]["intercept"],
                    info["calibration"]["slope"],
                    info["participant_mean_prediction_observed_Spearman"],
                ],
                values,
            )
        slopes = read("conditional")
        # Independent unrounded fitted coefficients and interval endpoints.
        # Half a unit in the last printed decimal for the mixed model only.
        for mode, reference in (
            (
                "prospective",
                [-0.256560741709428, -0.8765425449549502, 0.3634210615360942],
            ),
            (
                "retrospective",
                [-0.436078130077036, -1.075208117114827, 0.2030518569607545],
            ),
        ):
            row = slopes[mode]
            lo, hi = row["practice_slope_ci95"]
            if (
                row["method"] != "random_intercept_and_practice_slope"
                or not lo <= row["practice_slope"] <= hi
            ):
                raise ValueError("Changed mixed model or invalid conditional interval")
            values = np.array([row["practice_slope"], lo, hi])
            np.testing.assert_allclose(
                values, reference, rtol=0, atol=0.0005, equal_nan=False
            )
            print(
                mode,
                "mixed model signed differences vs archive:",
                (values - reference).tolist(),
            )
            if np.any(values.round(3) != np.round(reference, 3)):
                print(mode, "last printed decimal differs; retain original estimates")
        stats = read("interval")
        validation = stats["validation"]
        if (
            set(validation) != {"0", "200", "500", "1000"}
            or stats["passed"] is not False
        ):
            raise ValueError("Interval scenarios or qualification changed")
        check(stats["pooled"], 0.936)
        required(stats["development"], validation.keys(), "calibration scenarios")
        for x in stats["development"].values():
            check([x["n"], x["failures"]], [500, 0])
        for r in ordered(table("diagnostics"), "scenario", (0, 2, 5, 10)).itertuples():
            val = validation[str(int(r.scenario * 100))]
            for key in ("old", "corrected"):
                check([val[key]["n"], val[key]["failures"]], [r.replicates, 0])
                tag = "original" if key == "old" else key
                check(
                    [val[key]["coverage"] * 100, val[key]["width"]],
                    [getattr(r, "coverage_" + tag), getattr(r, "width_" + tag)],
                )
        print(
            "Human figure inputs, denominators, controls and coverage match. "
            "Conditional fits reported separately."
        )
    if simulation:
        policies = table("policy")
        required(policies.architecture, ARCHITECTURES, "policy")
        for row in ordered(
            table("resources"), "architecture", ARCHITECTURES
        ).itertuples():
            from .simulation.audit import audit_ledger

            architecture = row.architecture.lower()
            df, _, comparisons = audit_ledger(
                Path(simulation) / (architecture + ".jsonl"), architecture
            )
            finite = df[df.status == "finite"]
            main = finite.query(
                'role=="held_regime" and policy=="learning_aware" and ablation=="none"'
            )
            check(
                [
                    len(df),
                    len(finite),
                    main.map_updates.mean(),
                    main.label_episodes.mean(),
                ],
                [row.trajectories, row.finite, row.updates, row.labels],
            )
            comp = comparisons.query(
                'stratum=="held_regime" and ablation=="none" and cost_multiplier==1'
            ).set_index("comparator")
            for key, r in zip(
                [
                    "fixed",
                    "performance_triggered",
                    "periodic",
                    "unsigned_drift_triggered",
                    "supervised_daily",
                    "unsupervised_alignment",
                ],
                ordered(
                    policies[policies.architecture == row.architecture],
                    "label",
                    POLICIES,
                ).itertuples(),
                strict=True,
            ):
                check(
                    comp.loc[
                        key,
                        [
                            "mean_delta_net_reward_per_episode",
                            "ci95_low",
                            "ci95_high",
                            "seed_clusters",
                            "paired_units",
                        ],
                    ].astype(float),
                    [r.value, r.lo, r.hi, r.seeds, r.pairs],
                )
            print(row.architecture, "matches published comparisons")
