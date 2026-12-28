"""Small, deterministic simulation-ledger checks. No episode training."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from bci_learning.simulate import train
from bci_learning.simulation.audit import audit_ledger, validate_daily
from bci_learning.simulation.design import KEYS, ROLES, planned_cells, validate
from bci_learning.simulation.effects import effects
from bci_learning.simulation.selection import GRID, choose
from bci_learning.simulation.trajectories import day_metrics


def synthetic(arch):
    df = pd.DataFrame(sorted(planned_cells(arch)), columns=KEYS)
    df["architecture"] = arch
    df["role"] = df.regime.map(ROLES)
    df["status"] = "finite"
    df["episodes"] = 1500
    df["successes"] = 1000
    df["initial_state_sha256"] = [
        f"{a * 100 + b:064x}" for a, b in zip(df.dimension, df.seed)
    ]
    df["net_reward_per_episode"] = (df.policy == "learning_aware").astype(float)
    df["label_episodes"] = (
        df.policy.isin(["periodic", "supervised_daily"]).astype(int) * 50
    )
    df["map_updates"] = (
        df.policy.map({"periodic": 5, "supervised_daily": 30}).fillna(0).astype(int)
    )
    return df


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = synthetic("gru")

    def test_identity_and_eligibility(self):
        df = self.grid
        self.assertEqual(len(validate(df, "gru")), 11760)
        self.assertEqual(len(validate(synthetic("matrix"), "matrix")), 16800)
        for column, value in [
            ("architecture", "matrix"),
            ("seed", 30),
            ("policy", "other"),
            ("role", "held_regime"),
            ("status", "failed"),
            ("ablation", "without_signed"),
            ("initial_state_sha256", "f" * 64),
            ("label_episodes", 51),
            ("map_updates", 31),
            ("successes", -1),
            ("net_reward_per_episode", np.nan),
            ("episodes", 1499),
        ]:
            bad = df.copy()
            bad.loc[0, column] = value
            with self.subTest(field=column), self.assertRaises(ValueError):
                validate(bad, "gru")
        with self.assertRaises(ValueError):
            validate(pd.concat([df.iloc[:-1], df.iloc[[0]]]), "gru")
        with self.assertRaises(ValueError):
            effects(df[df.regime != "LHS17"], allow_recorded_failures=True)

    def test_recorded_divergence_requires_complete_seed_clusters(self):
        df = self.grid.copy()
        i = df.query(
            'dimension==2 and seed==2 and regime=="LHS17" and policy=="periodic"'
        ).index.item()
        df.loc[i, "status"] = "nonfinite"
        df.loc[i, "reason"] = "Nonfinite recurrent output"
        df.loc[
            i,
            [
                "episodes",
                "successes",
                "map_updates",
                "label_episodes",
                "net_reward_per_episode",
            ],
        ] = np.nan
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "gru.jsonl"
            df.to_json(path, orient="records", lines=True)
            rows, audit, contrasts = audit_ledger(path, "gru")
        self.assertEqual(
            (len(rows), audit["finite"], audit["nonfinite"]), (11760, 11759, 1)
        )
        main = contrasts.query(
            'stratum=="held_regime" and cost_multiplier==1'
        ).set_index("comparator")
        self.assertEqual(main.loc["periodic", "excluded_seed_clusters"], [2])
        self.assertEqual(main.loc["periodic", "paired_units"], 464)
        self.assertEqual(main.loc["periodic", "missing_paired_units"], 1)
        self.assertEqual(main.loc["periodic", "excluded_incomplete_cluster_pairs"], 15)
        self.assertEqual(main.loc["fixed", "paired_units"], 480)
        self.assertAlmostEqual(
            main.loc["fixed", "mean_delta_net_reward_per_episode"], 1.0
        )
        with self.assertRaises(ValueError):
            effects(df)
        with self.assertRaises(ValueError):
            validate(df.assign(reason="scheduler timeout"), "gru")

    def test_duplicate_json_field(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ledger"
            path.write_text('{"seed":1,"seed":2}', encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
                audit_ledger(path, "matrix")

    def test_trace(self):
        runs = [
            dict(episode=i, day=i // 50 + 1, steps=5, success=i >= 50)
            for i in range(1500)
        ]
        days = [
            dict(day=i + 1, labels_used=10, updates=1, success=float(i > 0))
            for i in range(30)
        ]
        metrics = day_metrics(runs, days)
        self.assertEqual(metrics["retained_change"], 1)
        self.assertEqual(metrics["next_minus_update"], 1)
        self.assertEqual(metrics["calibration_exposure_seconds"], 2.5)
        frame = pd.DataFrame(
            [dict(**metrics, label_episodes=10, map_updates=1, successes=1450)]
        )
        self.assertTrue(validate_daily(frame))
        with self.assertRaises(ValueError):
            validate_daily(frame.assign(last_day=0))
        with self.assertRaises(ValueError):
            day_metrics(runs, days[::-1])

    def test_discovery_and_selection(self):
        with self.assertRaises(ValueError):
            train(
                [dict(dimension=2, participant="0", regime="LHS16", origin=1)] * 27840
            )
        parents = (
            synthetic("matrix")
            .query(
                'role=="discovery" and policy=="learning_aware" and ablation=="none"'
            )
            .copy()
        )
        parents["fixed_parent_sha256"] = [f"{i:064x}" for i in range(len(parents))]
        parents["forecaster_sha256"] = "a" * 64
        parents["paired_delta_net_per_episode"] = 0.0
        parents["fallback_days"] = 0
        grid = pd.concat(
            [
                parents.assign(lambda_stability=a, lambda_preservation=b)
                for a in GRID
                for b in GRID
            ],
            ignore_index=True,
        )
        scores, winner = choose(grid)
        self.assertEqual(len(scores), 16)
        self.assertEqual(
            (winner["lambda_stability"], winner["lambda_preservation"]), (0, 0)
        )
        for key, value in (
            ("role", "held_regime"),
            ("regime", "LHS16"),
            ("fixed_parent_sha256", None),
            ("net_reward_per_episode", np.inf),
            ("paired_delta_net_per_episode", 1.0),
        ):
            bad = grid.copy()
            bad.loc[0, key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                choose(bad)
