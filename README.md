# BCI Learning Open Data

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat)](#getting-started)
[![Release](https://img.shields.io/badge/release-v0.1.1-286090?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.1)
[![Code license](https://img.shields.io/badge/code-MIT-22863a?style=flat)](LICENSE)
[![Data license](https://img.shields.io/badge/data-CC%20BY%204.0-007C83?style=flat)](data/LICENSE.md)
[![Repository size](https://img.shields.io/github/repo-size/HZNU-DoC-Lab/bci-learning-open-data-companion?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion)
[![Stars](https://img.shields.io/github/stars/HZNU-DoC-Lab/bci-learning-open-data-companion?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/stargazers)
[![Forks](https://img.shields.io/github/forks/HZNU-DoC-Lab/bci-learning-open-data-companion?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/forks)

[中文](README.zh-CN.md) · [Main findings](#main-findings) · [Getting started](#getting-started) · [Figures and analyses](#figures-and-analyses) · [Reproduction scope](#reproduction-scope) · [Data availability](#data-availability)

**Manuscript** · *When learners and machines adapt together: interpreting progress with evidence from longitudinal brain–computer interface training*

## Overview

When a person gets better at steering a cursor by imagining movements, what carries over to the next visit? How much can the decoder change the score even when the brain signals stay the same?

We studied these questions in 62 people. We compared the beginning and end of successive visits, then replayed the same EEG trials with decoders calibrated on different days. We also asked whether EEG changes helped predict the next visit and when a decoder update helped two simulated learners.

## Main findings

**Reading Figure 1** · The average hit rate rose across visits (c), but attendance fell from 62 to 37 by visit 11 (d). Panel e compares each participant with their own earlier performance. The first block of a new visit was **2.15 percentage points above** the previous opening and **4.08 points below** the previous close.

![Figure 1. Cursor task, first-to-last improvement, online success, attendance and within-person change](figures/main/Fig1.png)

**Source data** · [Figure 1](figures/main/Fig1.png) · [Visits](data/aggregates/figures/visits.csv) · [Plotting code](src/bci_learning/visualization/by_figure/Fig1.R) · [Panel index](data/panels/Panel_index.csv)

We followed 62 participants across 577 visits. We compared performance within participants and replayed the same EEG trials with different decoders to separate changes in behaviour from changes in calibration.

| Question | Comparison | Findings and scope |
| --- | --- | --- |
| What carried over between visits? | First and last visits and successive visits within people. | Across 577 visits, 44 of 62 people improved from their first visit to their last. The mean within-person gain was 11.62 percentage points (95% interval 6.66 to 16.43). Excluding the transition from baseline gave return differences of +0.83 and −4.42 points. Whether the gap from the previous close narrowed with practice remained uncertain (adjusted *P* = 0.070, [Fig. S3](figures/supplementary/FigS3.png)). |
| How much did calibration help? | Replay identical trials with same-day and earlier calibrations. | Across 418 matched test visits from 58 people, same-day calibration raised balanced accuracy by 5.51 points over initial calibration and 3.94 over the most recent prior calibration. [Figure 2](figures/main/Fig2.png) isolates the decoder comparison on recorded trials. The effect on live control remains unknown. [Across 50 additional draws](docs/reproduction.md#replay-sensitivity), the mean gains were 4.60 and 2.53 points. |
| Could we predict later performance? | Compare behavioural history, signal quality and neural drift in the development sample. | For 27 of 42 development participants (165 transitions), history and signal quality reduced Brier loss by 10.62% relative to the training mean. Adding drift direction to a model that already used drift magnitude increased loss by 0.94% ([Fig. 3](figures/main/Fig3.png)). Lower loss means a better forecast. |
| Which update policy worked best? | Compare update schedules for matrix and GRU learners. | Selective updating earned more net reward than periodic updating for the matrix learner and less for the gated recurrent unit (GRU) learner. Daily supervised calibration outperformed selective updating in both. All 16,800 matrix trajectories and 11,752 of 11,760 GRU trajectories produced finite values. The other 8 GRU trajectories produced non-finite values. Comparisons use complete paired seeds within each model. The two reward scales differ. See [Figure S2](figures/supplementary/FigS2.png). |

The planned confirmatory forecast did not meet its eligibility thresholds. Supplementary Table S5 reports exploratory comparisons.

[Study details and supplementary results](docs/analysis-guide.md)

## Getting started

### Environment and commands

From the repository root, use a clean Python 3.11 environment. Run the archive check and recalculate the public statistics.

~~~bash
python run.py verify
python run.py statistics
~~~

### Expected output

The commands check the file manifest and report results for 25 figure panels and 11 estimates. For Figure 2, we also recalculate both calibration gains from [50 additional draws](data/aggregates/sampling/by_seed.csv) and compare them with the [reported estimates](data/aggregates/sampling/results.csv). Each run prints its directory under `outputs/`.

### Redraw the manuscript figures

Install R with Cairo support and the R package `png`. Make sure `Rscript` is on your path.

~~~bash
python run.py figures
~~~

Find the 3 main and 3 supplementary figures in `build/figures/` inside the printed directory.

To run all three steps together, use `python run.py reproduce`. See the [command guide](docs/runtime.md) for the original workflows.

## Figures and analyses

| Figure | Analysis | Source data | Code |
| --- | --- | --- | --- |
| [Figure 1](figures/main/Fig1.png) | Practice and attendance | [Panel data](docs/figure-inputs.md#figure-1) | [Plot script](src/bci_learning/visualization/by_figure/Fig1.R) |
| [Figure 2](figures/main/Fig2.png) | Offline replay of matched trials | [Panel data](docs/figure-inputs.md#figure-2) | [Plot script](src/bci_learning/visualization/by_figure/Fig2.R) |
| [Figure 3](figures/main/Fig3.png) | Next-visit prediction and controls | [Panel data](docs/figure-inputs.md#figure-3) | [Plot script](src/bci_learning/visualization/by_figure/Fig3.R) |
| [Figure S1](figures/supplementary/FigS1.png) | Interval coverage and update costs | [Panel data](docs/figure-inputs.md#figure-s1) | [Plot script](src/bci_learning/visualization/by_figure/FigS1.R) |
| [Figure S2](figures/supplementary/FigS2.png) | Paired policy comparisons | [Panel data](docs/figure-inputs.md#figure-s2) | [Plot script](src/bci_learning/visualization/by_figure/FigS2.R) |
| [Figure S3](figures/supplementary/FigS3.png) | Return after the baseline interval | [Panel data](docs/figure-inputs.md#figure-s3) | [Plot script](src/bci_learning/visualization/by_figure/FigS3.R) |

[Visit gains and return slopes](docs/methods.md#visit-gains-and-return-slopes)

## Reproduction scope

| Reproduction task | Included materials | Additional requirements |
| --- | --- | --- |
| L1 · Redraw figures | [Panel tables](data/panels) · [Plotting code](src/bci_learning/visualization/render.R) | R and png |
| L2 · Check statistics | [Practice, calibration and forecasting](docs/analysis-guide.md) | Recompute policy and resource means. Check the saved intervals. New participant-level intervals require session records. |
| L3 · Rerun experiments | [Methods and input requirements](docs/data-availability.md) | Session records, EEG signals and the original participant split |

[Detailed methods, results and limitations](docs/analysis-guide.md)

## Repository structure

| Path | Contents |
| --- | --- |
| [run.py](run.py) | Command line |
| [configs](configs) | Commands, dependencies and original paths |
| [src/bci_learning](src/bci_learning) | Research and plotting code |
| [scripts](scripts) | Workflow utilities |
| [data/aggregates](data/aggregates) | Aggregate inputs |
| [data/panels](data/panels) | Figure tables and panel index |
| [figures/main](figures/main) | Main figures |
| [figures/supplementary](figures/supplementary) | Supplementary figures |
| [figures/artwork](figures/artwork) | Original artwork |
| [examples](examples) | Worked examples |
| [tests](tests) | Software checks |
| [docs](docs) | Methods and reproduction guides |

## Data availability

We provide estimates and panel tables for all six figures and [simulation summaries](data/aggregates/simulation). The statistics command recomputes 10 of 12 policy contrasts from regime means. For two contrasts with different seed sets across regimes, it checks the reported paired results. To repeat the EEG analyses, obtain the [original recordings](https://doi.org/10.6084/m9.figshare.13123148.v1) from Figshare. The public files exclude participant records, fitted weights and individual forecasts for the reserved group.

[Download Source Data](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/download/v0.1.1/BCI-Source-Data.zip) · [Data sources and terms](docs/data-availability.md) · [All downloads](DOWNLOADS.md)

## Citation

For the software, cite HZNU-DoC-Lab, [v0.1.1](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.1), using [CITATION.cff](CITATION.cff). When using the EEG recordings, also cite [Stieger et al.](https://doi.org/10.1038/s41597-021-00883-1) and the [dataset](https://doi.org/10.6084/m9.figshare.13123148.v1). Cite the manuscript version you consulted.

First release · 2026-12-27 UTC

## License

The authors’ code is available under the [MIT License](LICENSE). Their original aggregate data and figures are available under [CC BY 4.0](data/LICENSE.md). Third-party data, models and other materials retain their original terms.

## Contact

For questions about reproduction, please open an [issue](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/issues) with the software version, command, relevant figure or analysis and observed output. Please omit personal data and restricted materials.
