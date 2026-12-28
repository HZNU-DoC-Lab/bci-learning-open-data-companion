"""Table S5 row construction with synthetic visits and no participant files."""

import unittest
from unittest.mock import patch

import numpy as np

from bci_learning import human


def visits(*, incomplete=False):
    """Two fit runs, one independent evaluation run and five visits."""
    rng = np.random.default_rng(35)
    visits = []
    for number in range(1, 6):
        run = np.repeat([1, 2, 3], 40)
        labels = np.tile(human.CLASSES, 60)
        if number == 1 and incomplete:
            labels[:40], labels[40:80] = human.CLASSES
        x = rng.normal(0, 0.1, (len(run), 3))
        x[:, 0] += np.where(labels == "left", 1, -1)
        record = dict(
            session=number,
            date=f"2000-01-{number:02d}",
            group=1,
            n=119,
            k=60 + number,
            unknown=1,
            success=(60 + number) / 119,
            count=120,
            seconds=120.0 + number,
            left=60,
            artifact=0,
            missing=0.0,
            runs=[1, 2, 3],
            qc=True,
            usable=120,
        )
        visits.append((record, (x, labels, run), None))
    return visits


class ReaderTest(unittest.TestCase):
    def test_exploratory_sample_and_calibration(self):
        files = {
            "dev": visits(),
            "dev-fallback": visits(incomplete=True),
            "reserve": visits(incomplete=True),
            "reserve-short": visits(),
            "reserve-weak": visits(),
        }
        files["reserve-short"][-1][0]["date"] = "2000-01-01"
        for visit, _, _ in files["reserve-weak"]:
            visit["qc"] = False
        cohort = [dict(participant=p, source_group=1) for p in sorted(files)]
        index = {p: dict(enumerate(v, 1)) for p, v in files.items()}
        groups = index, cohort, {"dev", "dev-fallback"}, {}

        def read(item, controls):
            self.assertFalse(controls)
            return item

        with (
            patch.object(human, "_cohort", return_value=groups),
            patch.object(human, "session", side_effect=read),
            patch.object(human, "fit_reference", wraps=human.fit_reference) as fit,
        ):
            training, primary, history, neural = human.collect_s5(None)
        self.assertEqual(
            [len(x) for x in (training, primary, history, neural)], [6, 3, 6, 3]
        )
        self.assertEqual([call.args[3] for call in fit.call_args_list][-2:], [0.1, 0.1])
        self.assertEqual({r["participant"] for r in primary}, {"dev"})
        self.assertEqual(
            {r["participant"] for r in history}, {"reserve", "reserve-weak"}
        )
        self.assertEqual({r["participant"] for r in neural}, {"reserve"})
        self.assertEqual([r["origin"] for r in neural], [2, 3, 4])
        for row in primary + neural:
            self.assertFalse(set(row).intersection(human.RAW_CONTROLS))
            self.assertTrue(np.isfinite([row[k] for k in human.F]).all())
            self.assertEqual(row["latest_feature_session"], row["origin"])
            self.assertEqual(row["next_session"], row["origin"] + 1)
            self.assertEqual(row["k"], 60 + row["next_session"])
            self.assertEqual((row["n"], row["unknown"]), (119, 1))

    def test_future_outcomes_do_not_change_predictors(self):
        series = visits()
        before = human.forecast_rows("sample", series, controls=False)
        series[-1][0].update(k=0, success=0, seconds=987.0)
        after = human.forecast_rows("sample", series, controls=False)
        for first, second in zip(before, after):
            self.assertNotEqual(first[-1]["k"], second[-1]["k"])
            self.assertEqual(
                {k: v for k, v in first[-1].items() if k != "k"},
                {k: v for k, v in second[-1].items() if k != "k"},
            )

    def test_solver_failure_cannot_trigger_fallback(self):
        with patch.object(human, "select_penalty", return_value=(None, [])):
            with self.assertRaisesRegex(ValueError, "solver failed"):
                human.forecast_rows("sample", visits(), controls=False)
