"""Small, fabricated intermediate tables. No source data are bundled."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from bci_learning.screening import COHORTS, _d6, _d7, _d9, _schedule, run


def assisted():
    return pd.DataFrame(
        [
            dict(
                participant=f"fixture-{group}-{i}",
                source_cohort=group,
                task_stratum="LR",
                first_shared_session=1,
                last_shared_session=2,
                first_online_accuracy=float(i == 0),
                last_online_accuracy=float(i == 0),
                gain=-999,
            )
            for group, size in COHORTS.items()
            for i in range(size)
        ]
    )


def perturbation():
    return pd.DataFrame(
        [
            dict(
                participant=f"fixture-{i}",
                WMP_session=4,
                OMP_session=3,
                WMP_after_OMP=True,
                source_order_verified_by_tracker=True,
                WMP_early=0.2,
                WMP_late=0.5,
                OMP_early=0.2,
                OMP_late=0.4,
                paired_recovery_difference=-999,
            )
            for i in range(17)
        ]
    )


def recalibration():
    rows = []
    for day, block, method, rnd in _schedule():
        hits = 2 + rnd * (2 if method == "PRIT" else 1)
        rows.append(
            dict(
                day=day,
                block=block,
                method=method,
                round=rnd,
                n=10,
                hits=hits,
                fraction=hits / 10,
                protocol=True,
                matching_files=1,
                verified_deployment=False,
            )
        )
    for i in range(36):
        rows.append(
            dict(day=6 + i % 5, block=i, method="other", n=2, hits=1, fraction=0.5)
        )
    return pd.DataFrame(rows)


class Screening(unittest.TestCase):
    def test_assisted(self):
        frame = assisted()
        results = _d6(frame)["cohorts"]
        self.assertEqual(results["all"]["own_mse"], 0)
        # One high scorer per cohort. The peer prediction must exclude self.
        for group, n in COHORTS.items():
            self.assertAlmostEqual(results[group]["mean"], 1 / (n - 1))
        frame.loc[0, "last_shared_session"] = 1
        with self.assertRaises(ValueError):
            _d6(frame)

    def test_perturbation(self):
        frame = perturbation()
        result = _d7(frame)
        self.assertAlmostEqual(result["recovery_pp"]["mean"], 10)
        self.assertEqual(result["holm_p"], 2 / 2**17)
        frame.loc[0, "participant"] = frame.participant.iloc[1]
        with self.assertRaises(ValueError):
            _d7(frame)

    def test_concurrent_comparison(self):
        frame = recalibration()
        result = _d9(frame.sample(frac=1, random_state=1))["arms"]
        self.assertEqual(result["PRIT"]["transitions"], 14)
        self.assertEqual(result["PRIT"]["raw_pp"]["n"], 5)
        self.assertAlmostEqual(result["PRIT"]["raw_pp"]["mean"], 20)
        self.assertAlmostEqual(result["PRIT"]["adjusted_pp"]["mean"], 10)
        self.assertAlmostEqual(result["FA"]["adjusted_pp"]["mean"], 0)
        for key, value in (("method", "other"), ("hits", 11), ("protocol", False)):
            bad = frame.copy()
            bad.loc[0, key] = value
            with self.assertRaises(ValueError):
                _d9(bad)

    def test_aggregate_only(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)
            for name, frame in (
                ("D6_units", assisted()),
                ("D7_paired_recovery", perturbation()),
                ("blocks", recalibration()),
            ):
                frame.to_csv(p / (name + ".csv"), index=False)
            output = run(p, p / "result")
            serialized = (p / "result" / "screening.json").read_text()
            self.assertEqual(json.loads(serialized), output)
            self.assertNotIn("fixture-", serialized)
            with self.assertRaisesRegex(ValueError, "Table S3 discrepancy"):
                run(p, p / "checked", check=True)
            self.assertFalse((p / "checked" / "screening.json").exists())
