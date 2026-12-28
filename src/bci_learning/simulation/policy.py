from copy import deepcopy

import numpy as np

from bci_learning.prediction.forecast import predict
from bci_learning.simulation.engine import begin_day
from bci_learning.simulation.engine import finish_day as baseline_finish_day
from bci_learning.simulation.observer import Observer, unit_cosine
from bci_learning.simulation.tasks import goal


class PolicyObserver(Observer):
    def record(self, index, target, active, x, velocities, reward, success):
        super().record(index, target, active, x, velocities, reward, success)
        self.episodes[-1]["task_target"] = np.asarray(target).tolist()


def ridge_candidate(machine, x, y, templates, stability, preservation):
    w = np.asarray(machine["W"])
    gram = np.asarray(machine["gram"]) + x.T @ x
    cross = np.asarray(machine["cross"]) + y.T @ x
    penalty = stability * np.eye(16)
    if templates:
        means = np.stack([x[0] for x in templates])
        penalty += preservation * (means.T @ means) / len(means)
    proposed = np.linalg.solve(
        gram + 0.1 * np.eye(16) + penalty, (cross + w @ penalty).T
    ).T
    return proposed, gram, cross


def accept_candidate(old, new, x, y, templates):
    target_norm = np.linalg.norm(y, axis=1)
    keep = target_norm > 0
    if not keep.any():
        return False, {"reason": "no held calibration direction"}
    before = unit_cosine(x[keep] @ old.T, y[keep], 1e-12)
    after = unit_cosine(x[keep] @ new.T, y[keep], 1e-12)
    available = np.isfinite(before) & np.isfinite(after)
    if not available.any():
        return False, {"reason": "near-zero held prediction"}
    improvements = float(np.mean(after[available] - before[available]))
    worst = 0.0
    for mean, target in templates:
        prior = float(unit_cosine(old @ mean, target, 1e-12))
        changed = float(unit_cosine(new @ mean, target, 1e-12))
        if not np.isfinite(prior) or not np.isfinite(changed):
            return False, {"reason": "unavailable protected template direction"}
        worst = max(worst, (prior - changed) / max(abs(prior), 0.05))
    return bool(improvements > 0 and worst <= 0.05), {
        "held_cosine_improvement": improvements,
        "maximum_relative_template_degradation": float(worst),
        "held_samples": int(available.sum()),
        "protected_templates": len(templates),
        "acceptance": "strict direction improvement; no protected template exceeds original5percent loss",
    }


def templates_for(observer, day, reference_success):
    rows = [
        r for r in observer.episodes if r["day"] == day + 1 and r["phase_available"]
    ]
    p = observer.probe
    result = []
    for key in sorted({key for r in rows for key in r["strata"]}):
        group = [r for r in rows if key in r["strata"]]
        if len(group) < 5 or np.mean([r["success"] for r in group]) < max(
            0, reference_success - 0.1
        ):
            continue
        x = np.mean(
            [np.asarray(r["features"]) * p["scale"] + p["mean"] for r in group], axis=0
        )
        y = np.mean([r["task_target"] for r in group], axis=0)
        if np.linalg.norm(y) > 0:
            result.append((x, y))
    return result


def finish_policy_day(machine, protocol, day, policy, observer, settings):
    # Only completed episode observations, public target structure and previously frozen models are inputs.
    samples = deepcopy(machine["day_samples"])
    past = deepcopy(machine["history"])
    baseline_finish_day(machine, protocol, day, "fixed")
    current = machine["history"][-1]
    features = observer.days()[-1]
    c = features["C"]
    previous_c = past[-1].get("C") if past else None
    reference_success = settings["reference_success"]
    row = {
        **features,
        "last_success": current["success"],
        "log_practice": float(np.log1p((day + 1) * 50)),
        "participant": str(settings["seed"]),
        "origin": day + 1,
        "next_session": day + 2,
        "latest_feature_session": day + 1,
    }
    model = (
        settings["models"].get("F")
        if c is not None and settings["ablation"] != "without_signed"
        else None
    )
    model = model or settings["models"]["B2_all"]
    forecast = float(predict(model, [row])[0])
    c_known = (
        c is not None
        and previous_c is not None
        and settings["ablation"] != "without_signed"
    )
    prior_success = (
        float(np.median([r["success"] for r in past[-3:]])) if len(past) >= 3 else None
    )
    performance_fall = (
        prior_success is not None and current["success"] < prior_success - 0.1
    )
    drift_fall = current["unsigned_drift"] > machine["drift_training_threshold"]
    safety = current["success"] < reference_success - 0.1
    predicted_fall = forecast < reference_success - 0.1
    if settings["ablation"] == "without_prediction_trigger":
        predicted_fall = safety
    day_rewards = [
        np.mean([r["reward"] for r in observer.episodes if r["day"] == d])
        for d in range(max(1, day - 1), day + 1)
    ]
    reward = float(
        np.mean([r["reward"] for r in observer.episodes if r["day"] == day + 1])
    )
    stable_reward = not day_rewards or reward >= float(np.median(day_rewards))
    if c_known:
        if c > previous_c and stable_reward and not safety:
            trigger = False
            reason = "compatibility_rising_and_reward_stable_hold"
        else:
            trigger = bool((c < previous_c and predicted_fall) or safety)
            reason = "signed_decline_and_frozen_prediction_or_safety"
    else:
        trigger = bool(drift_fall or performance_fall)
        reason = "original_unsigned_drift_or_performance_fallback"
    event = {
        "day": day + 1,
        "C": c,
        "previous_C": previous_c,
        "forecast_next_success": forecast,
        "forecast_features_available_through_day": day + 1,
        "fallback": not c_known,
        "trigger": trigger,
        "reason": reason,
        "reference_success": reference_success,
        "safety_reference_drop": 0.1,
        "label_episodes_requested": 0,
        "accepted": False,
    }
    if trigger:
        count = min(
            10,
            protocol["post_initial_label_episode_budget"] - machine["labels_used"],
            len(samples),
        )
        # Original shared daily/global budgets. Evaluation episodes are also charged labels.
        if count >= 3:
            selected = samples[-count:]
            split = max(1, int(np.floor(count * 2 / 3)))
            train = selected[:split]
            evaluation = selected[split:]
            x = np.concatenate([np.asarray(r["x"]) for r in train])
            y = np.concatenate([np.asarray(r["desired"]) for r in train])
            tx = np.concatenate([np.asarray(r["x"]) for r in evaluation])
            ty = np.concatenate([np.asarray(r["desired"]) for r in evaluation])
            templates = templates_for(observer, day, reference_success)
            preservation = (
                0.0
                if settings["ablation"] == "without_preservation"
                else settings["lambda_preservation"]
            )
            candidate, gram, cross = ridge_candidate(
                machine, x, y, templates, settings["lambda_stability"], preservation
            )
            accepted, check = accept_candidate(
                np.asarray(machine["W"]), candidate, tx, ty, templates
            )
            machine["labels_used"] += count
            machine["calibration_cost"] += (
                count * protocol["cost_per_calibration_episode"]
            )
            if accepted:
                machine.update(
                    W=candidate.tolist(), gram=gram.tolist(), cross=cross.tolist()
                )
                machine["updates"] += 1
                machine["update_cost"] += protocol["cost_per_map_update"]
            event.update(
                label_episodes_requested=count,
                accepted=accepted,
                acceptance_check=check,
                chronological_fit_episode_ids=[r["episode"] for r in train],
                held_episode_ids=[r["episode"] for r in evaluation],
            )
    if machine["labels_used"] > 50:
        raise AssertionError("Original50 post-initial label budget exceeded")
    current.update(
        C=c,
        forecast_next_success=forecast,
        labels_used=machine["labels_used"],
        updates=machine["updates"],
    )
    machine.setdefault("policy_events", []).append(event)


def observe_episode(state, observer, settings):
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
    observed_velocities = []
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
        observed_velocities.append(velocity.copy())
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
    observer.record(
        index,
        target,
        active,
        x,
        observed_velocities,
        reward,
        hold >= config["hold_steps"],
    )
    state["episode"] += 1
    if state["episode"] % config["episodes_per_day"] == 0:
        finish_policy_day(
            machine, config, day, state["policy_name"], observer, settings
        )
