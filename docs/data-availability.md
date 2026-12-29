[Original command paths / 原始命令路径](runtime.md)

# Data availability

[English](../README.md) · [中文](../README.zh-CN.md) · [Methods](methods.md) · [Figures and analyses](results-map.md) · [Reproduction guide](reproduction.md) · **Data sources** · [Downloads](../DOWNLOADS.md)

## Files supplied with the figures

Seven [source tables](../data/aggregates/figures) contain aggregate values for the six figures. An eighth file, [key-estimates.csv](../data/aggregates/figures/key-estimates.csv), records 11 estimates for comparison. The [panel index](../data/panels/Panel_index.csv) links 23 numerical panels and two illustrations to their inputs. The [download guide](../DOWNLOADS.md) distinguishes these files from the analysis code. Simulations generate their own inputs.

The [Figure 2 sampling tables](../data/aggregates/sampling) report group means derived by HZNU-DoC-Lab from James Stieger’s [Figshare v1 dataset](https://doi.org/10.6084/m9.figshare.13123148.v1) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [DOI metadata](https://api.datacite.org/dois/10.6084/m9.figshare.13123148.v1)). We resampled recorded trials, refitted the classifiers and averaged within each person before averaging across people. Cite [Stieger et al. (2020)](https://doi.org/10.1093/cercor/bhaa234) and the dataset. The tables contain no EEG signals or individual scores.

## Recordings for Figs. 1–3, S1a–b and S3 and Tables S1 and S5

Read the [Stieger et al. data paper](https://doi.org/10.1038/s41597-021-00883-1) and obtain [Figshare version 1](https://doi.org/10.6084/m9.figshare.13123148.v1) under the provider's terms. Verify the download against the provider's metadata. Extract the 598 MATLAB session files for 62 participants once, outside the repository. Keep the original `S<number>_Session_<number>.mat` filenames.

```sh
python -m bci_learning inventory --raw ../sessions
python -m bci_learning inventory --raw ../sessions --checksums ../receipt.csv
```

The first command checks filenames, duplicate sessions, numbering and counts. The optional second check requires a trusted, independently recorded CSV with columns `name,size,sha256`, one row per extracted file. Supply its basename, byte count and SHA-256 digest. Generating the receipt from the files during this check would leave their provenance unverified. The inventory does not extract outcomes.

The [participant split](../src/bci_learning/visits/allocation.py) uses original participant codes, study group and session count. It assigns 42 people to development and 20 to a reserved group. Chronology checks leave 577 visits. Behaviour uses all 62 participants. Offline replay uses 58. Only development participants enter Fig. 3. Table S5 uses separate exploratory forecasts for eligible subsets of the reserved group. See [analysis inputs and outputs](results-map.md).

## Other studies screened in Table S3

The following identifiers reproduce the six rows of Table S3. These sources are separate from the Figshare cohort. Obtain each relevant release under its own terms.

| Task | Repository DOI | Evidence available |
| --- | --- | --- |
| Mapping perturbation | [10.5061/dryad.9cnp5hr0w](https://doi.org/10.5061/dryad.9cnp5hr0w) | `D7_paired_recovery.csv` covers 17 within- versus outside-manifold pairs. Acute recovery differs from a multi-visit forecast. |
| Assisted motor imagery | [10.1184/R1/32293995.v1](https://doi.org/10.1184/R1/32293995.v1) | `D6_units.csv` covers 31 paired users. The prediction error concerns classification under assistance. |
| Recalibration protocol | [10.5061/dryad.1jwstqk6g](https://doi.org/10.5061/dryad.1jwstqk6g) | Protocol blocks in `blocks.csv` support a concurrent comparison. They do not date actual decoder deployments. |
| Clinical fixed maps | [10.5061/dryad.n2z34tn5s](https://doi.org/10.5061/dryad.n2z34tn5s) · [10.5061/dryad.x0k6djj1h](https://doi.org/10.5061/dryad.x0k6djj1h) | Original task outcomes only. Cross-day electrode identity and prospective efficiency criteria remain unresolved. |
| Multi-effector skills | [10.5061/dryad.1jwstqk4f](https://doi.org/10.5061/dryad.1jwstqk4f) · [10.5061/dryad.cz8w9gjjk](https://doi.org/10.5061/dryad.cz8w9gjjk) · [10.5061/dryad.sn02v6xbb](https://doi.org/10.5061/dryad.sn02v6xbb) | Continuous control, typing and bimanual tasks use different targets and assistance. |
| Additional longitudinal EEG | [10.82901/nemar.nm000305](https://doi.org/10.82901/nemar.nm000305) | Metadata only. No matched prospective online cursor-control endpoint. |

For the first three rows, the [screening command](reproduction.md) requires aligned intermediate records prepared from authorised sources. [Input preparation](screening.md) covers the perturbation and PRIT archives and the assisted-task MAT files. The latter require a separately downloaded, pinned Python reader. The records stay with the user. The last three rows document comparability limits. None of these tasks provides confirmatory validation of the next-visit forecast.

## Reuse

The repository excludes individual recordings, participant-level predictions, fitted study weights and private source files. The [MIT licence](../LICENSE) covers original software only.

The authors’ original aggregate data and figures are available under [CC BY 4.0](../data/LICENSE.md). Third-party materials retain their original terms. The original EEG recordings remain subject to the terms of the [Figshare release](https://doi.org/10.6084/m9.figshare.13123148.v1).
