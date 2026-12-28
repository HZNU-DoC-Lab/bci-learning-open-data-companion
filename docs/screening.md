[Original command paths / 原始命令路径](runtime.md)

# Rebuilding the three Table S3 screening contrasts

[简体中文](screening.zh-CN.md) · [Source terms](data-availability.md) · [Analysis](reproduction.md)

Acquire the three original releases under their respective terms. Keep the source files and all intermediate CSVs in a private directory outside the repository. Only the aggregate `screening.json` is needed for the comparison. The three tasks have different outcomes and remain separate.

```bash
python -m bci_learning.screening_inputs --d6 ../d6_trials.csv --d7 ../avatarRT_subject_data.zip --d9 ../PRIT_paper_data.tar.gz --out ../aligned
python -m bci_learning screening --input ../aligned --out ../screening-results --check
```

The first command also accepts individual source options. It never overwrites a derived file. The second requires all three inputs. It checks the aggregate estimates against the reported results and uses 2,000 percentile resamples with seed 20261209. Retain the original ordering of the coded participants when assigning local identifiers.

## D6 · Assisted motor imagery

First prepare `d6_trials.csv` for the commands above. Extract [the version 1 release](https://doi.org/10.1184/R1/32293995.v1) so that `D6_ROOT` contains the directories `BCI2000Control`, `JointLearning` and `TactileControl` with the original participant folders and filenames.

### Export from MAT files with Python

Download the [pinned prfmodel helper](https://raw.githubusercontent.com/popylar-org/prfmodel/bac36c494e3c83e6c985c8240b6a128a49e4ea90/src/prfmodel/examples/_matlab.py) separately and save its original bytes outside the repository as `../_matlab.py`. This Apache-2.0 file is distributed separately. The exporter verifies the SHA-256 digest before it loads the code and accepts only `517308ccdbec62201eb72ff49b0eb77e64502ae9d52c7b6602aabae1930133bd`. The required Python packages are in `requirements.txt`.

```bash
python -m bci_learning.screening_mat --raw ../D6_ROOT --reader ../_matlab.py --out ../d6_trials.csv
```

The exporter reads run metadata and trial fields from `runData/meta` and the MCOS tables in HDF5 MAT files. The check covered 1,236 runs and 61,778 trials, including 52,286 with recorded accuracy. Runs without `online_acc` retain their trial rows with blank accuracy. Write to a new CSV in a private working directory. Skip this step if you already have a matching trial export.

### Optional MATLAB example (untested)

Run this example from the parent of the three cohort folders.

```matlab
groups = ["BCI2000Control","JointLearning","TactileControl"];
rows = {};
for cohort = groups
    files = dir(fullfile(cohort,"S*","*_sess*_run*.mat"));
    for f = files'
        m = regexp(f.name,'^(S\d+)_sess(\d+)_run(\d+(?:UD)?)\.mat$','tokens','once');
        assert(~isempty(m))
        a = load(fullfile(f.folder,f.name),'runData');
        t = a.runData.trialInfo;
        meta = a.runData.meta;
        n = height(t);
        accuracy = nan(n,1);
        if ismember('online_acc',t.Properties.VariableNames)
            accuracy = double(t.online_acc(:));
        end
        col = @(x) repmat(string(x),n,1);
        rows{end+1} = table(col(cohort+":"+string(m{1})),col(cohort), ...
            col(meta.group),col(m{2}),col(m{3}),(0:n-1)',col(meta.task_type), ...
            double(t.target_label(:)),accuracy, ...
            'VariableNames',{'participant','source_cohort','source_group', ...
            'session','run','trial_ordinal0','task_type','target_label','online_acc'});
    end
end
writetable(vertcat(rows{:}),'d6_trials.csv')
```

The participant key combines cohort and source code. Preserve the run suffix and use a zero-based row index within run. Exclude screening runs and the separate EEGNet group. Read group and task from the metadata. Runs whose embedded group differs from the source cohort, including the unresolved late context, do not enter the comparison. For the left/right task use `1D` with observed target codes in {0, 1} or `BCI2000_LR` with codes in {1, 2}. Average nonmissing trial-level `online_acc` within participant and visit. The two visits shared across cohorts are 1 and 2. Require matching sets of observed target labels.

`D6_units.csv` contains 31 pairs. Compare each person's first accuracy with the mean first accuracy of the other people in that cohort as predictors of the second accuracy. Resample participants for the peer minus personal mean squared error. The endpoint is classifier-window accuracy under assistance. There is no matched withdrawal test.

## D7 · Mapping perturbation

Use [the source ZIP](https://doi.org/10.5061/dryad.9cnp5hr0w). The reader selects the session tracker and behavioural trial regressors. It ignores simulated records and the first session. Each run must have unique trials with valid one-based inclusive TR boundaries. Average observed continuous `brain_control` values within each labelled perturbation run. Compare each recorded condition with its tracker session. A conflict excluded one of 18 participants from this comparison.

`D7_paired_recovery.csv` contains 17 pairs. Calculate last minus first run within each condition and subtract outside-manifold recovery from within-manifold recovery. Report percentage points, resample people and enumerate all 131,072 paired sign patterns. Holm adjustment covers one estimable contrast. These scores describe acute recovery.

## D9 · Recalibration protocol

Use [the PRIT archive](https://doi.org/10.5061/dryad.1jwstqk6g). Read the task-state column from the recorded Fitts blocks. A transition from state 0 or 1 to state 2 counts as a hit and to 3 as a failure. Exclude leading or repeated terminal states and unfinished attempts. The reader indexes decoder filenames without loading model parameters.

`blocks.csv` retains 97 blocks on 11 ordered days. The six protocol days are the final six recorded days. The initial two-arm day is setup only. Later rounds use the concurrent stale, PRIT and FA conditions. The schedule preserves the skipped block on the third protocol day. Each assigned condition must have a unique decoder-file match under the original schedule. The initial mapping uses setup block 3. Updated conditions refer to the preceding protocol source block, including the original carryover convention.

Compute consecutive within-day changes in hit fraction, then subtract the concurrent stale-condition change in the same round. Average within day before resampling the five days. There are 14 transitions per arm. This is a single case with protocol-level file correspondence. Actual device deployment times and causal benefit remain unverified.
