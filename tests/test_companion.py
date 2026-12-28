"""Regression tests based on aggregate tables and small, synthetic inputs."""

import csv
import importlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from bci_learning import aggregate, simulation_postmetrics, statistics
from bci_learning.human import collect
from bci_learning.prediction import evaluation, selection
from bci_learning.prediction.losses import brier
from bci_learning.simulation import effects
from bci_learning.tables import ROOT, summary
from bci_learning.verify import ordered
from bci_learning.visits import comparisons
from bci_learning.visits.allocation import allocate


class PublishedTables(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(ROOT / "data", self.root / "data")

    def test_published_values(self):
        self.assertEqual(len(summary(self.root)), 11)

    def test_missing_or_duplicate_key(self):
        file = self.root / "data" / "figures" / "policy.csv"
        lines = file.read_text().splitlines()
        for rows in (lines[:-1], lines + [lines[-1]]):
            file.write_text("\n".join(rows) + "\n")
            with self.assertRaisesRegex(ValueError, "policy"):
                summary(self.root)

    def test_changed_value_is_detected(self):
        file = self.root / "data" / "figures" / "visits.csv"
        with file.open(newline="") as stream:
            rows = list(csv.reader(stream))
        rows[-1][-1] = str(int(rows[-1][-1]) - 1)
        with file.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
        with self.assertRaisesRegex(ValueError, "visits"):
            summary(self.root)

    def test_comparison_aligns_labels_and_rejects_partial_tables(self):
        labels = ("A", "B")
        table = pd.DataFrame({"label": ["B", "A"], "value": [2, 1]})
        self.assertEqual(ordered(table, "label", labels).value.tolist(), [1, 2])
        for invalid in (table.iloc[:1], table.iloc[[0, 0]], table.assign(label=["A", "C"])):
            with self.assertRaises(ValueError):
                ordered(invalid, "label", labels)

    def test_summary_needs_no_external_packages(self):
        run = subprocess.run(
            [sys.executable, "-S", "-m", "bci_learning", "summary"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("data/figures/key-estimates.csv", run.stdout)


class StudyDesign(unittest.TestCase):
    def test_duplicate_session_rejected_before_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            for part in ("first", "copy"):
                folder = Path(tmp) / part
                folder.mkdir()
                (folder / "S1_Session_1.mat").touch()
            with self.assertRaisesRegex(ValueError, "Duplicate session"):
                collect(tmp)

    def test_split_excludes_outcomes(self):
        with self.assertRaisesRegex(ValueError, "exclude outcomes"):
            allocate([dict(participant="S1", source_group=0, n_sessions=7, success=1.0)])

    def test_grouped_folds_and_forecast_time(self):
        cohort = [
            dict(participant=f"Person{i}", role="discovery", eligible=True) for i in range(6)
        ]
        rows = [
            dict(
                participant=p["participant"],
                latest_feature_session=t,
                origin=t,
                next_session=t + 1,
            )
            for p in cohort
            for t in (1, 2)
        ]

        def people(indices):
            return {rows[i]["participant"] for i in indices}

        folds = selection.compile_nested(rows, cohort)
        self.assertEqual(
            sorted(i for f in folds for i in f["test_rows"]), list(range(len(rows)))
        )
        for outer in folds:
            train = people(outer["train_rows"])
            self.assertTrue(train.isdisjoint(people(outer["test_rows"])))
            for inner in outer["inner"]:
                left = people(inner["train_rows"])
                right = people(inner["validation_rows"])
                self.assertTrue(left.isdisjoint(right))
                self.assertEqual(left | right, train)
        with self.assertRaisesRegex(ValueError, "noncausal"):
            selection.compile_nested(
                [dict(rows[0], latest_feature_session=2)] + rows[1:], cohort
            )
        with self.assertRaisesRegex(ValueError, "Protected"):
            selection.compile_nested(rows, cohort[1:])

    def test_brier_equals_trial_average(self):
        self.assertAlmostEqual(brier(3, 4, 0.8), (3 * 0.2**2 + 0.8**2) / 4)
        with self.assertRaises(ValueError):
            brier(5, 4, 0.8)

    def test_legacy_analysis_imports(self):
        self.assertIs(aggregate.analyses, comparisons.analyses)
        self.assertIs(statistics.nested, evaluation.nested)
        self.assertIs(simulation_postmetrics.effects, effects.effects)

    def test_package_imports(self):
        for f in (ROOT / "bci_learning").glob("**/*.py"):
            if f.name not in {"__main__.py", "__init__.py"}:
                importlib.import_module(".".join(f.relative_to(ROOT).with_suffix("").parts))


if __name__ == "__main__":
    unittest.main()
