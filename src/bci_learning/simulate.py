"""CPU replay of the two learner families. No human inputs."""

import itertools
import json
from copy import deepcopy
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path

import numpy as np
import pandas as pd

from bci_learning.prediction.forecast import NonestimableFit
from bci_learning.simulation import engine, policy
from bci_learning.simulation import forecast as sf
from bci_learning.simulation import observer as obs
from bci_learning.simulation.calibration import matrix, protocol, recurrent
from bci_learning.simulation.contracts import fingerprint
from bci_learning.simulation.audit import export_audit
from bci_learning.simulation.design import ABLATIONS
from bci_learning.simulation.effects import effects as effects
from bci_learning.simulation.gru_learner import Learner
from bci_learning.simulation.gru_simulation import observe
from bci_learning.simulation.selection import GRID, choose
from bci_learning.simulation.tasks import ALL_POLICIES
from bci_learning.simulation.trajectories import day_metrics


def means(data):
    return np.stack([data["x"][data["episode"] == i].mean(axis=0) for i in range(50)])


@lru_cache(maxsize=1)
def prepare(architecture, d, s):
    cfg = protocol()
    initial, data, success = matrix(cfg, d, s)
    if architecture == "matrix":
        return initial, data, success, None
    initial, data, success, learner = recurrent(cfg, initial, means(data))
    return initial, data, success, learner.state()


def trajectory(
    architecture,
    d,
    s,
    index,
    name,
    models=None,
    ablation="none",
    weights=(10.0, 10.0),
    steps=1500,
):
    cfg = protocol()
    if (
        architecture not in ("matrix", "gru")
        or name not in ALL_POLICIES
        or d not in (2, 4)
        or not 0 <= index < 28
        or not 0 <= s < 30
        or not 1 <= steps <= 1500
    ):
        raise ValueError("Invalid design cell")
    if ablation not in ABLATIONS or (
        ablation != "none" and (architecture != "matrix" or name != "learning_aware")
    ):
        raise ValueError("Unknown ablation")
    reg = dict(cfg["regimes"][index], index=index)
    initial, data, success, snapshot = prepare(architecture, d, s)
    initial = deepcopy(initial)
    if architecture == "gru":
        learner = Learner.restore(deepcopy(snapshot))
        learner.rate = reg["learning_rate"]
        for group in learner.optimizer.param_groups:
            group["lr"] = learner.rate
    state = engine.initialize(initial, cfg, reg, "fixed", means(data))
    state["policy_name"] = name
    observe_fixed = architecture == "matrix" and name == "fixed" and index < 16
    adaptive = name == "learning_aware"
    if adaptive and not models:
        raise ValueError("Fit the discovery simulator first")
    observer = (
        policy.PolicyObserver(obs.reference(data, d))
        if adaptive or observe_fixed
        else None
    )
    settings = dict(
        dimension=d,
        seed=s,
        models=models,
        reference_success=success,
        lambda_stability=weights[0],
        lambda_preservation=weights[1],
        ablation=ablation,
    )
    result = dict(
        architecture=architecture,
        dimension=d,
        seed=s,
        regime=reg["regime"],
        role=reg["role"],
        policy=name,
        ablation=ablation,
        initial_state_sha256=fingerprint(initial),
    )
    try:
        for i in range(steps):
            if architecture == "gru":
                observe(state, learner, observer, settings)
            elif adaptive:
                policy.observe_episode(state, observer, settings)
            elif observe_fixed:
                obs.observe_episode(state, observer)
            else:
                engine.observe_episode(state)
            if not np.isfinite(state["trace"][-1]["reward"]):
                raise FloatingPointError("Nonfinite reward")
    except FloatingPointError as exc:
        return dict(result, status="nonfinite", reason=str(exc), episode=i), []
    m = state["machine"]
    trace = state["trace"]
    cost = m["calibration_cost"] + m["update_cost"]
    assert len(trace) == steps and m["labels_used"] <= 50
    result.update(
        status="finite" if steps == 1500 else "fixture",
        episodes=steps,
        successes=sum(int(r["success"]) for r in trace),
        net_reward_per_episode=(sum(r["reward"] for r in trace) - cost) / steps,
        label_episodes=m["labels_used"],
        map_updates=m["updates"],
        fallback_days=sum(r["fallback"] for r in m.get("policy_events", [])),
    )
    if steps == 1500:
        result.update(day_metrics(trace, m["history"]))
    rows = []
    if observe_fixed and steps == 1500:
        days = observer.days()
        for a, b in zip(days, days[1:]):
            rows.append(
                dict(
                    a,
                    participant=str(s),
                    dimension=d,
                    regime=reg["regime"],
                    origin=a["day"],
                    next_session=b["day"],
                    latest_feature_session=a["day"],
                    last_success=a["successes"] / 50,
                    log_practice=float(np.log1p(a["day"] * 50)),
                    k=b["successes"],
                    n=50,
                )
            )
    return result, rows


def train(rows):
    expected = set(
        itertools.product(
            (2, 4),
            map(str, range(30)),
            (f"LHS{r:02d}" for r in range(16)),
            range(1, 30),
        )
    )
    if (
        len(rows) != len(expected)
        or {(r["dimension"], r["participant"], r["regime"], r["origin"]) for r in rows}
        != expected
    ):
        raise ValueError("Incomplete discovery block")
    if any(
        r["origin"] + 1 != r["next_session"]
        or r["latest_feature_session"] != r["origin"]
        or r["n"] != 50
        or r["k"] not in range(51)
        for r in rows
    ):
        raise ValueError("Inconsistent discovery time or outcome")
    common = [r for r in rows if r["C"] is not None and np.isfinite(r["C"])]
    models = {"B2_all": sf.evaluate(rows, sf.BASE)[1]}
    if len(set(r["participant"] for r in common)) >= 6 and len(common) >= 30:
        try:
            base = sf.evaluate(common, sf.BASE)[1]
            full = sf.evaluate(common, sf.FULL)[1]
            models.update(B2_common=base, F=full)
        except NonestimableFit:
            pass
    return models


def run(out, selection=False):
    """Run the published grid serially, reusing paired parents within this run."""
    if find_spec("torch") is None:
        raise RuntimeError(
            "The full simulation includes GRU trajectories. Install docs/requirements-gru.txt first."
        )
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)

    def save(name, obj):
        (out / name).write_text(
            json.dumps(obj, allow_nan=False, default=lambda v: v.tolist())
        )

    cells = list(itertools.product((2, 4), range(30), range(28)))
    parents = {}
    rows = []
    for d, s, i in cells:
        if i >= 16:
            continue
        r, t = trajectory("matrix", d, s, i, "fixed")
        parents[d, s, i] = r
        rows.extend(t)
    models = train(rows)
    save("simulated-models.json", models)
    selected = {}
    weights = (10.0, 10.0)
    if selection:
        candidates = []
        for (d, s, i), parent in parents.items():
            for a, b in itertools.product(GRID, repeat=2):
                r, _ = trajectory(
                    "matrix", d, s, i, "learning_aware", models, weights=(a, b)
                )
                candidates.append(
                    dict(
                        r,
                        lambda_stability=a,
                        lambda_preservation=b,
                        forecaster_sha256=fingerprint(models),
                        fixed_parent_sha256=fingerprint(parent),
                        paired_delta_net_per_episode=r["net_reward_per_episode"]
                        - parent["net_reward_per_episode"],
                    )
                )
                if (a, b) == weights:
                    selected[d, s, i] = r
        scores, winner = choose(pd.DataFrame(candidates))
        save("selection.json", scores)
        if (winner["lambda_stability"], winner["lambda_preservation"]) != weights:
            raise ValueError("Selection differs from publication")
    for arch in ("matrix", "gru"):
        path = out / (arch + ".jsonl")
        with path.open("x", encoding="utf-8") as log:
            for d, s, i in cells:
                for name in ALL_POLICIES:
                    for ab in (
                        ABLATIONS
                        if arch == "matrix" and name == "learning_aware"
                        else ["none"]
                    ):
                        r = None
                        if arch == "matrix" and ab == "none":
                            if name == "fixed":
                                r = parents.get((d, s, i))
                            if name == "learning_aware":
                                r = selected.get((d, s, i))
                        if r is None:
                            r = trajectory(arch, d, s, i, name, models, ab)[0]
                        print(
                            json.dumps(
                                r, allow_nan=False, default=lambda v: v.tolist()
                            ),
                            file=log,
                            flush=True,
                        )
        export_audit(path, arch, out)
