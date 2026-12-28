# Methods and units

[English](../README.md) · [中文](../README.zh-CN.md) · **Methods** · [Figures and analyses](results-map.md) · [Reproduction guide](reproduction.md) · [Validation](validation.md) · [Data sources](data-availability.md) · [Downloads](../DOWNLOADS.md)

A **hit** means the cursor reached the cued target in time. **Offline accuracy** measures whether a classifier identified the cue from a recording. A **forecast** assigns a probability of a hit at the next visit. The three outcomes answer different questions. No participant experienced the alternative simulated policies.

## Participants and visit order

The [reader](../src/bci_learning/human.py) expects 598 MATLAB session files from [Figshare version 1](https://doi.org/10.6084/m9.figshare.13123148.v1). The [allocation](../src/bci_learning/visits/allocation.py) stratifies by original study group and recorded session count, using seed 20261207. The split preceded inspection of signals and outcomes. The study had an internal protocol and no public preregistration.

| Analysis | People | Observations |
| --- | ---: | --- |
| Original behavioural analysis | 42 development | 391 visits, 349 consecutive pairs |
| Expanded behavioural analysis | 62 | 577 visits, 515 pairs |
| Offline replay | 40 development, 58 expanded | 277 and 418 matched test visits |
| Figure 3 primary and sensitivity analyses | 27 and 28 development | 165 and 174 transitions |
| Table S5 history and neural comparisons | 19 reserved, 10 of those 19 | 144 and 73 transitions |

Visits follow source session numbers. Each series stops before its first reversal of calendar order. Of 406 development files and 192 reserved files, 391 and 186 visits remained. After examining development results, we extended behaviour and replay to the full cohort. All 20 reserved participants contributed behaviour and 18 contributed eligible replay comparisons. These analyses overlap the original sample.

Replay has one retrospective step. The original development analysis set the common class budget across all eligible recordings, then counted only calendar-ordered pairs. The later extension set the budget after date truncation. In development, upstream task order determined the concatenation of blocks before seeded sampling. [Replay](../src/bci_learning/eeg/replay.py) restores that order from [permutations](../src/bci_learning/eeg/replay_order.txt), indexed by lexicographically sorted development codes and then numeric visit. Each line contains only the zero-based positions of blocks 1, 2, 3, 10, 11 and 12. Within each block trial order is preserved. Replay in the extension and all forecast features use numeric block order. Neither the retrospective budgets nor the replay results enter forecasts.

## Practice and return

[Figure 1 and Figure S3](../src/bci_learning/visits/comparisons.py) use horizontal trials only (task 1, right target 1 or left target 2). The [outcome check](../src/bci_learning/eeg/outcomes.py) requires agreement between the recorded result and the selected target. A wrong selection counts as a failure. Missing result and selected target together indicate timeout, also a failure. Other inconsistencies are unknown. The reader ignores forced outcomes. There were 86,549 known outcomes.

Visit success is hits divided by known attempts. The first-to-last comparison uses one change per person. The visit curve includes everyone present at each visit. For the opening and closing runs, average the two target-specific hit rates, requiring both targets. Subtract the previous opening or close from the next opening. Average these changes within each person, then across people.

The first transition spans an eight-week programme or waiting period. Excluding it leaves 453 pairs from 61 people. The exploratory slope regresses opening minus prior close on the preceding visit number within people with at least two pairs. Positive slopes imply a narrowing gap. The predictor counts practice opportunities, irrespective of elapsed days.

## EEG and decoder replay

The [EEG settings](../src/bci_learning/eeg.json) and [feature extractor](../src/bci_learning/eeg/sessions.py) specify the following steps.

1. At 1,000 Hz take the first full second of feedback, starting at sample 4,001 in one-based indexing, four seconds after trial onset and two after the cue. Reject flagged or short trials. Remove noisy or non-finite channels from the 62-channel pool. Require at least two valid channels and all seven feature electrodes. Reject peak-to-peak amplitude over 200 µV on any retained channel in the window before rereferencing.
2. Subtract the valid scalp mean. Apply a causal fourth-order 100 Hz Butterworth low-pass filter and retain every fourth sample. At 250 Hz use causal fourth-order Butterworth filters for 8–12 and 13–30 Hz. Filtering starts at trial onset with zero initial states.
3. Compute log mean-square power in each band at C3, Cz, C4, FC3, FC4, CP3 and CP4. Add the C3 minus C4 log-power difference per band for 16 features.

[Figure 2](../src/bci_learning/eeg/cross_session.py) requires at least three runs and 30 usable trials per target. Use the first floor(2R/3) of R runs to train and the remainder to test. Both parts require both targets. Within each person and part, subsample without replacement to the smallest class count across eligible visits. Standardise on training data. Fit class-weighted logistic regression, selecting C from 0.01, 0.1, 1 and 10 by balanced accuracy in up to four [run-grouped folds](../src/bci_learning/eeg/regularisation.py). Ties favour smaller C. Replay uses 0.1 if selection is unresolved and excludes non-converged final fits.

For each test visit, compare the earliest eligible prior calibration, the latest prior calibration and same-day calibration on identical test trials. Earlier calibrations must predate the test. Balanced accuracy averages cue recognition for left and right targets. Average test visits within people, then average the paired same-day advantages across people. Report differences in percentage points. These offline classifiers never moved the cursor during training.

## Forecasts

The [development analysis](../src/bci_learning/prediction/evaluation.py) predicts hits at the next recorded visit using information through the current visit, called the origin. The date and outcomes of the next visit are unavailable to predictors. Trial count and EEG quality at the next visit can determine eligibility.

| Model | Information available at the origin |
| --- | --- |
| Training mean | Average visit hit rates within each training participant, then across participants |
| Last visit | (hits + 0.5) / (known attempts + 1) |
| H | Smoothed hit rate, change in observed hit rate, log(1 + prior practice minutes), last observed gap in days, trial count, fraction of left targets, original study group, mean feedback duration and fractions of flagged trials, missing channels and retained EEG trials |
| B2 | H plus two unsigned changes in feature means and covariance |
| F | B2 plus signed change in compatibility with the reference decoder |

### Personal reference and change

A qualifying visit has at least 20 known outcomes and 20 usable EEG trials per target, with at least two runs contributing EEG. The neural comparison requires five such visits. The first eligible [reference](../src/bci_learning/eeg/discrete_reference.py) needs at least three runs, 30 usable trials per target and at least 55% balanced accuracy on held-out runs. Keep this classifier fixed. The origin follows the reference. Both origin and next visit must qualify. Require all three change measures and at least two eligible transitions per person.

Match trials without replacement within each shared target with at least five trials per visit (seed 20261207). At least one target must qualify. [Unsigned drift](../src/bci_learning/eeg/reference.py) measures changes in class centroids using the reference covariance and relative changes in residual covariance using Ledoit–Wolf shrinkage. For signed change, compute the current minus reference mean log odds of the cued target within each matched class. Average across classes and divide by the sample standard deviation of all held-out reference margins, floored at 0.1. Positive values indicate stronger support for the cue from the earlier classifier.

The primary development comparison excludes default calibrations. The sensitivity analysis allows C = 0.1 when a grouped inner fold lacks a target class. This adds one person and nine transitions. The same fallback applies to the reserved neural comparison. Accuracy and timing requirements remain unchanged.

### Fitting and evaluation

[Five outer and four inner folds](../src/bci_learning/prediction/selection.py) keep each person’s visits together. Within training folds, impute medians, standardise and add missingness indicators. Fit a [penalised binomial model](../src/bci_learning/prediction/forecast.py) with an unpenalised intercept. Select λ from 0.001, 0.01, 0.1, 1 and 10 by participant-weighted Brier loss, preferring stronger regularisation for ties.

[Brier loss](../src/bci_learning/prediction/losses.py) averages squared errors against binary trial outcomes. Average trials within each transition, transitions within each person and people equally. Gain equals comparator loss minus model loss. Figure 3b–d multiplies gain by 1,000. Table S1 uses original units. A separate [conditional model](../src/bci_learning/prediction/trajectory.py) estimates association using prior visits for centring, with full-series centring as a retrospective check.

Six [diagnostics](../src/bci_learning/prediction/controls.py) compare altered signed predictors against B2. Rotate or reverse their order within people, permute cue labels within runs, use random weights of matched norm, shuffle calibration labels within runs or shift [EEG within trials](../src/bci_learning/prediction/control_features.py). The seventh compares task and recording covariates alone with the training mean. Each diagnostic ran once, so the intervals cannot exclude every source of leakage.

### Table S5

The planned confirmatory comparison stopped before scoring. Initially nine reserved participants qualified. Using the default calibration for class-incomplete folds added one. Ten reserved and 37 overall fell short of the required 15 and 40. Nine others fell below the reference threshold and one lacked sufficient visits.

[Exploratory forecasts](../src/bci_learning/prediction/exploratory.py) use development-only model selection and fitting. Four participant folds selected the H penalty (λ = 0.001) on 41 people and 307 transitions. H requires five ordered visits and at least two transitions from visit two onward in the reserved group. It has no classifier threshold. Compare H with the development mean and last visit in 19 people. Fit B2 and F on the original 27 development participants and compare both on the same 73 transitions from 10 reserved participants. The forecast step excludes future outcomes before matching by person and visit pair. Differences between the two sample means cannot isolate a neural effect.

## Statistical interpretation

The visit comparisons use 2,000 participant bootstrap draws (seed 20261209), percentile intervals and two-sided centred tests with a plus-one correction. Apply Benjamini–Hochberg adjustment at 5% separately to the two return contrasts, the two calibration contrasts and the four exploratory tests (two training-only contrasts and two slopes). Intervals remain unadjusted.

Forecast intervals resample whole participants with fixed predictions. They omit uncertainty from model fitting and selection. The [coverage experiment](../src/bci_learning/prediction/precision.py) uses development profiles, including missing transitions, with 500 draws at each of four effect levels per experiment. A correction calibrated on 2,000 simulations raised nominal 95% coverage from 85.7% to 93.6% across 2,000 independent simulations. Width increased 40%. The pooled result fell below the 94–96% adoption range, so the original intervals remain.

### Other data sources

[Table S3 screening](../src/bci_learning/screening.py) starts from [aligned intermediate records](data-availability.md). See [input preparation](screening.md) for source-specific alignment and the scope tested.

- **Perturbation.** In 17 participants with verified condition order, subtract the first run from the last for each perturbation. Compare recovery within versus outside the manifold by paired differences. Enumerate all sign flips for a two-sided test under sign exchangeability. Only one contrast was estimable in the Holm family.
- **Assisted motor imagery.** In 31 people, predict second-visit classification accuracy using the same person’s first visit or the mean of other participants in the same cohort. Report peer minus personal mean squared error. This measures classification under assistance.
- **Recalibration.** Compare successive rounds within each condition on days with all three protocol arms. Subtract the concurrent fixed-decoder change and average within days. Resample days within this single case. The protocol documents conditions, leaving actual deployment times unresolved.

The screening intervals use 2,000 percentile bootstrap samples with seed 20261209. The first two comparisons resample participants. Clinical and multi-effector records differ in task and assistance. Additional EEG metadata supply no matched prospective endpoint. None of these comparisons validates the primary forecast in an independent study.

## Updating the decoder

The [simulation](../src/bci_learning/simulate.py) pairs policies within a learner using the same calibration, targets and noise. The matrix learner estimates movement from delayed observations. The [64-unit GRU](../src/bci_learning/simulation/gru_learner.py) learns from reward. Each trajectory plans 30 days of 50 episodes after 50 initial calibration episodes. A 16-component signal controls two or four dimensions. Success requires five successive steps within 0.05 units of the target, with up to 200 steps of 0.05 seconds.

The [design](../src/bci_learning/simulation/calibration.py) varies learning rate, rotation, gain drift, channel dropout and noise across 16 discovery and eight held-out settings, plus four controls. A [selection grid](../src/bci_learning/simulation/selection.py) crossed four values (0, 0.1, 1, 10) for each of two penalties over 960 matrix discovery trajectories. The 15,360 candidate evaluations are separate from policy totals. Both learners use the selected stability and preservation weights of 10 each.

The [selective rule](../src/bci_learning/simulation/policy.py) requests labels if success falls more than ten percentage points below initial calibration or if compatibility declines and predicted success crosses the same threshold. Without comparable compatibility estimates it uses drift or performance triggers. Acceptance requires improved held-out mean cosine and at most 5% relative loss on any previously successful template. Each requested label costs 0.01, each accepted update 0.05. The budget permits 50 additional labels, at most ten a day.

[Comparators](../src/bci_learning/simulation/engine.py) keep a fixed decoder, update every five days, respond to performance or drift, calibrate daily with supervision or align features without labels. Three matrix variants separately omit signed information, preservation or the prediction trigger. The resulting 16,800 matrix and 11,760 GRU trajectories include eight non-finite GRU outcomes. Retain these failures in the denominator.

[Figure S2 and Table S2](../src/bci_learning/simulation/effects.py) subtract each alternative’s net reward per episode from the selective rule at original costs. Half and double costs are sensitivity checks. Match setting, dimension and seed. Require all 16 held-out pairs per seed, average within seeds and bootstrap complete seeds 2,000 times. Periodic and daily supervised GRU comparisons each use 29 seeds (464 pairs). The other ten use 30 seeds (480 pairs). Compare rankings within models. Reward scales differ and these simulations cannot establish benefits for human learners.

## Visit gains and return slopes

Calendar-order screening excluded 15 of 406 development visits and 6 of 192 reserved visits. The remaining 391 + 186 = 577 visits cover 62 people. The 5% relative Brier loss reduction was a criterion for predictive performance in the reserved group. It did not gate access based on development performance. After inspecting development results, the investigators authorised the behavioural and offline replay extension and subsequently two exploratory forecasts. The planned confirmatory comparison did not meet its sample requirements.

Mean success rose 11.62 percentage points from first to last visit. The first step accounted for 7.38 points (63.5% of the mean gain). From visit 2 to the last visit the gain was 4.31 points among the 61 people with follow-up or 4.24 across all 62 including one structural zero. Opening-to-opening change averaged 2.15 points overall and 0.83 after excluding the baseline transition.

For [Figure S3](figure-inputs.md#figure-s3), we averaged slopes across 61 people with 453 training transitions. The next opening rose 0.85 points per visit and the preceding close fell 0.93. The latter accounts for 52.2% of the estimated gap slope of 1.78. The percentile interval excluded zero but the centred bootstrap gave P = 0.052 (adjusted P = 0.070). The exploratory random-intercept and slope model gave 0.723 (95% Wald interval −0.003 to 1.450). Variance estimates approached the boundary. Each outcome has its own fitted covariance, so the mixed slopes need not subtract exactly.

[Visit results](../data/aggregates/Visit-results.csv) · [Aggregate checks](../src/check_visits.py) · [Bootstrap and REML](../src/visits/return_visit.py) · [Independent fit](../src/visits/crosscheck.py)

The statistics command checks six contrasts and the decomposition using public summaries. To refit, use the authorised original visit cache outside the repository. The JSON visits array holds participant, session, k (successes), n (trials), success, success_first and success_last as named fields. The script checks the frozen file digest and cohort counts. Obtain source records under the terms above. Reformatting the cache changes its digest. Use Python 3.11.5, NumPy 1.26.4, pandas 2.2.2, SciPy 1.12.0 and statsmodels 0.14.4. Run from the repository root with a fresh working directory.

```sh
python -B run.py prepare --out work
python -B src/visits/return_visit.py work "$CACHE" work/summary.json
python -B src/visits/crosscheck.py "$CACHE" work/summary.json work/crosscheck.json
python -B src/visits/make_table.py work
```

Compare work/Visit-results.csv with the 26 archived rows. The two REML implementations agree within 0.000001 points per visit for the five random-slope estimates. The final row uses only a random intercept.
