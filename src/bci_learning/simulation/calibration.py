import copy

import numpy as np
from scipy.stats import qmc

from bci_learning.simulation.engine import initialize
from bci_learning.simulation.gru_learner import Learner
from bci_learning.simulation.gru_simulation import observe
from bci_learning.simulation.tasks import ALL_POLICIES, LEVELS, goal


def protocol():
    points = qmc.LatinHypercube(d=len(LEVELS), seed=20261207).random(24)
    regimes = []
    for index, point in enumerate(points):
        values = {
            name: levels[min(int(u * len(levels)), len(levels) - 1)]
            for (name, levels), u in zip(LEVELS.items(), point)
        }
        regimes.append(
            {
                "regime": f"LHS{index:02d}",
                "role": "discovery" if index < 16 else "held_regime",
                **values,
            }
        )
    for name, eta, drift, gain, drop in [
        ("neither", 0.0, 0.0, 0.0, 0.0),
        ("learning_only", 0.01, 0.0, 0.0, 0.0),
        ("drift_only", 0.0, 0.002, 0.005, 0.05),
        ("both", 0.01, 0.002, 0.005, 0.05),
    ]:
        regimes.append(
            {
                "regime": name,
                "role": "corner_control",
                "learning_rate": eta,
                "rotation_per_day": drift,
                "gain_log_sd": gain,
                "dropout": drop,
                "noise_sd": 0.01,
            }
        )
    config = {
        "scope": "computational_original_S5; engineering assumptions, not estimates of patient physiology",
        "seed": 20261207,
        "bootstrap_seed": 20261209,
        "latent_dimension": 16,
        "dimensions": [2, 4],
        "initial_calibration_episodes": 50,
        "initial_ridge_alpha": 0.1,
        "days": 30,
        "episodes_per_day": 50,
        "max_steps": 200,
        "step_seconds": 0.05,
        "target_radius": 0.05,
        "hold_steps": 5,
        "policies": list(ALL_POLICIES),
        "regimes": regimes,
        "independent_seeds": list(range(30)),
        "learning_rate_levels": LEVELS["learning_rate"],
        "rotation_levels": LEVELS["rotation_per_day"],
        "post_initial_label_episode_budget": 50,
        "daily_label_episode_budget": 10,
        "calendar_period_days": 5,
        "performance_drop_trigger": 0.10,
        "drift_training_quantile": 0.90,
        "forgetting_factor": 0.99,
        "lambda_stability_grid": [0.0, 0.1, 1.0, 10.0],
        "lambda_preservation_grid": [0.0, 0.1, 1.0, 10.0],
        "homeostasis": 0.001,
        "learner_frobenius_limit_multiplier": 2.0,
        "cost_per_calibration_episode": 0.01,
        "cost_per_map_update": 0.05,
        "cost_sensitivity": [0.5, 2.0],
        "reward": {
            "squared_error": 1.0,
            "velocity_penalty": 0.01,
            "off_target_penalty": 0.02,
            "acquisition_bonus": 1.0,
        },
        "numerical_assumptions": {
            "effort_gain": 1.0,
            "initial_A_noise_sd": 0.01,
            "intent_noise_sd": 0.01,
            "base_observation_noise_sd": 0.01,
            "feedback_delay_steps": 1,
            "learner_ridge": 0.1,
            "source": "Explicit executable engineering defaults where proposal gives no numerical value; not inferred from human outcomes",
        },
        "paired_streams": "initial matrices shared by seed/dimension; target/drift/noise streams indexed by regime/seed/episode and independent of policy stopping",
        "calibration_condition": "H=I, initial A fixed for shared first 50 episodes; common bootstrap decoder A0.T only during initial calibration",
        "formal_algorithmic_claim_requires": [
            "positive matched-budget held-regime net reward",
            "alternative learner architecture",
            "no catastrophic corner-control failure",
        ],
        "not_a_human_counterfactual_replay": True,
        "protected_human_data_used": False,
    }
    return config


def matrix(config, d, seed):
    rng = np.random.default_rng(np.random.SeedSequence([20261207, d, seed, 0]))
    a, _ = np.linalg.qr(rng.normal(size=(16, d)))
    a += rng.normal(
        scale=config["numerical_assumptions"]["initial_A_noise_sd"], size=a.shape
    )
    teacher = a.T
    xs = []
    zs = []
    ys = []
    vs = []
    episode = []
    cursor = []
    for index in range(50):
        target, active = goal(rng, d)
        p = np.zeros(d)
        hold = 0
        intent_noise = rng.normal(scale=0.01, size=(200, 16))
        sensor_noise = rng.normal(scale=0.01, size=(200, 16))
        for t in range(200):
            desired = np.clip(target - p, -1.0, 1.0)
            z = a @ desired + intent_noise[t]
            x = z + sensor_noise[t]
            v = np.clip(teacher @ x, -1.0, 1.0)
            p = p + 0.05 * v
            xs.append(x)
            zs.append(z)
            ys.append(desired)
            vs.append(v)
            episode.append(index)
            hold = hold + 1 if np.linalg.norm(target - p) < 0.05 else 0
            if hold >= 5:
                break
        cursor.append({"episode": index, "steps": t + 1, "reached": hold >= 5})
    x, z, y, v = np.array(xs), np.array(zs), np.array(ys), np.array(vs)
    gram = x.T @ x
    cross = y.T @ x
    w = np.linalg.solve(gram + 0.1 * np.eye(16), cross.T).T
    internal_gram = z.T @ z
    internal_cross = v.T @ z
    b = np.linalg.solve(internal_gram + 0.1 * np.eye(16), internal_cross.T).T
    state = {
        "dimension": d,
        "seed": seed,
        "A": a.tolist(),
        "A0": a.tolist(),
        "W": w.tolist(),
        "W0": w.tolist(),
        "B": b.tolist(),
        "learner_gram": internal_gram.tolist(),
        "learner_cross": internal_cross.tolist(),
        "learner_inverse": np.linalg.inv(internal_gram + 0.1 * np.eye(16)).tolist(),
        "reference_feature_mean": x.mean(axis=0).tolist(),
        "reference_feature_covariance": np.cov(x, rowvar=False).tolist(),
        "reference_gram": gram.tolist(),
        "reference_cross": cross.tolist(),
        "calibration_samples": len(x),
        "calibration_episodes": 50,
        "rng": rng.bit_generator.state,
        "initial_labels_same_for_all_policies": True,
        "human_data_used": False,
    }
    return (
        state,
        dict(x=x, z=z, desired=y, observed_velocity=v, episode=np.asarray(episode)),
        float(np.mean([r["reached"] for r in cursor])),
    )


def recurrent(protocol, initial, means):
    d, s = initial["dimension"], initial["seed"]
    reg = {
        "index": 0,
        "learning_rate": 0.0,
        "rotation_per_day": 0.0,
        "gain_log_sd": 0.0,
        "dropout": 0.0,
        "noise_sd": 0.01,
        "regime": "initial",
        "role": "calibration",
    }
    state = initialize(initial, protocol, reg, "fixed", means)
    state["machine"]["W"] = np.asarray(initial["A0"]).T.tolist()
    learner = Learner(d, 20261207 + 1000 * d + s, 0.0, exploration=0.01)
    xs = []
    ys = []
    zs = []
    vs = []
    episodes = []
    trace = []
    for i in range(50):
        x, y, z, v, row = observe(state, learner, calibration=True, index=i)
        xs.append(x)
        ys.append(y)
        zs.append(z)
        vs.append(v)
        episodes.extend([i] * len(x))
        trace.append(row)
    x = np.concatenate(xs)
    y = np.concatenate(ys)
    z = np.concatenate(zs)
    v = np.concatenate(vs)
    gram = x.T @ x
    cross = y.T @ x
    w = np.linalg.solve(gram + 0.1 * np.eye(16), cross.T).T
    result = copy.deepcopy(initial)
    result.update(
        W=w.tolist(),
        W0=w.tolist(),
        reference_gram=gram.tolist(),
        reference_cross=cross.tolist(),
        reference_feature_mean=x.mean(axis=0).tolist(),
        reference_feature_covariance=np.cov(x, rowvar=False).tolist(),
        learner_inverse=np.linalg.inv(z.T @ z + 0.1 * np.eye(16)).tolist(),
        B=np.linalg.solve(z.T @ z + 0.1 * np.eye(16), (v.T @ z).T).T.tolist(),
        calibration_samples=len(x),
        calibration_episodes=50,
        architecture="GRU64_REINFORCE",
        architecture_pairing="Same initial GRU checkpoint, targets, noise, decoder and label budget across all policies within architecture; distinct from matrix calibration.",
    )
    return (
        result,
        dict(x=x, z=z, desired=y, observed_velocity=v, episode=np.asarray(episodes)),
        float(np.mean([r["success"] for r in trace])),
        learner,
    )
