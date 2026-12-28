"""Synthetic, in-memory source records only."""

import io
import tarfile
import unittest
import zipfile

import pandas as pd

from bci_learning.screening_inputs import (
    COHORTS,
    _blocks,
    _read_d9,
    _schedule,
    _terminal_counts,
    d6_units,
    d7_pairs,
)


class SourceConversion(unittest.TestCase):
    def test_lr_only_and_target_match(self):
        cols = "participant source_cohort source_group session run trial_ordinal0 task_type target_label online_acc".split()
        data = []
        for group, size in COHORTS.items():
            for i in range(size):
                for s in [1, 2]:
                    p = f"{group}-{i}"
                    data.extend(
                        [
                            [p, group, group, s, "A", 0, "1D", 0, 0.4],
                            [p, group, group, s, "A", 1, "1D", 1, 0.8],
                            [p, group, group, s, "B", 0, "2D", 0, 1],
                            [p, group, "unresolved", s, "C", 0, "1D", 0, 1],
                        ]
                    )

        def run():
            return d6_units(
                io.StringIO(pd.DataFrame(data, columns=cols).to_csv(index=False))
            )

        f = run()
        self.assertEqual(len(f), 31)
        self.assertTrue(f.first_trials.eq(2).all())
        self.assertAlmostEqual(f.last_online_accuracy.mean(), 0.6)
        data[0][-2] = 1
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            run()

    def test_tracker_conflict(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as z:
            z.writestr(
                "session_tracker.csv",
                "subject_ID,simulated,wmp_session,omp_session\n"
                + "".join(f"avatarRT_sub_{p},0,3,4\n" for p in range(18)),
            )
            for p in range(18):
                for s, cond in [(3, "WMP"), (4, "OMP")]:
                    for r in [2, 4]:
                        kind = "OMP" if p == 0 else cond
                        z.writestr(
                            f"avatarRT_sub_{p}/ses_{s}/fake_run_{r}_trial_regressors.csv",
                            f"trial,perturbation,brain_control,startTR,endTR\n1,{kind},{r / 10},1,5\n",
                        )
        f = d7_pairs(stream)
        self.assertEqual(len(f), 17)
        self.assertTrue(f.WMP_early.eq(0.2).all())
        self.assertTrue(f.OMP_late.eq(0.4).all())

    def test_terminal_state_boundaries(self):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as ar:
            state = b"state\n[3]\n[0]\n[1]\n[2]\n[2]\n[3]\n[1]\n[3]\n[1]\n"
            info = tarfile.TarInfo(
                "mock/T5/raw_data/t5.2000.01.01/Data/TaskData/FittsTask/2000-01-01_block_1.csv"
            )
            info.size = len(state)
            ar.addfile(info, io.BytesIO(state))
        stream.seek(0)
        blocks, files = _read_d9(stream)
        self.assertEqual(list(blocks.values()), [(2, 1)])
        self.assertEqual(files, [])
        with self.assertRaises(ValueError):
            _terminal_counts(io.StringIO("state\n1\n7\n"))

    def test_protocol_needs_observed_files(self):
        days = [f"2000-01-{i:02d}" for i in range(1, 12)]
        blocks = {(days[d], i): (1, 1) for i, d in enumerate([0, 1, 2, 3, 4] * 7 + [0])}
        blocks.update({(days[5 + d], b): (1, 1) for d, b, _, _ in _schedule()})
        with self.assertRaisesRegex(ValueError, "protocol file"):
            _blocks(blocks, [])
