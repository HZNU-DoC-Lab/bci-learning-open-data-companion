"""Synthetic records for the boundary between source and private statistical files."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from bci_learning import human
from bci_learning.eeg.replay import BLOCKS, replay_data, schedule
from bci_learning.inventory import verify_files
from bci_learning.prediction.selection import compile_nested
from bci_learning.recalculation import align, run, split_check
from bci_learning.verify import read_json


class SourceChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_receipts_are_not_rebuilt_from_the_test(self):
        f = self.root / "session"
        f.write_bytes(b"example")
        receipt = self.root / "receipt.csv"
        header = "name,size,sha256\n"
        row = "session,7," + hashlib.sha256(b"example").hexdigest() + "\n"
        for sample in (header, header + row * 2, header + row.replace(",7,", ",8,")):
            receipt.write_text(sample)
            with self.assertRaises(ValueError):
                verify_files([f], receipt)
        receipt.write_text(header + row)
        verify_files([f], receipt)
        f.write_bytes(b"examplE")
        with self.assertRaisesRegex(ValueError, "digest"):
            verify_files([f], receipt)

    def test_private_file_tamper_and_duplicate(self):
        path = self.root / "tmp.json"
        for text in ('{"x": 1, "x": 2}', '{"a": NaN}', '{"a": Infinity}'):
            path.write_text(text)
            with self.assertRaises(ValueError):
                read_json(path)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            run(path, self.root / "output", "0" * 64)
        self.assertFalse((self.root / "output").exists())

    def test_split_and_timing(self):
        with self.assertRaises(ValueError):
            split_check({f"anon-{i}" for i in range(42)})
        a = dict(
            participant="a",
            latest_feature_session=2,
            origin=2,
            next_session=3,
            k=1,
            n=3,
            x=0.5,
        )
        self.assertEqual(len(align([a], {"a"}, ["x"], 1, 1)), 1)
        for bad in (
            [a, a],
            [dict(a, x=float("nan"))],
            [dict(a, participant="other")],
            [dict(a, latest_feature_session=3)],
            [dict(a, next_session=4)],
        ):
            with self.assertRaises(ValueError):
                align(bad, {"a"}, ["x"], 1, 1)
        with self.assertRaisesRegex(ValueError, "Repeated"):
            compile_nested(
                [a, a], [dict(participant="a", role="discovery", eligible=True)]
            )

    def test_replay_positions_preserve_trial_identity_and_do_not_mutate_forecasts(self):
        runs = np.array([1, 1, 2, 2, 3, 10, 12, 12])
        x = np.arange(len(runs))
        a, b, c = replay_data((x, -x, runs), tuple(reversed(BLOCKS)))
        np.testing.assert_array_equal(a, [6, 7, 5, 4, 2, 3, 0, 1])
        np.testing.assert_array_equal(b, -a)
        np.testing.assert_array_equal(c, runs[a])
        np.testing.assert_array_equal(x, np.arange(len(x)))
        with self.assertRaises(ValueError):
            replay_data((x, -x, runs), [1] * 6)
        paths = {str(i): range(10 if i < 28 else 9) for i in range(42)}
        self.assertEqual(len(schedule(set(paths), paths)), 406)
        with self.assertRaises(ValueError):
            schedule(set(paths) - {"0"}, paths)

    def test_clock_reversal_preserves_only_the_offline_budget(self):
        files = {i: i for i in range(1, 5)}
        rows = [
            (dict(session=i, group=0, date=j), None, None)
            for i, j in enumerate((1, 3, 2, 4), start=1)
        ]
        replay = []
        with patch.object(human, "session", side_effect=rows):
            kept = human._history(files, 0, controls=True, replay=replay)
        self.assertEqual(kept, rows[:2])
        self.assertEqual(replay, rows)
        with patch.object(human, "session", side_effect=rows) as f:
            kept = human._history(files, 0, controls=False)
            self.assertEqual(f.call_count, 3)
        self.assertEqual(kept, rows[:2])
