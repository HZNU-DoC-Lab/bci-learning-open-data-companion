"""Synthetic, non-clinical checks of the Table S5 calculation."""

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from bci_learning.prediction import exploratory as s


def sample(prefix, people):
    rng = np.random.default_rng(81)
    return [
        dict(
            participant=f"{prefix}{i}",
            origin=j,
            next_session=j + 1,
            latest_feature_session=j,
            k=4 + (j + i) % 4,
            n=10,
            unknown=1,
            **{name: float(rng.uniform()) for name in s.F},
        )
        for i in range(people)
        for j in range(2, 5)
    ]


class Exploratory(unittest.TestCase):
    def setUp(self):
        self.dev = sample("train", 6)
        self.hold = sample("new", 3)

    def test_only_origin_features_reach_model(self):
        original = s.predict

        def spy(model, rows):
            self.assertTrue(
                all(set(row).isdisjoint({"k", "n", "unknown"}) for row in rows)
            )
            return original(model, rows)

        with patch.object(s, "predict", side_effect=spy) as call:
            h, b = s.forecast(
                self.dev, self.dev[:-3], s._index(self.hold), s._index(self.hold[:6])
            )
        self.assertEqual(call.call_count, 3)
        self.assertEqual((len(h), len(b)), (9, 6))

    def test_role_time_and_pair_guards(self):
        for bad in (
            self.dev,
            self.hold + self.hold[:1],
            [dict(x, latest_feature_session=x["next_session"]) for x in self.hold],
        ):
            with self.assertRaises(ValueError):
                s.table(self.dev, self.dev, bad, bad)
        with self.assertRaisesRegex(ValueError, "features differ"):
            s.table(
                self.dev,
                self.dev,
                self.hold,
                [dict(x, past_hit_change=-1) for x in self.hold],
            )
        with self.assertRaisesRegex(ValueError, "Outcomes differ"):
            s.table(
                self.dev, self.dev, self.hold, [dict(x, k=0) for x in self.hold[:6]]
            )

    def test_series_are_weighted_equally(self):
        # One person with two pairs benefits, another with three pairs loses.
        outcomes = {s.key(x): dict(x, k=10) for x in self.hold[1:6]}
        pred = {k: dict(a=0.5, b=float(k[0] == "new0")) for k in reversed(outcomes)}
        row = s.contrast("example", outcomes, pred, "a", "b")
        self.assertAlmostEqual(row["absolute_gain"], -0.25)
        self.assertEqual((row["improved"], row["worse"]), (1, 1))
        self.assertEqual(
            (row["lower_conditional_95"], row["upper_conditional_95"]), (-0.75, 0.25)
        )
        pred.popitem()
        with self.assertRaisesRegex(ValueError, "keys differ"):
            s.contrast("example", outcomes, pred, "a", "b")

    def test_aggregate_only_and_no_overwrite(self):
        data = self.dev, self.dev[:-3], self.hold, self.hold[:6][::-1]
        with tempfile.TemporaryDirectory() as tmp, patch(
            "bci_learning.human.collect_s5", return_value=data
        ):
            out = Path(tmp) / "test"
            s.run("synthetic", out)
            with self.assertRaises(FileExistsError):
                s.run("synthetic", out)
            self.assertEqual([p.name for p in out.iterdir()], ["table-s5.csv"])
            with (out / "table-s5.csv").open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([r["transitions"] for r in rows], ["9", "9", "6"])
            self.assertEqual([r["unknown_trials"] for r in rows], ["9", "9", "6"])
            self.assertNotIn("participant", rows[0])
            self.assertNotIn("new0", str(rows))
