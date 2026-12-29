[Original command paths / 原始命令路径](runtime.md)

# Reproducing the paper

[English](../README.md) · [中文](../README.zh-CN.md) · [Methods](methods.md) · [Figures and analyses](results-map.md) · **Reproduction guide** · [Data sources](data-availability.md) · [Downloads](../DOWNLOADS.md)

## Install

Run from the repository root in a fresh Python 3.11 environment. Both checks use the standard library. The first checks the complete archive. The second reads the seven [aggregate tables](../data/aggregates/figures) and checks the [eleven estimates](../data/aggregates/figures/key-estimates.csv).

```sh
python verify.py
python -m bci_learning summary
```

For EEG processing and the matrix learner, install the [core requirements](../requirements.txt). Keep Python assertions enabled. The tests check missing and duplicate records, separation of people across folds, forecast timing and the Brier score. The integration check uses synthetic MATLAB data, including a hit and a timeout. It exercises EEG features, offline replay, nested prediction, seven controls, a full fixed matrix trajectory and a selective update.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m bci_learning check
```

For the optional CPU GRU check or the full simulation, install the [GRU requirements](requirements-gru.txt) instead. They include the core requirements. The GRU check includes the preceding integration check. A combined [Conda environment](environment.yml) is also available.

```sh
python -m pip install -r docs/requirements-gru.txt
python -m bci_learning check --gru
```

## Redraw the figures

Use R with Cairo and the png package (tested with R 4.4.1 and png 0.1-8). Run `install.packages("png")` once in R if needed. From the repository root, check the supplied exports and render a fresh set.

```sh
Rscript --vanilla tests/verify.R
python plot.py
```

[plot.py](../scripts/plot.py) calls the original [R renderer](../src/bci_learning/visualization/render.R) and checks all 18 exports. The default output directory is `build/figures`. To draw two figures in another directory, run `python plot.py Fig1 FigS2 --out ../bci-output`.

To use R directly, run `Rscript --vanilla paper_figures/render.R`. For the 11 estimates alone, run `Rscript --vanilla paper_figures/analyse.R` with base R. Both write the table to `build/results/key-estimates.csv`. Set `BCI_OUTPUT_DIR` to change the output root. With that variable set, [the R check](../tests/verify.R) checks the generated table and all six regenerated figures. Otherwise it checks the distributed files.

Each figure spans 180 mm. PNG exports use 600 dpi. Panels 1a and 2b use the original [illustrations](../figures/artwork). Fonts can affect rendering.

## Human study

Obtain the [version 1 source](https://doi.org/10.6084/m9.figshare.13123148.v1) under its terms. Verify downloads against the provider’s file metadata and unpack all 598 MATLAB sessions once. Keep the original `S<number>_Session_<number>.mat` names. No participant list or private configuration file is needed. Replace the example paths below.

```sh
python -m bci_learning inventory --raw ../sessions
python -m bci_learning human --raw ../sessions --out ../human-results --cache ../local-cache.json
python -m bci_learning compare --human ../human-results
```

| Paper location | Computation | Local result |
|---|---|---|
| Fig. 1, Fig. S3, Note S2.1 | [Session reader](../src/bci_learning/eeg/sessions.py), [paired visits and bootstrap](../src/bci_learning/visits/comparisons.py) | development.json, expanded.json |
| Fig. 2 | [Cross-session replay](../src/bci_learning/eeg/cross_session.py), identical evaluation attempts across training dates | Same two files |
| Fig. 3 and Table S1 | [Eligibility and controls](../src/bci_learning/human.py), [nested selection](../src/bci_learning/prediction/selection.py), [penalised probabilities](../src/bci_learning/prediction/forecast.py), [statistics](../src/bci_learning/prediction/evaluation.py) | prediction.json, controls.json, conditional.json |
| Fig. S1a–b | [Precision generator](../src/bci_learning/prediction/precision.py) and [coverage](../src/bci_learning/prediction/coverage.py) | interval.json |
| Figs. S1c–d and S2, Tables S2 and S4 | [Trajectory generation](../src/bci_learning/simulate.py), [selection](../src/bci_learning/simulation/selection.py), [paired effects](../src/bci_learning/simulation/effects.py) | See simulation section |

The [split](../src/bci_learning/visits/allocation.py) uses group and session count with seed 20261207. The reader restricts behaviour to horizontal trials, counts timeouts as misses and stops at contradictory calendar order. [EEG settings](../src/bci_learning/eeg.json) specify the seven channels, scalp montage and 100 Hz fourth-order anti-alias filter. All 62 contribute behaviour. The 58 eligible replay participants contribute 418 matched visits. The `human` command limits forecasting to development participants.

The primary comparison uses 27 people and 165 transitions. The broader sensitivity analysis permits the original C = 0.1 fallback for class-incomplete inner reference folds and retains the accuracy and data thresholds. Its expected denominator is 28 people and 174 transitions. History and quality precede unsigned drift (B2) and signed compatibility (F). Lower Brier loss is better. Positive incremental gain favours the added feature. The conditional model uses earlier visits for prospective centring and reports retrospective centring separately. The seven controls are single diagnostic realisations. The coverage check retains all 42 development profiles, including people without forecast pairs, and simulates 10 participants per source group. Intervals condition on fitted predictions. The independent simulation reached 93.6% coverage against a nominal 95%, below the 94% adoption threshold.

Keep the recordings, scratch space and result directories outside the checkout. Each analysis expects a new output directory. The 598 input files cover 62 people. Stopping each series at its first calendar reversal leaves 577 visits and 515 consecutive pairs. Only the development group contributes to Figure 3. The [outer and inner folds](../src/bci_learning/prediction/selection.py) keep each participant together.

## Local recalculation and Table S3

Add `--checksums ../receipt.csv` to the inventory command if you have an independent download receipt. Use columns `name,size,sha256` in that order with one basename, byte count and SHA-256 per file. Without a receipt the check covers names, numbering and counts only. A new receipt generated from the files being tested cannot establish provenance.

Omit `--cache` if no statistical restart is needed. Otherwise the human command prints a digest and creates a new private file containing participant-level visit and replay records and development predictors. Keep it outside the checkout in restricted storage. Substitute the previously recorded digest below. Recalculation refits development models, computes seven controls and runs both sets of 2,000 interval simulations without reprocessing EEG.

```sh
python -m bci_learning recalculate --input ../local-cache.json --sha256 SAVED_SHA256 --out ../recomputed
python -m bci_learning compare --human ../recomputed
python -m bci_learning screening --input ../aligned --out ../screening-results --check
```

Follow [input preparation](screening.md) to create `../aligned` first. The last command independently recalculates three quantitative Table S3 contrasts and writes `screening.json`. Follow the [source terms](data-availability.md) and preserve the original masked participant sort order. Resampling units are people for D6 and D7 and days for D9. Use UTF-8 CSVs, fractions on [0, 1] and the following headers.

- `D6_units.csv` — `participant,source_cohort,task_stratum,first_shared_session,last_shared_session,first_online_accuracy,last_online_accuracy`
- `D7_paired_recovery.csv` — `participant,WMP_session,OMP_session,WMP_early,WMP_late,OMP_early,OMP_late,WMP_after_OMP,source_order_verified_by_tracker`
- `blocks.csv` — `day,block,method,round,n,hits,fraction,protocol,matching_files,verified_deployment`

## Table S5

The [v0.1.1 source archive](../DOWNLOADS.md) includes both the exploratory analysis and its independent result check. Install the core requirements above and supply the same 598 session files. Run separately from `human` with an unused output directory outside the checkout.

```sh
python -m bci_learning exploratory --raw ../sessions --out ../exploratory-results
python -m bci_learning compare --exploratory ../exploratory-results
```

The [reader](../src/bci_learning/human.py) rebuilds the original participant split. The [forecast code](../src/bci_learning/prediction/exploratory.py) selects penalties by four-fold, participant-grouped cross-validation on development data and refits on those participants. It constructs probabilities from observations through the forecast origin before pairing them with next-visit outcomes.

- History and recording quality use 11 predictors. Compare this forecast with the participant-weighted development mean and the smoothed last-visit hit rate. The reference classifier threshold does not apply.
- The neural comparison uses the original primary development sample. It compares signed direction plus drift magnitude against magnitude alone, with the same history, quality and attempts in both models. Only the reserved group can use the specified reference fallback (C = 0.1) here, when an inner fold lacks a class. The 55% balanced accuracy threshold still applies.

The program prints the four sample sizes and writes only `table-s5.csv` with three aggregate rows. Positive gain means lower Brier loss. The program averages trials within transitions, transitions within people and then people equally. Percentile intervals use 2,000 participant resamples with seed 20261209 and fixed predictions. They omit model selection and fitting uncertainty. Compare losses within each row. The neural sample is a subset of the history sample.

These later comparisons use participants from the same study, previously examined for behaviour and offline classification. The confirmatory test stopped at eligibility. This command neither invokes that test nor changes the original development analysis. The checks used cached session features, development rows and archived forecasts to verify the paired results without reprocessing the entire raw dataset.

The command `compare --exploratory` identifies each row by analysis, baseline and model. It checks printed precision, participant and transition counts, improvement counts and trial consistency. If you already have an independently frozen CSV of the same format, append `--reference ../frozen/table-s5.csv` for a 54-cell comparison. The command rejects the output itself and file aliases. The independent full-precision reference is separate from this archive.

## Simulation

```sh
python -m bci_learning simulate --out ../simulation-results
python -m bci_learning compare --simulation ../simulation-results
```

This is a large serial reference run. It constructs 960 discovery parents, fits the simulated next-day forecaster and applies weights 10 and 10. To repeat selection too, add `--selection` to the simulation command on the first run. This evaluates 16 penalty pairs over the discovery parents, reuses the selected cells and checks the published choice before evaluation. [Protocol](../src/bci_learning/simulation/calibration.py) and [update rule](../src/bci_learning/simulation/policy.py) define the 28 settings, two dimensions, 30 seeds and label budget. Each complete trajectory has 1,500 episodes. The matrix model has six baselines, selective updating and three ablations. The GRU uses the same seven main policies. The default run includes no human observations.

Each architecture writes a JSONL ledger and an effects CSV. The local simulated model is generated at run time. Retain divergent rows. Recorded results comprise 16,800 finite matrix cells and 11,752 finite GRU cells out of 11,760. The effect calculation compares complete seed clusters per contrast and evaluates costs at half, nominal and double rates. The eight held settings supply the reported policy contrasts. A simulation benefit cannot establish a human online benefit.

The [simulation entry point](../src/bci_learning/simulate.py) writes `simulated-models.json`, `matrix.jsonl`, `gru.jsonl`, `matrix-effects.csv` and `gru-effects.csv`. Running with `--selection` also writes `selection.json`. The CPU GRU requires PyTorch. No recordings are read.


```sh
python -m bci_learning.simulation.audit --simulation ../simulation-results --out ../audit-results
```

This rebuilds policy effects, paired contrasts, denominators and available daily endpoints from the two existing ledgers without training. Supply each planned key exactly once, including recorded divergences. An older ledger without any daily endpoints is flagged and skipped for that output. Missing keys, duplicate rows, fixture trajectories or partial day fields are errors. See the [actual checks](validation.md) and [analysis map](results-map.md).

<a id="replay-sensitivity"></a>

## Figure 2 trial sampling sensitivity (Supplementary Note S1.1)

Run `python -B scripts/check_sampling.py` from the repository or the Source Data folder using Python 3.11 or later. The repository’s `python -B run.py statistics` includes the same [check](../scripts/check_sampling.py).

[by_seed.csv](../data/aggregates/sampling/by_seed.csv) has one row per additional seed (20261208–20261257). For each draw we averaged visits within each of 58 people, then gave each person equal weight. The columns first, recent and same give balanced accuracy (%) with the initial, most recent prior and same-day classifiers. Subtracting each earlier accuracy from same gives gain_first and gain_recent in percentage points. The [reference table](../data/aggregates/sampling/results.csv) records the original estimates and intervals, the additional-draw means and their participant intervals, sample standard deviations, ranges and positive counts.

The check recalculates 100 gains and five summaries per metric (absolute tolerance 1e-10). Original estimates and participant intervals are recorded values. To compare a full replay, match the 50 additional seeds by number and omit its original seed 20261207. Recomputing intervals and individual sign changes requires participant records.

From the repository root with core dependencies installed, use the same authorised v1 recordings (598 sessions) and a new output directory. This command runs offline classification only.

```sh
python -B run.py prepare --out ../replay-code
cd ../replay-code
python -B -m bci_learning.eeg.sensitivity ../sessions ../replay-results
```

Optionally pass --checksums with a trusted name,size,sha256 receipt. The 30-trial minimum per target applies to the entire visit. Both targets must occur in each split. The participant-specific minimum per class stays fixed separately for fit and test. Five of 58 participants had only 2–5 test trials per class. Every draw resamples both splits, reselects the penalty by run and refits. All models share the same test trials at each visit.

by_seed.csv starts with the Figure 2 seed 20261207. summary.csv averages only seeds 20261208–20261257, first across visits and draws within each person, then equally across people. Percentile intervals use 2,000 participant bootstrap samples (seed 20261209). budgets.csv counts people by per-class budget. Accuracies are percentages and gains are percentage points. Across 418 matched test visits, both group gains were positive in all 50 draws. Same-day gains over initial and most recent prior calibration averaged 4.60 [3.13, 5.99] and 2.53 [1.63, 3.39], respectively. Individual differences took both signs across draws for 49 and 53 people. This exploratory check varies sampling under fixed budgets. It does not test new eligibility rules or online benefit.
