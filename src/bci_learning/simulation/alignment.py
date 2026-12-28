import numpy as np

from bci_learning.simulation.engine import begin_day, finish_day
from bci_learning.simulation.tasks import goal


def symmetric_power(cov, power):
    a = np.asarray(cov, float)
    if (
        a.ndim != 2
        or a.shape[0] != a.shape[1]
        or not np.allclose(a, a.T, rtol=1e-10, atol=1e-10)
    ):
        raise ValueError("Finite symmetric SPD covariance required")
    values, vectors = np.linalg.eigh(a)
    if not np.isfinite(values).all() or values.min() <= 0:
        raise ValueError(
            "SPD covariance required; no silent negative eigenvalue repair"
        )
    return (vectors * (values**power)) @ vectors.T


def causal_transport(reference, current, reference_mean, current_mean):
    # Current and reference inputs contain only completed-day sensor statistics.
    transform = symmetric_power(reference, 0.5) @ symmetric_power(current, -0.5)
    offset = np.asarray(reference_mean) - transform @ np.asarray(current_mean)
    return transform, offset


def finish_affine_day(machine, protocol, day):
    n = machine["day_x_count"]
    mean = np.asarray(machine["day_x_sum"]) / n
    covariance = np.asarray(machine["day_x_cross"]) / n - np.outer(mean, mean)
    covariance = (covariance + covariance.T) / 2 + 1e-3 * np.eye(len(mean))
    transform, offset = causal_transport(
        machine["reference_cov"], covariance, machine["reference_mean"], mean
    )
    w0 = np.asarray(machine["W0"])
    proposed = w0 @ transform
    bias = w0 @ offset
    if not np.allclose(proposed, machine["W"], rtol=0, atol=1e-12) or not np.allclose(
        bias, machine.get("action_bias", np.zeros(len(bias))), rtol=0, atol=1e-12
    ):
        machine["W"] = proposed.tolist()
        machine["action_bias"] = bias.tolist()
        machine["updates"] += 1
        machine["update_cost"] += protocol["cost_per_map_update"]
    finish_day(machine, protocol, day, "fixed")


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
        velocity = np.clip(
            w @ x + np.asarray(machine.get("action_bias", [0.0] * dimension)), -1.0, 1.0
        )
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
        finish_affine_day(machine, config, day)
