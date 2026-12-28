"""Check the visit decomposition against independently archived return contrasts."""
import csv
from math import isclose

def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

rows = read("Visit-results.csv")
ref = {r["endpoint"]: r for r in read("data/figures/return.csv")}
r = {(v["period"], v["contrast"]): v for v in rows}
assert len(r) == len(rows) == 26

def value(name, period="training"):
    return float(r[period, name]["estimate"])

def check(x, y):
    if not isclose(x, y, abs_tol=1e-9, rel_tol=0):
        raise ValueError((x, y))

for scope, prefix in [("training", "train"), ("all", "all")]:
    for series, label in [("return_open_minus_prior_open", "opening"),
                          ("return_open_minus_prior_close", "close"), ("gap_slope", "slope")]:
        row, frozen = r[scope, series], ref[prefix + "_" + label]
        for field, key in zip(("people", "estimate", "lo95", "hi95"), ("n", "mean", "lo", "hi")):
            check(float(row[field]), float(frozen[key]))
    check(value("next_open_slope", scope) - value("prior_close_slope", scope), value("gap_slope", scope))
early = value("first_to_second", "gains")
total = value("first_to_last", "gains")
later = value("second_to_last_followed", "gains")
check(total - early, later * 61 / 62)
check(total - early, value("second_to_last_all_including_structural_zero", "gains"))
assert r["training", "gap"]["observations"] == "453"
assert float(r["training", "gap"]["lo95"]) < 0 < float(r["training", "gap"]["hi95"])
print(f"Visits: early share {100*early/total:.1f}%, prior-close share {-100*value('prior_close_slope')/value('gap_slope'):.1f}%, 6 matched contrasts")
