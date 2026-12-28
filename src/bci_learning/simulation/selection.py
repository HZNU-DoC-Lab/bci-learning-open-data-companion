import numpy as np

GRID = [0.0, 0.1, 1.0, 10.0]


def choose(frame):
    keys = ["dimension", "seed", "regime", "lambda_stability", "lambda_preservation"]
    expected = {
        (d, s, f"LHS{r:02d}", ls, la)
        for d in [2, 4]
        for s in range(30)
        for r in range(16)
        for ls in GRID
        for la in GRID
    }
    if (
        frame.duplicated(keys).any()
        or set(frame[keys].itertuples(index=False, name=None)) != expected
    ):
        raise ValueError(
            "Complete original16 lambda pairs x16 discovery regimes x30 seeds x2 dimensions required"
        )
    for key, expected_value in (
        ("architecture", "matrix"),
        ("role", "discovery"),
        ("ablation", "none"),
        ("policy", "learning_aware"),
        ("episodes", 1500),
        ("status", "finite"),
    ):
        if not frame[key].eq(expected_value).all():
            raise ValueError(f"Ineligible {key} in policy selection")
    for key in ("forecaster_sha256", "initial_state_sha256", "fixed_parent_sha256"):
        if not frame[key].astype(str).str.fullmatch("[a-f0-9]{64}").all():
            raise ValueError(f"Missing or malformed {key}")
    values = frame[
        [
            "paired_delta_net_per_episode",
            "net_reward_per_episode",
            "label_episodes",
            "successes",
            "fallback_days",
        ]
    ]
    if not np.isfinite(values.to_numpy(float)).all():
        raise ValueError("Nonfinite selection result")
    if not (
        frame.label_episodes.isin(range(51))
        & frame.successes.isin(range(1501))
        & frame.fallback_days.isin(range(31))
    ).all():
        raise ValueError("Invalid selection count")
    if frame["forecaster_sha256"].nunique() != 1:
        raise ValueError("Candidate forecaster changed across original comparison")
    grouped = frame.groupby(["dimension", "seed", "regime"])
    if (grouped["fixed_parent_sha256"].nunique() != 1).any() or (
        grouped["initial_state_sha256"].nunique() != 1
    ).any():
        raise ValueError("Original policy candidates lost their paired common source")
    if frame.groupby(["dimension", "seed"]).initial_state_sha256.nunique().ne(1).any():
        raise ValueError("Calibration changed across paired settings")
    baseline = frame.net_reward_per_episode - frame.paired_delta_net_per_episode
    parents = baseline.groupby([frame[k] for k in keys[:3]])
    if not np.allclose(parents.min(), parents.max(), atol=1e-10, rtol=1e-12):
        raise ValueError("Delta does not refer to the same fixed parent")
    rng = np.random.default_rng(20261209)
    draw = rng.integers(30, size=(2000, 30))
    scores = []
    for (ls, la), g in frame.groupby(
        ["lambda_stability", "lambda_preservation"], sort=True
    ):
        seed = (
            g.groupby("seed")["paired_delta_net_per_episode"]
            .mean()
            .sort_index()
            .to_numpy()
        )
        ci = np.quantile(seed[draw].mean(axis=1), [0.025, 0.975])
        scores.append(
            {
                "lambda_stability": float(ls),
                "lambda_preservation": float(la),
                "mean_net_reward_per_episode": float(
                    g["net_reward_per_episode"].mean()
                ),
                "mean_delta_vs_fixed": float(seed.mean()),
                "ci95_low": float(ci[0]),
                "ci95_high": float(ci[1]),
                "mean_label_episodes": float(g["label_episodes"].mean()),
                "mean_fallback_days": float(g["fallback_days"].mean()),
                "mean_success": float(g["successes"].mean() / 1500),
            }
        )
    selected = sorted(
        scores,
        key=lambda r: (
            -r["mean_net_reward_per_episode"],
            r["lambda_stability"],
            r["lambda_preservation"],
        ),
    )[0]
    return scores, selected
