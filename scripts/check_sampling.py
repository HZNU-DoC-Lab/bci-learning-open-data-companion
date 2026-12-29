"""Recalculate Figure 2 sampling summaries using the 50 additional group draws."""
import csv
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "aggregates" / "sampling"
METRICS = ("first", "recent", "same", "gain_first", "gain_recent")
SEEDS = range(20261208, 20261258)
TOL = 1e-10


def read(path, fields):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != fields:
            raise ValueError(f"Unexpected columns in {path.name}")
        rows = list(reader)
        if any(None in row or None in row.values() for row in rows):
            raise ValueError(f"Incomplete row in {path.name}")
        return rows


def compare(value, reference, label):
    if not math.isclose(value, float(reference), abs_tol=TOL, rel_tol=0):
        raise ValueError(f"{label} differs from the recorded result")


def check(source=SOURCE):
    draws = read(source / "by_seed.csv", ["seed", *METRICS])
    if sorted(int(row["seed"]) for row in draws) != list(SEEDS):
        raise ValueError("Expected each additional seed once, excluding 20261207")
    summary = read(source / "results.csv", [
        "metric", "original", "original_lo", "original_hi", "mean", "lo", "hi",
        "draw_sd", "draw_min", "draw_max", "positive_draws",
    ])
    if sorted(r["metric"] for r in summary) != sorted(METRICS):
        raise ValueError("Expected one summary per metric")
    values = {k: [] for k in METRICS}
    for row in draws:
        for k in METRICS[:3]:
            x = float(row[k])
            if not 0 <= x <= 100:
                raise ValueError("Balanced accuracy outside 0–100%")
            values[k].append(x)
        for k in ("first", "recent"):
            gain = values["same"][-1] - values[k][-1]
            compare(gain, row["gain_" + k], f"{row['seed']} gain_{k}")
            values["gain_" + k].append(gain)

    calculated = {}
    for ref in summary:
        key = ref["metric"]
        series = values[key]
        result = dict(mean=statistics.mean(series), draw_sd=statistics.stdev(series),
                      draw_min=min(series), draw_max=max(series),
                      positive_draws=sum(x > 0 for x in series))
        for field, value in result.items():
            compare(value, ref[field], f"{key} {field}")
        calculated[key] = result
    return calculated


if __name__ == "__main__":
    results = check()
    print("Figure 2 | 50 additional seeds, 100 gains and 25 summary checks")
    for key in ("gain_first", "gain_recent"):
        r = results[key]
        print(f"{key}: {r['mean']:.8f} pp, positive in {r['positive_draws']}/50 draws")
    print("Participant bootstrap intervals require participant-level records.")
