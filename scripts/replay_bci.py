"""Reassemble held-regime estimates without reconstructing individual seeds."""
import csv
from pathlib import Path
from statistics import mean
from math import isclose

def read(name):
    with (Path("data") / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))

def check(actual, expected):
    if not isclose(float(actual), float(expected), rel_tol=1e-12, abs_tol=1e-10):
        raise ValueError((actual, expected))

labels = {"Fixed":"fixed", "Performance trigger":"performance_triggered",
          "Periodic":"periodic", "Drift trigger":"unsigned_drift_triggered",
          "Daily supervised":"supervised_daily", "Unsupervised alignment":"unsupervised_alignment"}
results = []
for model in ("matrix", "gru"):
    effects, paired, trajectories = [read(f"simulation/{model}-{kind}.csv")
                                    for kind in ("effects","paired","trajectories")]
    held = {r["regime"] for r in trajectories if r["role"] == "held_regime"}
    if held != {f"LHS{i}" for i in range(16,24)}:
        raise ValueError("Unexpected held regimes")
    for r in paired:
        check(float(r["aware"]) - float(r["other"]), r["difference"])
    resource, = [r for r in read("figures/resources.csv") if r["architecture"].lower()==model]
    for field, outcome in [("updates","updates"),("labels","labeled")]:
        avg = [float(r["policy_mean"]) for r in trajectories if r["regime"] in held
               and r["policy"]=="learning_aware" and r["ablation"]=="none" and r["outcome"]==outcome]
        if len(avg)!=16:
            raise ValueError("Missing resource estimate")
        check(mean(avg), resource[field])
    for ref in read("figures/policy.csv"):
        if ref["architecture"].lower()!=model:
            continue
        part = [r for r in effects if r["ablation"]=="none" and float(r["cost_multiplier"])==1
                and r["comparator"]==labels[ref["label"]]]
        pooled, = [r for r in part if r["stratum_kind"]=="role" and r["stratum"]=="held_regime"]
        for a,b in [("mean_delta_net_reward_per_episode","value"),("ci95_low","lo"),
                    ("ci95_high","hi"),("seed_clusters","seeds"),("paired_units","pairs")]:
            check(pooled[a],ref[b])
        strata = [r for r in part if r["stratum_kind"]=="regime" and r["stratum"] in held]
        if len(strata)!=8 or {r["stratum"] for r in strata}!=held:
            raise ValueError("Missing regime")
        complete = all(r["excluded_seed_clusters"]==pooled["excluded_seed_clusters"]
                       and r["seed_clusters"]==pooled["seed_clusters"] for r in strata)
        estimate = mean(float(r["mean_delta_net_reward_per_episode"]) for r in strata) if complete else None
        if complete:
            check(estimate,ref["value"])
        results.append([model,ref["label"],estimate,pooled["mean_delta_net_reward_per_episode"],
                        "regime mean" if complete else "pooled only: unequal seed sets"])
    print(model, len(paired), "paired differences checked")
if len(results)!=12:
    raise ValueError("Expected twelve policy rows")
Path("outputs").mkdir(exist_ok=True)
with open("outputs/policies.csv","w",newline="",encoding="utf8") as f:
    w=csv.writer(f)
    w.writerow(["architecture","comparison","recalculated","reported","scope"])
    w.writerows(results)
print(sum(r[2] is not None for r in results), "policy means recomputed, 12 frozen intervals checked, 4 resource means recomputed")


