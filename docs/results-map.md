[Original command paths / 原始命令路径](runtime.md)

# Figures and analyses

[English](../README.md) · [中文](../README.zh-CN.md) · [Methods](methods.md) · **Figures and analyses** · [Reproduction guide](reproduction.md) · [Data sources](data-availability.md) · [Downloads](../DOWNLOADS.md)

## Redraw a figure

From the repository root, use `python plot.py Fig2` for one figure or `python plot.py` for all six. These commands read the aggregate files below. They write new PNG, PDF and SVG files to `build/figures/`. The links in the last column open the published versions. The full run also writes `build/results/key-estimates.csv` with 11 estimates.

| Figure | Analysis | Inputs | Plot script | Output |
|---|---|---|---|---|
| 1 | Practice and attendance | [sample](../data/aggregates/figures/sample.csv), [visits](../data/aggregates/figures/visits.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [illustration](../figures/artwork/Fig1a.png) | [Fig1](../src/bci_learning/visualization/by_figure/Fig1.R) | [PNG](../figures/main/Fig1.png) · [PDF](../figures/main/Fig1.pdf) · [SVG](../figures/main/Fig1.svg) |
| 2 | Same-trial offline replay | [sample](../data/aggregates/figures/sample.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [illustration](../figures/artwork/Fig2b.png) | [Fig2](../src/bci_learning/visualization/by_figure/Fig2.R) | [PNG](../figures/main/Fig2.png) · [PDF](../figures/main/Fig2.pdf) · [SVG](../figures/main/Fig2.svg) |
| 3 | Next-visit prediction and controls | [outcomes](../data/aggregates/figures/outcomes.csv) | [Fig3](../src/bci_learning/visualization/by_figure/Fig3.R) | [PNG](../figures/main/Fig3.png) · [PDF](../figures/main/Fig3.pdf) · [SVG](../figures/main/Fig3.svg) |
| S1 | Interval coverage and update costs | [diagnostics](../data/aggregates/figures/diagnostics.csv), [resources](../data/aggregates/figures/resources.csv) | [FigS1](../src/bci_learning/visualization/by_figure/FigS1.R) | [PNG](../figures/supplementary/FigS1.png) · [PDF](../figures/supplementary/FigS1.pdf) · [SVG](../figures/supplementary/FigS1.svg) |
| S2 | Paired policy comparisons | [policy](../data/aggregates/figures/policy.csv) | [FigS2](../src/bci_learning/visualization/by_figure/FigS2.R) | [PNG](../figures/supplementary/FigS2.png) · [PDF](../figures/supplementary/FigS2.pdf) · [SVG](../figures/supplementary/FigS2.svg) |
| S3 | Return with and without the baseline transition | [return](../data/aggregates/figures/return.csv) | [FigS3](../src/bci_learning/visualization/by_figure/FigS3.R) | [PNG](../figures/supplementary/FigS3.png) · [PDF](../figures/supplementary/FigS3.pdf) · [SVG](../figures/supplementary/FigS3.svg) |

The [panel index](../data/panels/Panel_index.csv) identifies the source rows, artwork and drawing script for every panel. [All figures](overview.png) gives a visual overview.

## Recompute the analyses

The [reproduction guide](reproduction.md) lists software, input formats and checks for each command. Here `../sessions` is the directory of [Figshare recordings](data-availability.md), `../aligned` contains aligned records from separate studies, and each output name denotes a new local directory outside the repository.

### Behaviour, replay and development forecasts

```sh
python -m bci_learning human --raw ../sessions --out ../human-results
python -m bci_learning compare --human ../human-results
```

| Paper location | Computation and sample | Files in `../human-results` |
| --- | --- | --- |
| Fig. 1, Fig. S3 and Note S2.1 | [Visit comparisons](../src/bci_learning/visits/comparisons.py) for 62 people, 577 visits and 515 consecutive pairs. Attendance changes across visits. The return analyses compare each opening run with the previous opening and closing runs, then omit the first transition in a sensitivity analysis. The original 42-person estimates overlap the expanded cohort. | `expanded.json`, `development.json` |
| Fig. 2 and Note S1.1 | [Offline replay](../src/bci_learning/eeg/cross_session.py) varies the calibration visit while keeping test trials fixed. The expanded comparison includes 58 people and 418 test visits. The original comparison includes 40 people and 277 test visits. Balanced accuracy measures cue classification offline. | `expanded.json`, `development.json` |
| Fig. 3a–c, Table S1 and Notes S1.2–S1.4, S3.1 | [Grouped model selection](../src/bci_learning/prediction/selection.py) and [Brier loss](../src/bci_learning/prediction/evaluation.py). The primary analysis uses 27 people and 165 transitions. The sensitivity analysis uses 28 and 174. The separate history analysis uses 41 and 307. Gains in Fig. 3b–d are 1,000 times the values in Table S1. | `prediction.json` |
| Fig. 3d and Table S1 | [Seven diagnostic checks](../src/bci_learning/prediction/controls.py), one realisation each. Six compare against the magnitude model. The nuisance-only check compares against the training mean. The separate conditional coefficient measures association. | `controls.json`, `conditional.json` |
| Fig. S1a–b | [Interval coverage](../src/bci_learning/prediction/coverage.py) at four settings, with 500 independent validation draws per setting. Corrected coverage averaged 93.6% for nominal 95% intervals. The intervals condition on fitted predictions. | `interval.json` |

### Exploratory forecasts and external comparability

```sh
python -m bci_learning exploratory --raw ../sessions --out ../exploratory-results
python -m bci_learning compare --exploratory ../exploratory-results
python -m bci_learning screening --input ../aligned --out ../screening-results --check
```

| Paper location | Inputs and interpretation | Output |
| --- | --- | --- |
| Table S5 and Notes S2.1, S3.3 | [Exploratory forecasts](../src/bci_learning/prediction/exploratory.py) for participants outside model development in the same study. The history comparison uses 19 people and 144 transitions. The neural comparison uses a subset of 10 and 73. Compare losses within rows. The planned confirmatory test stopped at eligibility. | `../exploratory-results/table-s5.csv` with three aggregate rows. The [check](../src/bci_learning/prediction/s5_check.py) accepts an optional `--reference FILE` for comparison with an independent aggregate CSV. |
| Table S3 | [Screening statistics](../src/bci_learning/screening.py) require lawful, study-specific intermediate records described in the [data guide](data-availability.md). [Prepare the inputs](screening.md) before running the command. The remaining entries describe differences between tasks. These studies supply no equivalent test of Fig. 3. | `../screening-results/screening.json` |

### Policy simulations

```sh
python -m bci_learning simulate --out ../simulation-results --selection
python -m bci_learning compare --simulation ../simulation-results
```

| Paper location | Computation and unit | Files in `../simulation-results` |
| --- | --- | --- |
| Notes S1.5–S1.8 and S3.2 | [Learner and policy models](../src/bci_learning/simulate.py) generate the inputs. The optional [selection step](../src/bci_learning/simulation/selection.py) evaluates 16 penalty pairs in 15,360 runs separately from Table S4. Omitting `--selection` uses the reported penalty pair (10, 10). | `simulated-models.json`, plus `selection.json` with selection |
| Table S4 and Note S2.2 | [Trajectory audit](../src/bci_learning/simulation/audit.py) counts all seven policies and the three matrix-only variants. The paper reports 16,800 finite matrix trajectories and 11,752 finite plus eight divergent GRU trajectories. | `matrix.jsonl`, `gru.jsonl` and the two `*-audit.json` files |
| Fig. S1c–d, Fig. S2 and Table S2 | [Paired contrasts](../src/bci_learning/simulation/effects.py) use eight held-out settings. Resource use describes the selective policy. Net reward subtracts costs and compares policies within the same learner. Two GRU comparisons retain 29 complete seeds each, the others 30. | `*-paired.csv`, `*-effects.csv` for each learner, plus `*-trajectories.csv` when daily endpoints are present |

Run `python -m bci_learning.simulation.audit --simulation ../simulation-results --out ../audit-results` to recompute ledger summaries from both JSONL files without training. The simulations test policies in model learners. A delayed test in human learners would require new data.
