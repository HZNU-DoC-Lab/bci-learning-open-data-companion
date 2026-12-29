import unittest

import numpy as np
import pandas as pd

from bci_learning.eeg.cross_session import calculate
from bci_learning.eeg.sensitivity import SEEDS, summarise


class ReplaySampling(unittest.TestCase):
    def test_low_budget_and_shared_test_draw(self):
        rng = np.random.default_rng(15)
        sessions = {}
        for day, left in [(1, 15), (2, 2)]:
            labels = ["left", "right"] * 30 + ["left"] * left + ["right"] * 15
            sessions[day] = (rng.normal(size=(len(labels), 4)), np.array(labels),
                             np.repeat([1, 2, 3], [30, 30, left + 15]))
        args = (sessions, "S1", {"1": "2020-01-01", "2": "2020-01-02"})
        cells, _, audit = calculate(*args)
        self.assertEqual(cells, calculate(*args, seed=20261207)[0])
        self.assertEqual(audit["available_per_class"][1]["evaluation"]["left"], 15)
        self.assertEqual(audit["equal_budget_per_class"], {"fit": 30, "evaluation": 2})
        self.assertEqual(len(cells), 4)
        self.assertEqual({c["test_trials"] for c in cells}, {4})

    def test_draws_are_not_people(self):
        counts = {1: {"fit": {"left": 30}, "evaluation": {"left": 2}}}
        frame = pd.DataFrame(dict(seed=list(SEEDS), first=0.5, recent=0.6,
                                  same=[0.9] + [0.7] * 50, pairs=7))
        samples = [(frame.assign(pairs=8 if i < 12 else 7), counts) for i in range(58)]
        table, draws, budgets = summarise(samples)
        self.assertAlmostEqual(table.loc["gain_first", "original"], 40)
        self.assertAlmostEqual(table.loc["gain_first", "mean"], 20)
        self.assertEqual(len(draws), 51)
        self.assertEqual(budgets["evaluation", 2], 58)
        for bad in [frame.iloc[:-1], frame.assign(seed=1), frame.assign(same=np.nan)]:
            with self.assertRaises(ValueError):
                summarise([(bad, counts)] + samples[1:])
