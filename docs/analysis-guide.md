# Study details and original commands

[Home](../README.md) · [Runtime paths](runtime.md)

Run the original commands below in the directory created by `python run.py prepare --out outputs/native`. The links open the corresponding files in this release.

## Main findings

**Reading Figure 1** · The average hit rate rose across visits (c), but attendance fell from 62 to 37 by visit 11 (d). Panel e compares each participant with their own earlier performance. The first block of a new visit was **2.15 percentage points above** the previous opening and **4.08 points below** the previous close.

![Figure 1. Cursor task, first-to-last improvement, online success, attendance and within-person change](../figures/main/Fig1.png)

**Practice.** Across 577 visits, 44 of 62 people improved from their first visit to their last. The mean within-person gain was 11.62 percentage points (95% interval 6.66 to 16.43). Excluding the transition from baseline gave return differences of +0.83 and −4.42 points. Whether the gap from the previous close narrowed with practice remained uncertain (adjusted *P* = 0.070, [Fig. S3](../figures/supplementary/FigS3.png)).

**Calibration.** Across 418 matched test visits from 58 people, same-day calibration raised balanced accuracy by 5.51 points over initial calibration and 3.94 over the most recent prior calibration. [Figure 2](../figures/main/Fig2.png) isolates the decoder comparison on recorded trials. The effect on live control remains unknown.

**Forecasting.** For 27 of 42 development participants (165 transitions), history and signal quality reduced Brier loss by 10.62% relative to the training mean. Adding drift direction to a model that already used drift magnitude increased loss by 0.94% ([Fig. 3](../figures/main/Fig3.png)). Lower loss means a better forecast.

[Supplementary Table S5](reproduction.md#table-s5) reports two exploratory analyses in the same study. The planned confirmatory test stopped at eligibility. Even after fallback calibration, only 10 of 20 reserved participants qualified for the neural comparison. Adding the 27 development participants gave 37 overall. The study required at least 15 in the reserved group and 40 overall.

| Exploratory sample | Result |
| --- | --- |
| History and recording quality · 19 people, 144 transitions | Loss fell 9.47% against the development mean and 0.73% against the last visit alone. The interval for the latter gain included zero. |
| Signed direction · 10 of those 19 people, 73 transitions | Adding direction increased loss by 0.09%. Two people improved. The interval for the mean gain included zero. |

**Simulation.** Selective updating earned more net reward than periodic updating for the matrix learner and less for the gated recurrent unit (GRU) learner. Daily supervised calibration outperformed selective updating in both. All 16,800 matrix trajectories and 11,752 of 11,760 GRU trajectories produced finite values. The other 8 GRU trajectories produced non-finite values. Comparisons use complete paired seeds within each model. The two reward scales differ. See [Figure S2](../figures/supplementary/FigS2.png).

## Getting started

### Environment and commands

Download and extract the [v0.1.0 source archive](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/archive/refs/tags/v0.1.0.zip). In the repository root, run these two commands with Python 3.11. Both use only the standard library.

```sh
python verify.py
python examples/check_replay.py
```

### Expected output

The first command verifies the [file hashes](../MANIFEST.csv), checks every [figure panel](../data/panels/Panel_index.csv) and recalculates [11 estimates](../data/aggregates/figures/key-estimates.csv). The example recovers the two calibration advantages in Figure 2d from the accuracies in Figure 2c. Run `python -m bci_learning summary` to check the statistical tables independently of the archive.

### Redraw the manuscript figures

To redraw the six figures, run `python plot.py` with R, Cairo and the png package installed. The [reproduction guide](reproduction.md) covers the original recordings, grouped forecasts and both simulated learners.

## Figures and analyses

| Figure | Analysis | Inputs | Plot script | Output |
|---|---|---|---|---|
| 1 | Practice and attendance | [sample](../data/aggregates/figures/sample.csv), [visits](../data/aggregates/figures/visits.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [illustration](../figures/artwork/Fig1a.png) | [Fig1](../src/bci_learning/visualization/by_figure/Fig1.R) | [PNG](../figures/main/Fig1.png) · [PDF](../figures/main/Fig1.pdf) · [SVG](../figures/main/Fig1.svg) |
| 2 | Same-trial offline replay | [sample](../data/aggregates/figures/sample.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [illustration](../figures/artwork/Fig2b.png) | [Fig2](../src/bci_learning/visualization/by_figure/Fig2.R) | [PNG](../figures/main/Fig2.png) · [PDF](../figures/main/Fig2.pdf) · [SVG](../figures/main/Fig2.svg) |
| 3 | Next-visit prediction and controls | [outcomes](../data/aggregates/figures/outcomes.csv) | [Fig3](../src/bci_learning/visualization/by_figure/Fig3.R) | [PNG](../figures/main/Fig3.png) · [PDF](../figures/main/Fig3.pdf) · [SVG](../figures/main/Fig3.svg) |
| S1 | Interval coverage and update costs | [diagnostics](../data/aggregates/figures/diagnostics.csv), [resources](../data/aggregates/figures/resources.csv) | [FigS1](../src/bci_learning/visualization/by_figure/FigS1.R) | [PNG](../figures/supplementary/FigS1.png) · [PDF](../figures/supplementary/FigS1.pdf) · [SVG](../figures/supplementary/FigS1.svg) |
| S2 | Paired policy comparisons | [policy](../data/aggregates/figures/policy.csv) | [FigS2](../src/bci_learning/visualization/by_figure/FigS2.R) | [PNG](../figures/supplementary/FigS2.png) · [PDF](../figures/supplementary/FigS2.pdf) · [SVG](../figures/supplementary/FigS2.svg) |
| S3 | Return after the baseline interval | [return](../data/aggregates/figures/return.csv) | [FigS3](../src/bci_learning/visualization/by_figure/FigS3.R) | [PNG](../figures/supplementary/FigS3.png) · [PDF](../figures/supplementary/FigS3.pdf) · [SVG](../figures/supplementary/FigS3.svg) |

## Reproduction scope

[Python](../src/bci_learning/tables.py) and [R](../src/bci_learning/visualization/lib/estimates.R) independently calculate the summary estimates. The tables supply the original intervals and unadjusted *P* values. For the nominal 95% interval in [Fig. S1](../figures/supplementary/FigS1.png), coverage rose from 85.7% to 93.6% after correction, below the 94% adoption threshold. Redrawing a plot does not refit the underlying models.

The [human analysis](../src/bci_learning/human.py) requires the original recordings. The [simulation](../src/bci_learning/simulate.py) generates its own inputs. The separate [exploratory command](../src/bci_learning/prediction/exploratory.py) produces aggregate comparisons within the same study. The repository excludes individual records, fitted weights and confirmatory scoring. The observed gains alone cannot establish lasting learning.

See [validation results](validation.md) for the development recording replay, [Table S3](screening.md) for three additional studies and [Table S5](reproduction.md#table-s5) for the exploratory comparison. Each guide identifies the inputs that readers must obtain separately.

[Methods](methods.md) · [Figures and analyses](results-map.md) · [Reproduction guide](reproduction.md) · [Data sources](data-availability.md) · [Downloads](../DOWNLOADS.md)
