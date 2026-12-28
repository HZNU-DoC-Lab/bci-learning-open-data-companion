"""Recalculate the two offline decoder contrasts in Fig. 2 from the frozen input."""

import sys
from math import isclose
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bci_learning.tables import ROOT, frozen, indexed  # noqa: E402

table = ROOT / "data" / "figures" / "outcomes.csv"
rows = indexed(frozen(table), "group", "label")
same_day = float(rows["replay", "Same day"]["value"])
for reference, label in (("Initial", "Over initial"), ("Most recent prior", "Over most recent")):
    difference = same_day - float(rows["replay", reference]["value"])
    contrast = rows["advantage", label]
    if not isclose(difference, float(contrast["value"]), rel_tol=0, abs_tol=1e-9):
        raise ValueError(f"Mismatch in Figure 2d: {reference}")
    print(f"{label}: {difference:+.2f} pp (n = {contrast['n']})")
