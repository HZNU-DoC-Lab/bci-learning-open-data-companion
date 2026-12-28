import numpy as np
from sklearn.covariance import LedoitWolf

from bci_learning.simulation.engine import begin_day, finish_day
from bci_learning.simulation.tasks import goal


def unit_cosine(predicted, target, minimum):
    p = np.asarray(predicted, float)
    y = np.asarray(target, float)
    norm = np.linalg.norm(p, axis=-1)
    denom = np.linalg.norm(y, axis=-1)
    return np.divide(
        np.sum(p * y, axis=-1),
        norm * denom,
        out=np.full(norm.shape, np.nan),
        where=(norm >= minimum) & (denom > 0),
    )


def reference(samples, dimension):
    """First two-thirds calibration episodes fit; last third evaluate. No future day."""
    x = np.asarray(samples["x"])
    y = np.asarray(samples["desired"])
    episode = np.asarray(samples["episode"])
    if (
        x.ndim != 2
        or x.shape[1] != 16
        or y.shape != (len(x), dimension)
        or set(episode) != set(range(50))
    ):
        raise ValueError("Original shared50 calibration episodes required")
    early = []
    targets = []
    ids = []
    for i in range(50):
        ix = np.flatnonzero(episode == i)
        if len(ix) < 20:
            continue
        early.append(np.median(x[ix[:20]], axis=0))
        targets.append(y[ix[0]])
        ids.append(i)
    early = np.asarray(early)
    targets = np.asarray(targets)
    ids = np.asarray(ids)
    train = ids < 33
    evaluate = ~train
    if train.sum() < 16 or evaluate.sum() < 2:
        raise ValueError("Insufficient original chronological reference split")
    mean = early[train].mean(axis=0)
    scale = early[train].std(axis=0)
    scale[scale < 1e-8] = 1
    z = (early - mean) / scale
    # No independent calibration run folds: proposal's fixed ridge10 fallback.
    w = np.linalg.solve(
        z[train].T @ z[train] + 10 * np.eye(16), z[train].T @ targets[train]
    ).T
    fitted = z[train] @ w.T
    minimum = 0.01 * float(np.median(np.linalg.norm(fitted, axis=1)))
    prediction = z[evaluate] @ w.T
    margins = unit_cosine(prediction, targets[evaluate], minimum)
    good = np.isfinite(margins)
    score = float(np.mean(margins[good])) if good.any() else None
    residual = z[evaluate] - z[evaluate].mean(axis=0)
    cov = LedoitWolf().fit(residual).covariance_ + 1e-3 * np.eye(16)
    rng = np.random.default_rng(20261209)
    interval = (
        np.quantile(
            margins[good][
                rng.integers(int(good.sum()), size=(2000, int(good.sum())))
            ].mean(axis=1),
            [0.025, 0.975],
        ).tolist()
        if good.any()
        else [None, None]
    )
    strata = {}
    for xrow, target, margin in zip(z[evaluate], targets[evaluate], margins):
        for group in range(dimension // 2):
            v = target[2 * group : 2 * group + 2]
            if np.linalg.norm(v) == 0:
                continue
            key = stratum(v, group)
            strata.setdefault(key, []).append(
                (xrow.tolist(), float(margin) if np.isfinite(margin) else None)
            )
    return {
        "dimension": dimension,
        "mean": mean.tolist(),
        "scale": scale.tolist(),
        "weights": w.tolist(),
        "minimum_norm": minimum,
        "reference_cosine": score,
        "reference_cosine_ci95": interval,
        "reference_mean": z[evaluate].mean(axis=0).tolist(),
        "reference_qualified": bool(score is not None and score > 0.05),
        "reference_eval_margins": [float(v) for v in margins[good]],
        "reference_strata": strata,
        "covariance": cov.tolist(),
        "split": {
            "fit_episode_ids": ids[train].tolist(),
            "evaluation_episode_ids": ids[evaluate].tolist(),
            "ridge_alpha": 10,
            "reason": "original first two-thirds/final-third chronological split; no independent calibration run folds",
        },
        "phase": "median original first20 samples = first1second; truncated episodes unavailable, no future/post-outcome padding",
        "scaling_source": "fit calibration episodes only",
        "human_qualification_claimed": False,
    }


def stratum(target, group):
    angle = np.arctan2(target[1], target[0]) % (2 * np.pi)
    return str(group) + ":" + str(int(np.floor(angle / (np.pi / 4) + 0.5)) % 8)


class Observer:
    def __init__(self, probe, episodes=None):
        self.probe = probe
        self.episodes = [] if episodes is None else episodes

    def record(self, index, target, active, x, velocities, reward, success):
        p = self.probe
        row = {
            "episode": index,
            "day": index // 50 + 1,
            "phase_available": len(x) >= 20,
            "reward": float(reward),
            "success": bool(success),
            "off_target_energy": float(np.sum(np.asarray(velocities)[:, ~active] ** 2)),
            "active_groups": [bool(active[2 * g]) for g in range(p["dimension"] // 2)],
            "strata": [],
        }
        if row["phase_available"]:
            z = (np.median(np.asarray(x)[:20], axis=0) - p["mean"]) / p["scale"]
            prediction = np.asarray(p["weights"]) @ z
            cos = unit_cosine(prediction, np.asarray(target), p["minimum_norm"])
            row.update(
                features=z.tolist(),
                cosine=float(cos) if np.isfinite(cos) else None,
                signed_projection=float(
                    np.asarray(target) @ prediction / max(np.linalg.norm(target), 1e-12)
                ),
            )
            for g in range(p["dimension"] // 2):
                if active[2 * g]:
                    row["strata"].append(stratum(target[2 * g : 2 * g + 2], g))
        self.episodes.append(row)

    def days(self):
        p = self.probe
        result = []
        cov = np.asarray(p["covariance"])
        reference = p["reference_strata"]
        for day in range(1, 31):
            rows = [r for r in self.episodes if r["day"] == day]
            if not rows:
                continue
            valid = [r for r in rows if r["phase_available"]]
            keys = sorted({k for r in valid for k in r["strata"]})
            shared = []
            margins = []
            base = []
            drift = []
            for key in keys:
                current = [
                    r
                    for r in valid
                    if key in r["strata"] and r.get("cosine") is not None
                ]
                ref = [r for r in reference.get(key, []) if r[1] is not None]
                if len(current) < 5 or len(ref) < 5:
                    continue
                shared.append(key)
                margins.append(np.mean([r["cosine"] for r in current]))
                base.append(np.mean([r[1] for r in ref]))
                delta = np.mean([r["features"] for r in current], axis=0) - np.mean(
                    [r[0] for r in ref], axis=0
                )
                drift.append(float(delta @ np.linalg.solve(cov, delta) / 16))
            known = bool(p["reference_qualified"] and shared)
            c = (
                float(
                    (np.mean(margins) - np.mean(base))
                    / max(np.std(p["reference_eval_margins"]), 0.05)
                )
                if known
                else None
            )
            x = np.array([r["features"] for r in valid])
            unconditioned_mean = (
                float(
                    np.sqrt(
                        np.maximum(
                            0,
                            (x.mean(axis=0) - p.get("reference_mean", np.zeros(16)))
                            @ np.linalg.solve(
                                cov,
                                x.mean(axis=0) - p.get("reference_mean", np.zeros(16)),
                            ),
                        )
                        / 16
                    )
                )
                if len(x)
                else None
            )
            current_cov = np.cov(x, rowvar=False) if len(x) > 1 else None
            result.append(
                {
                    "day": day,
                    "episodes": len(rows),
                    "successes": sum(r["success"] for r in rows),
                    "early_phase_available": len(valid),
                    "cosine_available": sum(r.get("cosine") is not None for r in valid),
                    "reference_qualified": p["reference_qualified"],
                    "shared_strata": shared,
                    "C": c,
                    "C_status": "estimable"
                    if known
                    else (
                        "reference_below_original_cosine_threshold"
                        if not p["reference_qualified"]
                        else "no_shared_direction_stratum_with5_attempts"
                    ),
                    "D_mean_target_conditioned": float(np.sqrt(np.mean(drift)))
                    if shared
                    else None,
                    "D_mean_unconditioned": unconditioned_mean,
                    "D_cov_unconditioned": float(
                        np.linalg.norm(current_cov - cov)
                        / max(np.linalg.norm(cov), 1e-6)
                    )
                    if current_cov is not None
                    else None,
                    "mean_off_target_energy": float(
                        np.mean([r["off_target_energy"] for r in rows])
                    ),
                    "signed_projection_descriptive": float(
                        np.mean([r["signed_projection"] for r in valid])
                    )
                    if valid
                    else None,
                }
            )
        return result


def observe_episode(state, observer):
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
        finish_day(machine, config, day, state["policy_name"])
