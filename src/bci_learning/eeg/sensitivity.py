"""Figure 2 sampling sensitivity. No next-visit forecasting or online scores."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .cross_session import ORIGINAL_SEED
from .replay import replay_draw, schedule
from ..human import _cohort, _history, offline_many
from ..inventory import inventory
from ..visits.comparisons import calc

SEEDS = range(ORIGINAL_SEED, ORIGINAL_SEED + 51)
SCORES = ["first", "recent", "same"]


def participant(person, records, orders, seeds=SEEDS):
    """Keep identical calibration and test visits across draws, or stop."""
    rows = []
    reference = None
    for seed in seeds:
        cells, audit = replay_draw(person, records, orders, seed=seed)
        if any("converge" in item["reason"] for item in audit["excluded"]):
            raise ValueError(f"Solver failure at seed {seed}")
        keys = [(c["train_session"], c["test_session"]) for c in cells]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate replay cell")
        paired = offline_many(cells)[0] if cells else pd.DataFrame()
        if paired.empty:
            if rows:
                raise ValueError("Lost all matched visits")
            return None
        identity = (keys, paired.session.tolist(), audit["equal_budget_per_class"])
        if reference is None:
            reference = identity
            counts = audit["available_per_class"]
        if reference != identity:
            raise ValueError("Replay visits or budgets changed across seeds")
        values = paired[SCORES].mean()
        rows.append(dict(seed=seed, pairs=len(paired), **values.to_dict()))
    return pd.DataFrame(rows), counts


def collect(raw):
    paths, cohort, dev, _ = _cohort(raw)
    orders = schedule(dev, paths)
    for row in cohort:
        person = row["participant"]
        all_records = [] if person in dev else None
        history = _history(paths[person], row["source_group"], controls=False,
                           replay=all_records)
        result = participant(person, all_records if person in dev else history,
                             orders if person in dev else None)
        if result is not None:
            yield result


def summarise(results):
    frames, limits = [], []
    for i, (frame, counts) in enumerate(results):
        if list(frame.seed) != list(SEEDS) or frame.pairs.nunique() != 1:
            raise ValueError("Incomplete, duplicate or unmatched draws")
        values = frame[SCORES].to_numpy()
        if not np.isfinite(values).all() or not ((0 <= values) & (values <= 1)).all():
            raise ValueError("Invalid balanced accuracy")
        frames.append(frame.assign(person=i))
        limits.append({part: min(min(s[part].values()) for s in counts.values())
                       for part in ("fit", "evaluation")})
    if len(frames) != 58 or sum(int(f.pairs.iloc[0]) for f in frames) != 418:
        raise ValueError("Expected 58 people and 418 matched visits")
    data = pd.concat(frames, ignore_index=True)
    for k in ("first", "recent"):
        data["gain_" + k] = data.same - data[k]
    metrics = SCORES + ["gain_first", "gain_recent"]
    draws = data.groupby("seed")[metrics].mean() * 100
    extra = data[data.seed != ORIGINAL_SEED].groupby("person")[metrics]
    means = extra.mean()
    switches = ((extra.min() < -1e-12) & (extra.max() > 1e-12)).sum()
    rows = []
    for k in metrics:
        stats = calc(means[k])
        d = draws.loc[ORIGINAL_SEED + 1:, k]
        rows.append(dict(metric=k, original=draws.loc[ORIGINAL_SEED, k],
                         mean=stats["mean"], lo=stats["lo"], hi=stats["hi"],
                         draw_sd=d.std(), draw_min=d.min(), draw_max=d.max(),
                         positive_draws=int((d > 0).sum()),
                         sign_changes=int(switches[k])))
    budgets = pd.DataFrame(limits).melt(var_name="split", value_name="per_class")
    return (pd.DataFrame(rows).set_index("metric"), draws,
            budgets.groupby(["split", "per_class"]).size().rename("people"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--checksums", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Input checks require Python assertions")
    if args.out.exists():
        parser.error("Choose a new output directory")
    inventory(args.raw, args.checksums)
    summary, draws, budgets = summarise(collect(args.raw))
    args.out.mkdir(parents=True)
    summary.to_csv(args.out / "summary.csv")
    draws.to_csv(args.out / "by_seed.csv")
    budgets.to_csv(args.out / "budgets.csv")
    print(summary.to_string())


if __name__ == "__main__":
    main()
