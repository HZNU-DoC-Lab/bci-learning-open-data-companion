# Figure inputs

[Home](../README.md)

## Figure 1

Practice and attendance

| Panel | Analysis and selection | Source data | Plot function |
| --- | --- | --- | --- |
| 1a | Motor imagery and cursor control | [Fig1a.png](../figures/artwork/Fig1a.png) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1b | Improved / Online success | [sample.csv](../data/aggregates/figures/sample.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1c | success by visit | [visits.csv](../data/aggregates/figures/visits.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1d | users by visit | [visits.csv](../data/aggregates/figures/visits.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1e | practice | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |

## Figure 2

Offline replay of matched trials. Supplementary Note S1.1 uses [50 additional draws](../data/aggregates/sampling/by_seed.csv) for a [separate sensitivity check](reproduction.md#replay-sensitivity). The plotted estimates use the original seed.

| Panel | Analysis and selection | Source data | Plot function |
| --- | --- | --- | --- |
| 2a | Online success, Offline replay, Forecast cohort, Primary forecast | [sample.csv](../data/aggregates/figures/sample.csv) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |
| 2b | Calibration and replay | [Fig2b.png](../figures/artwork/Fig2b.png) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |
| 2c | replay | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |
| 2d | advantage | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |

## Figure 3

Next-visit prediction and controls

| Panel | Analysis and selection | Source data | Plot function |
| --- | --- | --- | --- |
| 3a | loss | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |
| 3b | gain | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |
| 3c | sensitivity | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |
| 3d | controls | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |

## Figure S1

Interval coverage and update costs

| Panel | Analysis and selection | Source data | Plot function |
| --- | --- | --- | --- |
| S1a | coverage_original, coverage_corrected | [diagnostics.csv](../data/aggregates/figures/diagnostics.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |
| S1b | width_original, width_corrected | [diagnostics.csv](../data/aggregates/figures/diagnostics.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |
| S1c | updates | [resources.csv](../data/aggregates/figures/resources.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |
| S1d | labels | [resources.csv](../data/aggregates/figures/resources.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |

## Figure S2

Paired policy comparisons

| Panel | Analysis and selection | Source data | Plot function |
| --- | --- | --- | --- |
| S2a | Matrix / Fixed, Performance trigger, Periodic | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2b | GRU / Fixed, Performance trigger, Periodic | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2c | Matrix / Drift trigger, Daily supervised | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2d | GRU / Drift trigger, Daily supervised | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2e | Matrix / Unsupervised alignment | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2f | GRU / Unsupervised alignment | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |

## Figure S3

Return after the baseline interval

| Panel | Analysis and selection | Source data | Plot function |
| --- | --- | --- | --- |
| S3a | all_opening, train_opening, all_close, train_close | [return.csv](../data/aggregates/figures/return.csv) | [FigS3.R](../src/bci_learning/visualization/by_figure/FigS3.R#L1) |
| S3b | all_slope, train_slope | [return.csv](../data/aggregates/figures/return.csv) | [FigS3.R](../src/bci_learning/visualization/by_figure/FigS3.R#L1) |
