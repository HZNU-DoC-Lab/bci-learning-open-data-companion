"""Synthetic checks of the published rounding and optional CSV comparison."""

import csv
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from bci_learning.prediction import exploratory, s5_check


def example(name, base, model, people, pairs, improved, b, m, lo, hi):
    # Rounded losses and intervals from the paper. Unpublished fields below
    # are illustrative values for exercising identities, not empirical data.
    gain = b - m
    return dict(
        analysis=name,
        baseline=base,
        model=model,
        participants=people,
        transitions=pairs,
        known_trials=150 * pairs,
        unknown_trials=0,
        baseline_loss=b,
        model_loss=m,
        absolute_gain=gain,
        relative_gain_percent=100 * gain / b,
        lower_conditional_95=lo,
        upper_conditional_95=hi,
        improved=improved,
        worse=people - improved,
        tied=0,
        min_gain_omit_one=gain - 0.003,
        max_gain_omit_one=gain + 0.003,
    )


class TableS5(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.result = self.out / "table-s5.csv"
        self.ref = self.out / "independent.csv"
        self.rows = [
            example(
                "History vs training mean",
                "mean",
                "H",
                19,
                144,
                13,
                0.25433,
                0.23025,
                0.01029,
                0.03961,
            ),
            example(
                "History vs most recent",
                "last",
                "H",
                19,
                144,
                11,
                0.23195,
                0.23025,
                -0.00127,
                0.00480,
            ),
            example(
                "Direction beyond drift",
                "B2",
                "F",
                10,
                73,
                2,
                0.24671,
                0.24693,
                -0.00046,
                0.00003,
            ),
        ]
        self.write(self.result, self.rows)

    def write(self, path, rows, columns=None):
        with path.open("w", newline="", encoding="utf-8") as f:
            columns = columns or list(self.rows[0])
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows([r.get(k, "") for k in columns] for r in rows)

    def test_paper_and_reference_distinct_modes(self):
        self.write(self.ref, reversed(self.rows), list(reversed(self.rows[0])))
        output = StringIO()
        with redirect_stdout(output):
            s5_check.compare(self.out)
            self.assertIn("No full-precision reference", output.getvalue())
            s5_check.compare(self.out, self.ref)
        self.assertIn("54 fields", output.getvalue())

    def test_reject_self_and_reference_discrepancy_beyond_paper_precision(self):
        self.ref.hardlink_to(self.result)
        for path in (self.result, self.ref):
            with self.assertRaisesRegex(ValueError, "separate"):
                s5_check.compare(self.out, path)
        self.ref.unlink()
        self.rows[0]["lower_conditional_95"] += 1e-7
        self.write(self.ref, self.rows)
        with self.assertRaisesRegex(ValueError, "Reference mismatch"):
            s5_check.compare(self.out, self.ref)

    def test_missing_duplicate_and_extraneous_keys_and_columns(self):
        for rows in (
            self.rows[1:],
            self.rows + self.rows[:1],
            [self.rows[0], self.rows[0], self.rows[2]],
            [dict(self.rows[0], baseline="B2"), *self.rows[1:]],
        ):
            self.write(self.result, rows)
            with self.assertRaises(ValueError):
                s5_check.compare(self.out)
        header = list(self.rows[0])
        for columns in (header[1:], header[1:] + header[-1:], header + ["extra"]):
            self.write(self.result, self.rows, columns)
            with self.assertRaisesRegex(ValueError, "column"):
                s5_check.compare(self.out)

    def test_reject_wrong_denominators_intervals_and_effects(self):
        for i, change in (
            (0, dict(participants=18)),
            (2, dict(transitions=74)),
            (1, dict(improved=12)),
            (0, dict(worse=5)),
            (1, dict(tied=-1)),
            (0, dict(known_trials=0)),
            (2, dict(known_trials=73 * 150 - 1)),
            (0, dict(unknown_trials="1.2")),
            (0, dict(upper_conditional_95="nan")),
            (1, dict(lower_conditional_95=0.00127)),
            (2, dict(absolute_gain=0.00022)),
            (1, dict(absolute_gain=0.001701)),
            (2, dict(relative_gain_percent=-0.091)),
            (0, dict(max_gain_omit_one="inf")),
            (2, dict(min_gain_omit_one=0.1)),
            (1, dict(model_loss=0.23195)),
        ):
            with self.subTest(row=i, change=change), self.assertRaises(ValueError):
                rows = self.rows.copy()
                rows[i] = dict(rows[i], **change)
                self.write(self.result, rows)
                s5_check.compare(self.out)

    def test_validate_keys_and_paired_counts_before_fitting(self):
        r = dict(
            participant="test",
            origin=2,
            next_session=3,
            latest_feature_session=2,
            k=1,
            n=2,
            unknown=0,
            **dict.fromkeys(exploratory.F, 0.0),
        )
        for change in (
            dict(participant=""),
            dict(participant=" test"),
            dict(origin=2.0),
            dict(origin=True),
        ):
            with self.assertRaises(ValueError):
                exploratory._index([dict(r, **change)])
        with self.assertRaisesRegex(ValueError, "Outcomes differ"):
            exploratory.forecast([r], [dict(r, n=3)], {}, {})
        key = exploratory.key(r)
        for change in (dict(k=False), dict(n=0), dict(unknown=-1)):
            with self.assertRaisesRegex(ValueError, "counts|count"):
                exploratory.contrast(
                    "test",
                    {key: dict(r, **change)},
                    {key: {"a": 0.3, "b": 0.1}},
                    "a",
                    "b",
                )

    def test_protect_input_and_source_paths_before_reading(self):
        raw = self.out / "raw"
        with patch("bci_learning.human.collect_s5") as collect:
            for path in (raw, raw / "nested", Path(__file__).parent / "unsafe"):
                with self.assertRaisesRegex(ValueError, "outside"):
                    exploratory.run(raw, path)
            with self.assertRaises(FileExistsError):
                exploratory.run(raw, self.out)
            collect.assert_not_called()
