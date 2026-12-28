import datetime
import json
import tempfile
from collections import Counter
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from bci_learning.eeg import sessions as eeg_sessions
from bci_learning.eeg.discrete_reference import evaluate_reference, matched_features
from bci_learning.eeg.outcomes import independent_outcome
from bci_learning.eeg.reference import discrete_state, fit_reference
from bci_learning.eeg.regularisation import select_penalty
from bci_learning.prediction.control_features import (
    RAW_CONTROLS,
    circular_shift,
    reference_readout,
    shuffle_within_run,
)
from bci_learning.prediction.evaluation import (
    B,
    F,
    H,
    compare,
    conditional,
    diagnostics,
    interval,
    nested,
    scores,
)
from bci_learning.prediction.population import secondary_prediction_metrics
from bci_learning.visits.allocation import allocate
from bci_learning.visits.comparisons import analyses

config = json.loads(Path(__file__).with_name("eeg.json").read_text())
cfg = config["config"]
CLASSES = ["left", "right"]


def session(src, development):
    s = int(src.stem.split("_")[-1])
    obj = src
    with tempfile.TemporaryDirectory() as tmp:
        eegpath = Path(tmp) / "lr.h5"
        rows = []
        seen = set()
        with (
            eeg_sessions.read_session(obj, True) as (rate, info, table, cell, meta),
            h5py.File(eegpath, "w") as sig,
        ):
            assert float(rate) == 1000
            day = (
                datetime.datetime.strptime(
                    str(int(meta["date"]))
                    if not isinstance(meta["date"], str)
                    else meta["date"],
                    "%Y%m%d",
                )
                .date()
                .isoformat()
            )
            noise = np.asarray(info["noisechan"]).flatten()
            enc = (
                "logical_mask"
                if len(noise) == 62 and np.isin(noise, [0, 1]).all()
                else "labels"
                if len(noise) and noise.dtype.kind in "USO"
                else "matlab_indices"
            )
            ch, bad = eeg_sessions.source_channels(info, enc)
            for key, val in [("channel_ids", ch), ("noise_channels", bad)]:
                sig.create_dataset(key, data=val, dtype=h5py.string_dtype())
            for i, x in enumerate(table):
                if int(x["tasknumber"]) != 1:
                    continue
                run = int(x["runnumber"])
                target = int(x["targetnumber"])
                key = str(i + 1)
                end = int(x["resultind"])
                rid = (run, int(x["trialnumber"]))
                assert rid not in seen and target in [1, 2]
                seen.add(rid)
                status, value = eeg_sessions.classify(x, target)
                assert status == independent_outcome(x)
                clock = cell("time", i).ravel()
                eeg = cell("data", i)
                assert (
                    eeg.shape == (62, len(clock))
                    and 4000 < end <= len(clock)
                    and np.allclose(
                        clock, np.arange(len(clock)) - 2000, atol=1e-4, rtol=0
                    )
                )
                assert abs(
                    float(x["triallength"]) - (end - 4000) / 1000
                ) <= 0.041 and x["artifact"] in (0, 1)
                sig.create_dataset(key, data=eeg[:, : min(5000, end)])
                rows.append(
                    dict(
                        trial_id=key,
                        task="LR",
                        source_eeg_artifact=bool(x["artifact"]),
                        run=run,
                        target=eeg_sessions.TARGETS[target],
                        hit=value,
                        seconds=float(x["triallength"]),
                    )
                )
        frame = pd.DataFrame(rows)
        fields, status, features = eeg_sessions.trial_features(eegpath, frame, cfg)
        assert fields == config["features"]
        runs = sorted(frame.run.unique())

        def acc(r):
            vals = frame.loc[frame.run == r].groupby("target").hit.mean()
            return float(vals.mean()) if len(vals) == 2 and vals.notna().all() else None

        b = dict(
            session=s,
            date=day,
            n=int(frame.hit.count()),
            k=int(frame.hit.sum()),
            unknown=int(frame.hit.isna().sum()),
            success_first=acc(runs[0]),
            success_last=acc(runs[-1]),
            usable=len(features),
        )
        data = shifted = None
        if features:
            valid = frame.merge(
                pd.DataFrame(features), on="trial_id", validate="one_to_one"
            ).sort_values("run", kind="stable")
            data = (
                np.stack(valid.features),
                valid.target.to_numpy(dtype=str),
                valid.run.to_numpy(dtype=int),
            )

            if development:
                _, _, alt = eeg_sessions.trial_features(
                    eegpath,
                    frame,
                    cfg,
                    transform=lambda x: circular_shift(x, 2000, 2000),
                )
                assert [a["trial_id"] for a in features] == [a["trial_id"] for a in alt]
                shifted = np.stack(
                    valid.drop(columns="features")
                    .merge(pd.DataFrame(alt), on="trial_id", validate="one_to_one")
                    .features
                )
        b.update(
            success=b["k"] / b["n"],
            group=int(meta["MBSRsubject"]),
            count=len(frame),
            seconds=frame.seconds.sum(),
            left=(frame.target == "left").sum(),
            artifact=frame.source_eeg_artifact.sum(),
            missing=len(bad) / len(ch),
            runs=runs,
        )
        b["qc"] = (
            all(
                frame.loc[frame.target == c, "hit"].count() >= 20
                and data is not None
                and sum(data[1] == c) >= 20
                for c in CLASSES
            )
            and len(set(data[2])) >= 2
        )
        return b, data, shifted


def offline_many(cells):
    # Original paired cell rule, with no bootstrap at the single-person step.
    g = pd.DataFrame(cells)
    pairs = []
    for s, b in g.groupby("test_session"):
        same = b[b.train_session == s]
        old = b[(b.train_session < s) & b.verified_calendar_forward].sort_values(
            "train_session"
        )
        if len(same) != 1 or old.empty:
            continue
        f, r, d = old.iloc[0], old.iloc[-1], same.iloc[0]
        assert (
            f.test_trials == r.test_trials == d.test_trials
            and d.same_day_independent_runs
        )
        pairs.append(
            dict(
                session=int(s),
                first=f.balanced_accuracy,
                recent=r.balanced_accuracy,
                same=d.balanced_accuracy,
            )
        )
    return pd.DataFrame(pairs), None, None


def unavailable_inner_class_folds(target, runs, classes):
    if len(np.unique(runs)) < 2:
        return True
    splits = GroupKFold(min(4, len(np.unique(runs)))).split(
        np.empty((len(target), 1)), target, runs
    )
    return any(set(target[ix]) != set(classes) for fold in splits for ix in fold)


def forecast_rows(person, history, *, controls=True):
    """Derive chronological features, optionally adding the development controls."""
    summaries = [x[0] for x in history]
    candidates = [
        i
        for i, (v, a, _) in enumerate(history)
        if v["qc"]
        and len(set(a[2])) >= 3
        and all(sum(a[1] == c) >= 30 for c in CLASSES)
    ]
    ref = None
    fallback = False
    if candidates and sum(v["qc"] for v in summaries) >= 5:
        first = candidates[0]
        v, (x, y, run), _ = history[first]
        runs = v["runs"]
        stop = len(runs) * 2 // 3
        train, test = runs[:stop], runs[stop:]
        tr = np.isin(run, train)
        te = ~tr
        if set(y[tr]) == set(y[te]) == set(CLASSES):
            penalty, _ = select_penalty(
                x[tr], y[tr], run[tr], set(CLASSES), "strongest_regularization"
            )
            if penalty is None:
                if not unavailable_inner_class_folds(y[tr], run[tr], CLASSES):
                    raise ValueError("Reference solver failed")
                fallback = True
                penalty = 0.1

            def build(labels):
                return discrete_state(
                    *fit_reference(x[tr], labels, "discrete", penalty, train, test)
                )

            model = build(y[tr])
            _, quality = evaluate_reference(
                model,
                x[te],
                y[te],
                run[te],
                dict(reliability_seed=20261209, reliability_draws=2000),
            )
            if quality["qualified"]:
                ref = model
    behavior = []
    available = []
    paired = []
    for i in range(1, len(history) - 1):
        prior, b, future = summaries[i - 1 : i + 2]
        row = dict(
            participant=person,
            origin=b["session"],
            next_session=future["session"],
            latest_feature_session=b["session"],
            k=future["k"],
            n=future["n"],
            past_hit_shrunk=(b["k"] + 0.5) / (b["n"] + 1),
            past_hit_change=b["success"] - prior["success"],
            log_practice_minutes=np.log1p(
                sum(v["seconds"] for v in summaries[:i]) / 60
            ),
            last_observed_lag_days=(
                datetime.date.fromisoformat(b["date"])
                - datetime.date.fromisoformat(prior["date"])
            ).days,
            origin_trial_count=b["count"],
            target_left_fraction=b["left"] / b["count"],
            artifact_fraction=b["artifact"] / b["count"],
            source_group=b["group"],
            mean_past_feedback_seconds=b["seconds"] / b["count"],
            missing_channel_fraction=b["missing"],
            retained_eeg_fraction=b["usable"] / b["count"],
        )
        if not controls:
            row["unknown"] = future["unknown"]
        behavior.append(row)
        if ref is None or i <= first or not (b["qc"] and future["qc"]):
            continue
        _, (current, target, origin_runs), shifted = history[i]

        def extract(control=None):
            state = ref
            labels = y[te]
            targets = target
            if control:
                rng = np.random.default_rng(
                    np.random.SeedSequence([20261207, RAW_CONTROLS.index(control), 1])
                )
                if control == "reference_label_shuffle":
                    state = build(shuffle_within_run(y[tr], run[tr], rng))
                elif control == "matched_random_projection":
                    coef = np.array(ref["coefficient"])
                    random = rng.normal(size=coef.shape)
                    state = dict(
                        ref,
                        coefficient=(
                            random * np.linalg.norm(coef) / np.linalg.norm(random)
                        ).tolist(),
                    )
                elif control == "direction_permutation":
                    labels = shuffle_within_run(labels, run[te], rng)
                    targets = shuffle_within_run(target, origin_runs, rng)
            reference = reference_readout(state, x[te], labels)
            return matched_features(
                state,
                reference,
                shifted if control == "temporal_shift" else current,
                targets,
                dict(classes=CLASSES, matching_seed=20261207),
            )[1]

        features = extract()
        if features:
            available.append(dict(row, **features))
        if features and not fallback:
            extra = {c: extract(c)["C_s"] for c in RAW_CONTROLS} if controls else {}
            paired.append(dict(row, **features, **extra))
    return (
        behavior,
        available if len(available) >= 2 else [],
        paired if len(paired) >= 2 else [],
    )


def _cohort(raw):
    from .inventory import sessions

    paths = sessions(raw)
    cohort = []
    for p, files in sorted(paths.items()):
        assert sorted(files) == list(range(1, len(files) + 1))
        with eeg_sessions.read_session(files[1], True) as (_, _, _, _, meta):
            cohort.append(
                dict(
                    participant=p,
                    source_group=int(meta["MBSRsubject"]),
                    n_sessions=len(files),
                )
            )
    _, allocation, _ = allocate(cohort)
    dev = {p for p, r in allocation["assignments"].items() if r == "discovery"}
    sizes = Counter(
        str(c["source_group"]) for c in cohort if c["participant"] not in dev
    )
    assert len(dev) == 42 and sizes == {"0": 10, "1": 10}
    from .recalculation import split_check

    split_check(dev)
    return paths, cohort, dev, sizes


def _history(files, source_group, *, controls, replay=None):
    """Keep only the verified chronological prefix, in source session order."""
    history = []
    forward = True
    for number, file in sorted(files.items()):
        item = session(file, controls)
        v = item[0]
        if v["session"] != number or v["group"] != source_group:
            raise ValueError("Inconsistent session metadata")
        if history and v["date"] < history[-1][0]["date"]:
            forward = False
        if replay is not None:
            replay.append(item)
        elif not forward:
            break
        if forward:
            history.append(item)
    return history


def collect_s5(raw):
    """Collect the four Table S5 inputs locally, without replay or negative controls.

    The unmodified primary development sample excludes default calibrations.
    The reserved comparison permits the prespecified fallback for a missing
    class in the inner folds. No population model is fitted here.
    """
    paths, cohort, dev, _ = _cohort(raw)
    dev_history, dev_primary, reserved_history, reserved_neural = [], [], [], []
    for row in cohort:  # String order of the original participant codes.
        p = row["participant"]
        visits = _history(paths[p], row["source_group"], controls=False)
        if p not in dev and len(visits) < 5:
            continue
        behavior, all_qualified, primary = forecast_rows(p, visits, controls=False)
        if p in dev:
            dev_history.extend(behavior)
            dev_primary.extend(primary)
        elif len(behavior) >= 2:
            reserved_history.extend(behavior)
            reserved_neural.extend(all_qualified)
    return dev_history, dev_primary, reserved_history, reserved_neural


def collect(raw):
    paths, cohort, dev, sizes = _cohort(raw)
    from .eeg.replay import cells_for, schedule

    orders = schedule(dev, paths)
    visits = []
    pairs = []
    beh = []
    wide = []
    primary = []
    for row in cohort:
        p = row["participant"]
        development = p in dev
        alias = p if development else "Z%02d" % sorted(set(paths) - dev).index(p)
        replay = [] if development else None
        history = _history(
            paths[p], row["source_group"], controls=development, replay=replay
        )
        visits.extend(dict(v, participant=alias) for v, _, _ in history)
        cells = cells_for(p, replay, orders) if development else cells_for(p, history)
        if any(c["verified_calendar_forward"] for c in cells):
            pairs.extend(
                dict(r, participant=alias)
                for r in offline_many(cells)[0].to_dict("records")
            )
        if development:
            x, y, z = forecast_rows(p, history)
            beh.extend(x)
            wide.extend(y)
            primary.extend(z)
    return pd.DataFrame(visits), pd.DataFrame(pairs), beh, wide, primary, dev, sizes


def analyse(raw, out, cache=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)

    parts = collect(raw)
    if cache:
        from .recalculation import write_cache

        write_cache(cache, parts)
    summarise(out, parts)


def summarise(out, parts):
    def save(name, results):
        (out / (name + ".json")).write_text(
            json.dumps(results, indent=2, allow_nan=False, default=lambda v: v.tolist())
        )

    v, p, h, a, rows, dev, sizes = parts
    original = v[v.participant.isin(dev)]
    save("development", analyses(original, p[p.participant.isin(dev)]))
    save("expanded", analyses(v, p))
    cv = nested(rows, dict(h=H, b2=B, f=F))
    broad = nested(a, dict(b2=B, f=F))
    save(
        "prediction",
        dict(
            primary=scores(cv, ["pop", "last", "h", "b2", "f"]),
            gain=compare(cv, "b2", "f"),
            history=scores(nested(h, dict(h=H)), ["pop", "last", "h"]),
            sensitivity=compare(broad, "b2", "f"),
            increments=[
                compare(cv, x, y)
                for x, y in zip(["pop", "last", "h", "b2"], ["last", "h", "b2", "f"])
            ],
            diagnostics=secondary_prediction_metrics(cv),
        ),
    )
    save("controls", diagnostics(rows))
    history = original.rename(
        columns={"group": "source_group", "session": "next_session"}
    ).copy()
    history["origin"] = history.next_session - 1
    save("interval", interval(cv, sizes, history))
    save(
        "conditional",
        {mode: conditional(cv, mode) for mode in ("prospective", "retrospective")},
    )
