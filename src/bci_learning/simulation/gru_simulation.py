import numpy as np

from bci_learning.simulation.engine import begin_day, finish_day
from bci_learning.simulation.policy import finish_policy_day
from bci_learning.simulation.tasks import goal


def observe(
    state, learner, observer=None, settings=None, calibration=False, index=None
):
    protocol = state["protocol"]
    reg = state["regime"]
    dimension = state["dimension"]
    i = state["episode"] if index is None else index
    if not calibration and i // 50 != state["day"]:
        begin_day(state, i // 50)
    # Same policy-independent, fixed-length target and disturbance stream as matrix.
    rng = np.random.default_rng(
        np.random.SeedSequence(
            [20261207, dimension, state["seed"], reg["index"], i, 31]
        )
    )
    target, active = goal(rng, dimension)
    intent = rng.normal(
        scale=protocol["numerical_assumptions"]["intent_noise_sd"], size=(200, 16)
    )
    noise = rng.normal(scale=reg["noise_sd"], size=(200, 16))
    machine = state["machine"]
    h = np.asarray(state["environment"]["H"])
    bias = np.asarray(state["environment"]["bias"])
    w = np.asarray(machine["W"])
    position = np.zeros(dimension)
    last = np.zeros(dimension)
    last_reward = 0.0
    hold = 0
    reward = 0.0
    xs = []
    ys = []
    zs = []
    vel = []
    learner.reset()
    for step in range(protocol["max_steps"]):
        error = target - position
        desired = np.clip(error, -1.0, 1.0)
        z = learner.sample(error, last, last_reward, noise=intent[step])
        x = h @ z + bias + noise[step]
        v = np.clip(w @ x, -1.0, 1.0)
        position += protocol["step_seconds"] * v
        current = -float(
            error @ error + 0.01 * (v @ v) + 0.02 * np.sum(v[~active] ** 2)
        )
        hold = hold + 1 if np.linalg.norm(target - position) < 0.05 else 0
        if hold >= 5:
            current += 1.0
        learner.observe_reward(current)
        reward += current
        last = v
        last_reward = current
        xs.append(x)
        ys.append(desired)
        zs.append(z)
        vel.append(v)
        if hold >= 5:
            break
    loss = learner.finish()
    x = np.asarray(xs)
    y = np.asarray(ys)
    record = {
        "episode": i,
        "day": i // 50 + 1,
        "steps": step + 1,
        "success": hold >= 5,
        "reward": reward,
        "learner_loss": loss,
    }
    if calibration:
        return x, y, np.asarray(zs), np.asarray(vel), record
    machine["day_samples"].append(
        {"episode": i, "x": x.tolist(), "desired": y.tolist()}
    )
    machine["day_samples"] = machine["day_samples"][-10:]
    machine["day_successes"].append(bool(hold >= 5))
    machine["day_episode_means"].append(x.mean(axis=0).tolist())
    machine["day_x_sum"] = (np.asarray(machine["day_x_sum"]) + x.sum(axis=0)).tolist()
    machine["day_x_cross"] = (np.asarray(machine["day_x_cross"]) + x.T @ x).tolist()
    machine["day_x_count"] += len(x)
    state["trace"].append(record)
    state["episode"] += 1
    if observer is not None:
        observer.record(i, target, active, x, vel, reward, hold >= 5)
    if state["episode"] % 50 == 0:
        if state["policy_name"] == "learning_aware":
            finish_policy_day(
                machine, protocol, i // 50, state["policy_name"], observer, settings
            )
        else:
            finish_day(machine, protocol, i // 50, state["policy_name"])
