"""Convert study-specific source records into the private inputs to screening.

Only the three derived CSVs are for local analysis. Do not publish them.
"""

import argparse
import io
import re
import tarfile
import zipfile
from pathlib import Path

import pandas as pd

from .screening import COHORTS, _require, _schedule


def _csv(file, names):
    return pd.read_csv(
        file, usecols=names.split(), encoding="utf-8-sig", float_precision="round_trip"
    )


def d6_units(file):
    """Trial-level runData export to first/last common LR visit accuracy."""
    t = _csv(
        file,
        "participant source_cohort source_group session run trial_ordinal0 task_type target_label online_acc",
    )
    t = t.loc[t.source_cohort.isin(COHORTS)].copy()
    keys = ["participant", "session", "run"]
    _require(
        not t[keys + ["trial_ordinal0"]].isna().any().any()
        and not t.duplicated(keys + ["trial_ordinal0"]).any(),
        "Invalid D6 trial key",
    )
    _require(
        t.groupby("participant").source_cohort.nunique().eq(1).all(),
        "Inconsistent cohort",
    )
    _require(t.online_acc.dropna().between(0, 1).all(), "Invalid D6 accuracy")
    t = t[t.source_group.eq(t.source_cohort)].copy()
    _require(
        t.groupby(keys).task_type.nunique(dropna=False).eq(1).all(),
        "Mixed tasks within run",
    )
    # The first two source labels differ between acquisition systems.
    eligible = t.task_type.isin(["BCI2000_LR", "1D"])
    labels_ok = (
        t.target_label.isna()
        | (t.task_type.eq("BCI2000_LR") & t.target_label.isin([1, 2]))
        | (t.task_type.eq("1D") & t.target_label.isin([0, 1]))
    )
    valid = labels_ok.groupby([t[k] for k in keys]).transform("all")
    t = t.loc[eligible & valid & t.online_acc.notna()].copy()
    t["session"] = pd.to_numeric(t.session)
    common = set.intersection(
        *(set(t.loc[t.source_cohort.eq(k), "session"]) for k in COHORTS)
    )
    _require(sorted(common) == [1, 2], "Expected common LR visits 1 and 2")
    first, last = min(common), max(common)
    rows = []
    for (person, cohort), g in t.groupby(["participant", "source_cohort"]):
        x, y = g[g.session == first], g[g.session == last]
        if (
            x.empty
            or y.empty
            or set(x.target_label.dropna()) != set(y.target_label.dropna())
        ):
            continue
        rows.append(
            dict(
                participant=person,
                source_cohort=cohort,
                task_stratum="LR",
                first_shared_session=first,
                last_shared_session=last,
                first_online_accuracy=float(x.online_acc.mean()),
                last_online_accuracy=float(y.online_acc.mean()),
                first_trials=len(x),
                last_trials=len(y),
            )
        )
    _require(
        bool(rows)
        and pd.Series([r["source_cohort"] for r in rows]).value_counts().to_dict()
        == COHORTS,
        "Incomplete D6 pairs",
    )
    return pd.DataFrame(rows)


def d7_pairs(file):
    """Read only the tracker and behavioural trial regressors from the source ZIP."""
    runs = []
    with zipfile.ZipFile(file) as ar:
        files = [
            n
            for n in ar.namelist()
            if "__MACOSX" not in n and not Path(n).name.startswith("._")
        ]
        trackers = [n for n in files if Path(n).name == "session_tracker.csv"]
        _require(len(trackers) == 1, "Expected one D7 tracker")
        with ar.open(trackers[0]) as stream:
            tracker = _csv(
                stream, "subject_ID simulated wmp_session omp_session"
            ).set_index("subject_ID", verify_integrity=True)
        for name in sorted(files):
            if not name.endswith("_trial_regressors.csv"):
                continue
            match = re.search(
                r"(avatarRT_sub_\d+)/ses[_-](\d+)/.*run[_-](\d+)_trial_regressors.csv$",
                name,
            )
            _require(match is not None, "Unrecognized D7 run path")
            p, s, r = match.groups()
            s, r = int(s), int(r)
            _require(p in tracker.index, "Untracked D7 participant")
            if s == 1 or tracker.loc[p, "simulated"] != 0:
                continue
            with ar.open(name) as stream:
                trials = _csv(stream, "trial perturbation brain_control startTR endTR")
            if trials.empty:
                continue
            _require(
                not trials.trial.duplicated().any()
                and trials.trial.notna().all()
                and (trials.startTR.ge(1) & trials.endTR.ge(trials.startTR)).all(),
                "Invalid D7 trial identity or timing",
            )
            cond = trials.perturbation.dropna().unique()
            if len(cond) != 1 or cond[0] not in ("WMP", "OMP"):
                continue
            k = cond[0]
            runs.append(
                dict(
                    participant=p,
                    session=s,
                    run=r,
                    condition=k,
                    verified=(s == tracker.loc[p, k.lower() + "_session"]),
                    value=trials.brain_control.mean(),
                )
            )
    _require(bool(runs), "Missing D7 runs")
    f = pd.DataFrame(runs)
    _require(
        not f.duplicated(["participant", "session", "run"]).any()
        and f.participant.nunique() == 18,
        "Duplicate or incomplete D7 runs",
    )
    rows = []
    for p, g in f.groupby("participant"):
        # Do not relabel an observed conflict using the tracker.
        if not g.verified.all():
            continue
        row = {"participant": p, "source_order_verified_by_tracker": True}
        for c in ("WMP", "OMP"):
            a = g[g.condition == c].sort_values("run")
            if len(a) < 2 or a.session.nunique() != 1:
                break
            row[c + "_session"] = int(a.session.iloc[0])
            row[c + "_early"] = a.value.iloc[0]
            row[c + "_late"] = a.value.iloc[-1]
        else:
            row["WMP_after_OMP"] = row["WMP_session"] > row["OMP_session"]
            rows.append(row)
    _require(
        len(rows) == 17 and pd.DataFrame(rows).notna().all().all(),
        "Incomplete D7 endpoints",
    )
    return pd.DataFrame(rows)


def _terminal_counts(stream):
    """One observed transition to a terminal state per active attempt."""
    col = _csv(stream, "state").state
    states = pd.to_numeric(col.astype(str).str.strip().str.strip("[]"))
    _require(states.isin([0, 1, 2, 3]).all(), "Unrecognized D9 task state")
    ended = states.ge(2) & states.shift(1).isin([0, 1])
    return int(ended.sum()), int((ended & states.eq(2)).sum())


def _read_d9(file):
    """Stream selected task-state columns and index matching decoder names only."""
    records = {}
    files = []
    archive = {"fileobj": file} if hasattr(file, "read") else {"name": file}
    with tarfile.open(mode="r:gz", **archive) as ar:
        for member in ar:
            name = member.name
            if (
                not member.isfile()
                or "/T5/raw_data/" not in "/" + name
                or Path(name).name.startswith("._")
            ):
                continue
            if "/Data/Decoders/Fitts/" in name and name.endswith(".mat"):
                files.append(name)
            elif "/Data/TaskData/FittsTask/" in name and name.endswith(".csv"):
                m = re.search(
                    r"/t5\.(\d{4}\.\d{2}\.\d{2})/Data/TaskData/FittsTask/(\d{4}-\d{2}-\d{2})_block_(\d+)\.csv$",
                    name,
                )
                _require(
                    m is not None and m[1].replace(".", "-") == m[2],
                    "Unrecognized D9 day/block",
                )
                key = (m[2], int(m[3]))
                _require(key not in records, "Duplicate D9 block")
                with ar.extractfile(member) as stream:
                    records[key] = _terminal_counts(io.BytesIO(stream.read()))
    return records, files


def _blocks(records, files):
    days = sorted({d for d, _ in records})
    _require(
        len(days) == 11 and len(records) == 97, "Expected eleven days and 97 blocks"
    )
    schedule = {(days[5 + i], b): (k, r) for i, b, k, r in _schedule()}
    _require(schedule.keys() <= records.keys(), "Missing experimental block")
    previous = {}
    rows = []
    for (day, block), (n, hits) in sorted(records.items()):
        _require(n > 0 and 0 <= hits <= n, "Invalid D9 attempts")
        method, i = schedule.get((day, block), ("other", None))
        matches = 0
        if i is not None:
            initial = method == "stale" or day == days[5] or (day == days[6] and i == 0)
            origin, b = (days[5], 3) if initial else previous[method]
            typ = (
                "stabilized"
                if method == "FA"
                else ("supervised" if initial else "PRIT")
            )
            suffix = f"/t5.{day.replace('-', '.')}/Data/Decoders/Fitts/{origin}_block_{b}_decoder_{typ}.mat"
            matches = sum(path.endswith(suffix) for path in files)
            _require(matches == 1, "Missing or ambiguous D9 protocol file")
            if (
                method != "stale"
                and day > days[5]
                and (
                    schedule.get((day, block + 3), (None, None))[0] == method
                    or (day == days[7] and block == 9)
                )
            ):
                previous[method] = (day, block)
        rows.append(
            dict(
                day=days.index(day) + 1,
                block=block,
                method=method,
                round=i,
                n=n,
                hits=hits,
                fraction=hits / n,
                protocol=matches == 1,
                matching_files=matches,
                verified_deployment=False,
            )
        )
    return pd.DataFrame(rows)


def d9_blocks(file):
    return _blocks(*_read_d9(file))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--d6", type=Path, help="Trial-level CSV export from the runData files"
    )
    parser.add_argument("--d7", type=Path, help="Source avatarRT ZIP")
    parser.add_argument("--d9", type=Path, help="Source PRIT tar.gz")
    parser.add_argument(
        "--out", type=Path, required=True, help="Private output directory"
    )
    args = parser.parse_args()
    if not any((args.d6, args.d7, args.d9)):
        parser.error("Choose at least one source")
    args.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    for source, transform, name in (
        (args.d6, d6_units, "D6_units.csv"),
        (args.d7, d7_pairs, "D7_paired_recovery.csv"),
        (args.d9, d9_blocks, "blocks.csv"),
    ):
        if source is not None:
            result = transform(source)
            with (args.out / name).open("x", encoding="utf8", newline="") as stream:
                result.to_csv(stream, index=False)
            print(f"{name}: {len(result)} rows in private output")


if __name__ == "__main__":
    main()
