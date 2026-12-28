from copy import deepcopy

import numpy as np
from scipy.linalg import eigh

from bci_learning.simulation.contracts import fingerprint
from bci_learning.simulation.tasks import BASE_POLICIES, goal


def initialize(calibration, protocol, regime, policy, training_episode_means):
    if policy not in BASE_POLICIES:
        raise ValueError(
            "Proposed/GRU policies require their own frozen foreground model"
        )
    dimension = calibration["dimension"]
    seed = calibration["seed"]
    refcov = np.asarray(
        calibration["reference_feature_covariance"], float
    ) + 1e-3 * np.eye(16)
    means = np.asarray(training_episode_means, float)
    if means.shape != (50, 16) or not np.isfinite(means).all():
        raise ValueError("Original 50 initial training episode means required")
    center = means.mean(axis=0)
    threshold_rng = np.random.default_rng(
        np.random.SeedSequence([20261207, dimension, seed, 5])
    )
    ix = threshold_rng.integers(50, size=(2000, 50))
    delta = means[ix].mean(axis=1) - center
    inverse = np.linalg.inv(refcov)
    distribution = np.sqrt(
        np.maximum(0, np.einsum("ij,jk,ik->i", delta, inverse, delta) / 16)
    )
    threshold = float(np.quantile(distribution, 0.9))
    return {
        "engine_assumptions": {
            "bias_random_walk_sd": 0.005,
            "dropout": "independent daily Bernoulli channel mask",
            "periodic_label_selection": "most recent completed episodes",
            "unsupervised_alignment": "reference/current eigenbasis with sign alignment",
            "human_learning": "causal delayed-observation RLS internal model plus regularized matrix update",
        },
        "identity": fingerprint(
            {
                "protocol": protocol,
                "regime": regime,
                "policy": policy,
                "dimension": dimension,
                "seed": seed,
            }
        ),
        "protocol": protocol,
        "regime": regime,
        "policy_name": policy,
        "dimension": dimension,
        "seed": seed,
        "episode": 0,
        "day": -1,
        "human": {
            "A": calibration["A"],
            "A0": calibration["A0"],
            "B": calibration["B"],
            "P": calibration["learner_inverse"],
        },
        "environment": {
            "rotation": np.eye(16).tolist(),
            "gain_log": [0.0] * 16,
            "bias": [0.0] * 16,
            "H": np.eye(16).tolist(),
        },
        "machine": {
            "W": calibration["W"],
            "W0": calibration["W0"],
            "gram": calibration["reference_gram"],
            "cross": calibration["reference_cross"],
            "reference_mean": calibration["reference_feature_mean"],
            "reference_cov": refcov.tolist(),
            "drift_reference_mean": center.tolist(),
            "drift_training_threshold": threshold,
            "drift_training_distribution": "90th percentile of 2000 bootstrap 50-episode means from the original 50 initial calibration episodes only",
            "day_episode_means": [],
            "labels_used": 0,
            "updates": 0,
            "calibration_cost": 0.0,
            "update_cost": 0.0,
            "history": [],
            "day_samples": [],
            "day_successes": [],
            "day_x_sum": [0.0] * 16,
            "day_x_cross": np.zeros((16, 16)).tolist(),
            "day_x_count": 0,
        },
        "trace": [],
        "paired_stream_scheme": "SeedSequence([20261207,dimension,seed,regime_index,episode,stream_kind]); fixed 200 noise samples independent of termination",
    }


def begin_day(state, day):
    reg = state["regime"]
    dimension = state["dimension"]
    seed = state["seed"]
    rng = np.random.default_rng(
        np.random.SeedSequence([20261207, dimension, seed, reg["index"], day, 77])
    )
    env = state["environment"]
    rotation = np.asarray(env["rotation"])
    logs = np.asarray(env["gain_log"])
    bias = np.asarray(env["bias"])
    drift = reg["rotation_per_day"]
    if drift:
        pair = rng.choice(16, 2, replace=False)
        i, j = map(int, pair)
        q = np.eye(16)
        c, s = np.cos(drift), np.sin(drift)
        q[i, i] = q[j, j] = c
        q[i, j] = -s
        q[j, i] = s
        rotation = q @ rotation
    logs += rng.normal(scale=reg["gain_log_sd"], size=16)
    if drift or reg["gain_log_sd"] or reg["dropout"]:
        bias += rng.normal(scale=0.005, size=16)
    mask = (rng.random(16) >= reg["dropout"]).astype(float)
    h = rotation @ np.diag(np.exp(logs) * mask)
    env.update(
        rotation=rotation.tolist(),
        gain_log=logs.tolist(),
        bias=bias.tolist(),
        H=h.tolist(),
    )
    state["day"] = day


def observe_episode(state):
    config = state["protocol"]
    reg = state["regime"]
    index = state["episode"]
    dimension = state["dimension"]
    day = index // config["episodes_per_day"]
    if day != state["day"]:
        begin_day(state, day)
    rng = np.random.default_rng(
        np.random.SeedSequence(
            [20261207, dimension, state["seed"], reg["index"], index, 31]
        )
    )
    target, active = goal(rng, dimension)
    intent_noise = rng.normal(
        scale=config["numerical_assumptions"]["intent_noise_sd"], size=(200, 16)
    )
    sensor_noise = rng.normal(scale=reg["noise_sd"], size=(200, 16))
    human = state["human"]
    machine = state["machine"]
    env = state["environment"]
    a, a0, b, p = (np.asarray(human[k], float) for k in ["A", "A0", "B", "P"])
    w = np.asarray(machine["W"], float)
    h = np.asarray(env["H"], float)
    bias = np.asarray(env["bias"], float)
    position = np.zeros(dimension)
    hold = 0
    reward = 0.0
    gradient = np.zeros_like(a)
    delayed = []
    samples = []
    labels = []
    for step in range(config["max_steps"]):
        error = target - position
        desired = np.clip(error, -1.0, 1.0)
        z = a @ desired + intent_noise[step]
        x = h @ z + bias + sensor_noise[step]
        velocity = np.clip(w @ x, -1.0, 1.0)
        position = position + config["step_seconds"] * velocity
        reward -= float(
            config["reward"]["squared_error"] * (error @ error)
            + config["reward"]["velocity_penalty"] * (velocity @ velocity)
            + config["reward"]["off_target_penalty"] * np.sum(velocity[~active] ** 2)
        )
        delayed.append((z, velocity, desired))
        prior = step - config["numerical_assumptions"]["feedback_delay_steps"]
        if prior >= 0:
            pz, pv, pa = delayed[prior]
            gradient += np.outer(b.T @ (pa - pv), pa)
            # Human sees only its delayed neural intent and observed action, never current true W/H.
            q = p @ pz
            denominator = 0.99 + float(pz @ q)
            gain = q / denominator
            b = b + np.outer(pv - b @ pz, gain)
            p = (p - np.outer(gain, pz @ p)) / 0.99
            p = (p + p.T) / 2
        samples.append(x)
        labels.append(desired)
        hold = (
            hold + 1
            if np.linalg.norm(target - position) < config["target_radius"]
            else 0
        )
        if hold >= config["hold_steps"]:
            reward += config["reward"]["acquisition_bonus"]
            break
    a += reg["learning_rate"] * (
        gradient / (step + 1) - config["homeostasis"] * (a - a0)
    )
    norm = np.linalg.norm(a)
    limit = config["learner_frobenius_limit_multiplier"] * np.sqrt(dimension)
    if norm > limit:
        a *= limit / norm
    if not np.isfinite(a).all() or not np.isfinite(b).all() or not np.isfinite(p).all():
        raise FloatingPointError(
            "Learner became nonfinite; preserve failing seed/regime"
        )
    human.update(A=a.tolist(), B=b.tolist(), P=p.tolist())
    x = np.asarray(samples)
    y = np.asarray(labels)
    machine["day_samples"].append(
        {"episode": index, "x": x.tolist(), "desired": y.tolist()}
    )
    machine["day_samples"] = machine["day_samples"][-10:]
    machine["day_successes"].append(bool(hold >= config["hold_steps"]))
    machine["day_episode_means"].append(x.mean(axis=0).tolist())
    machine["day_x_sum"] = (np.asarray(machine["day_x_sum"]) + x.sum(axis=0)).tolist()
    machine["day_x_cross"] = (np.asarray(machine["day_x_cross"]) + x.T @ x).tolist()
    machine["day_x_count"] += len(x)
    state["trace"].append(
        {
            "episode": index,
            "day": day + 1,
            "steps": step + 1,
            "success": bool(hold >= config["hold_steps"]),
            "reward": reward,
        }
    )
    state["episode"] += 1
    if state["episode"] % config["episodes_per_day"] == 0:
        finish_day(machine, config, day, state["policy_name"])


def finish_day(machine, protocol, day, policy):
    n = machine["day_x_count"]
    mean = np.asarray(machine["day_x_sum"]) / n
    cov = np.asarray(machine["day_x_cross"]) / n - np.outer(mean, mean)
    reference = np.asarray(machine["reference_cov"])

    delta = np.asarray(machine["day_episode_means"]).mean(axis=0) - np.asarray(
        machine["drift_reference_mean"]
    )
    drift = float(np.sqrt(max(0, delta @ np.linalg.solve(reference, delta)) / 16))
    success = float(np.mean(machine["day_successes"]))
    past = machine["history"]
    trigger = False
    requested = 10
    if policy == "periodic":
        trigger = (day + 1) % protocol["calendar_period_days"] == 0
    elif policy == "performance_triggered":
        trigger = (
            len(past) >= 3
            and success
            < float(np.median([x["success"] for x in past[-3:]]))
            - protocol["performance_drop_trigger"]
        )
    elif policy == "unsigned_drift_triggered":
        # Empirical initial-training distribution uses the same 50-episode mean metric.
        # No held-regime outcomes or future samples enter this threshold.
        trigger = drift > machine["drift_training_threshold"]
    elif policy == "supervised_daily":
        trigger = True
        requested = 2 if day < 20 else 1
    elif policy == "unsupervised_alignment":
        _, vr = eigh(reference)
        _, vc = eigh(cov + 1e-3 * np.eye(16))
        for j in range(16):
            if np.dot(vr[:, j], vc[:, j]) < 0:
                vc[:, j] *= -1
        transform = vr @ vc.T
        proposed = np.asarray(machine["W0"]) @ transform
        if not np.allclose(proposed, machine["W"], rtol=0, atol=1e-12):
            machine["W"] = proposed.tolist()
            machine["updates"] += 1
            machine["update_cost"] += protocol["cost_per_map_update"]
    if trigger:
        count = min(
            requested,
            10,
            protocol["post_initial_label_episode_budget"] - machine["labels_used"],
            len(machine["day_samples"]),
        )
        if count > 0:
            selected = machine["day_samples"][-count:]
            x = np.concatenate([np.asarray(s["x"]) for s in selected])
            y = np.concatenate([np.asarray(s["desired"]) for s in selected])
            gram = np.asarray(machine["gram"]) + x.T @ x
            cross = np.asarray(machine["cross"]) + y.T @ x
            machine["W"] = np.linalg.solve(gram + 0.1 * np.eye(16), cross.T).T.tolist()
            machine.update(gram=gram.tolist(), cross=cross.tolist())
            machine["labels_used"] += count
            machine["updates"] += 1
            machine["calibration_cost"] += (
                protocol["cost_per_calibration_episode"] * count
            )
            machine["update_cost"] += protocol["cost_per_map_update"]
    if machine["labels_used"] > protocol["post_initial_label_episode_budget"]:
        raise AssertionError("Original global calibration episode budget exceeded")
    past.append(
        {
            "day": day + 1,
            "success": success,
            "unsigned_drift": drift,
            "labels_used": machine["labels_used"],
            "updates": machine["updates"],
        }
    )
    machine.update(
        day_samples=[],
        day_successes=[],
        day_episode_means=[],
        day_x_sum=[0.0] * 16,
        day_x_cross=np.zeros((16, 16)).tolist(),
        day_x_count=0,
    )


def advance(state, episodes):
    result = deepcopy(state)
    maximum = result["protocol"]["days"] * result["protocol"]["episodes_per_day"]
    if episodes < 0 or result["episode"] + episodes > maximum:
        raise ValueError("Episode cursor exceeds frozen original budget")
    for _ in range(episodes):
        observe_episode(result)
    return result
