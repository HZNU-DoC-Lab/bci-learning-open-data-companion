# What was reproduced

[English home](../README.md) · [中文](validation.zh-CN.md) · [Commands](reproduction.md) · [Figure and table map](results-map.md)

The checks used the manuscript and supplement with three main and three supplementary figures and Tables S1–S5. The two review copies had identical text, equations, links and embedded illustrations after accepting tracked changes. Their revision dates differed. All six embedded PNGs matched the reference images in the figure archive. The results below apply to the source identified by the manifest in the [release notes](../DOWNLOADS.md).

## L1 · Published figures and numerical checks

An isolated Windows run with R 4.4.1, Cairo and png 0.1-8 reproduced all 25 panels and 18 exports. All six SVGs were byte-identical. All six PDF pages matched at 144 dpi. Two PNGs were byte-identical. The largest of the four raster differences was 958 pixels (under 0.007%). On the same machine the previous and revised renderers produced identical PNGs for every figure.

The R calculation reproduced the frozen eleven-row estimate table byte for byte. The maximum absolute Python difference was 2.85 × 10⁻¹⁴ or less. The release table remained read-only. Missing metrics, duplicate keys and changed values were tested in disposable copies, on both sides of the comparison. A documentation edit leaves plotting and summary calculations usable. The full archive check still reports the edit.

## L2 · Estimates from intermediate records

| Analysis | Independent comparison | Outcome |
| --- | --- | --- |
| Behaviour and offline replay | Original 42-person estimates and the later 62-person extension | 391 and 577 visits. Replay included 40 and 58 people with 277 and 418 paired visits. The extension overlaps the original cohort. |
| Development forecasts | Held-person predictions, fold assignments, trial denominators and losses by participant and transition | History 41 people / 307 transitions, primary 27 / 165, sensitivity 28 / 174. All 1,599 probability values agreed within 3.18 × 10⁻¹². These samples overlap. |
| Figure 3 and Table S1 | Seven control gains, intervals, Brier losses and incremental gains | All seven controls were recomputed. B2 and F losses were 0.22084 and 0.22292. Adding direction did not improve prediction. |
| Interval calibration | Two independent seed streams, 500 repeats in each of four scenarios per stream | Validation coverage averaged 85.7% before and 93.6% after correction. The correction missed its adoption criterion. Intervals in the paper condition on the fitted predictions. |
| Table S3 | Three separate aligned inputs | 42 statistical values agreed within 6.8 × 10⁻¹³. The paired recovery interval was also checked at printed precision. Separate source endpoints cannot validate the forecast. |
| Table S5 | Original exploratory transition inputs and independent archived forecasts and CSV | 19 people / 144 transitions for history, 10 / 73 for direction. All three rows and 18 fields matched, with exact keys and counts and tolerance 10⁻⁹ for estimates. Direction gain −0.00022, conditional interval −0.00046 to 0.00003. No confirmatory score was computed. |
| Policy comparisons | Full recorded simulation ledgers, original seed pairing, held settings and costs | 16,800 finite matrix results. 11,752 finite GRU results and eight recorded divergences. Checked 45 held cost rows, 120 held contrasts, 9,520 trajectory summaries and 837 matrix cost rows. Maximum absolute numerical difference below 1.5 × 10⁻¹². |

The default comparison tolerance for the human aggregate estimates and paired simulation effects is 10⁻⁹ absolute. Structural checks require the specified keys. For the conditional mixed model, the comparison uses half of the last published decimal (0.0005) around each original unrounded estimate and reports differences. The original prospective coefficient was −0.256561 (interval −0.876543 to 0.363421). The recording replay gave −0.256648 (−0.876596 to 0.363299). Reusing archived predictors gave −0.256486. The last printed digit can differ. Both refits preserve the interval spanning zero. These are secondary associations.

## L3 · Source replay and simulation limits

The recording audit ran in a clean Linux Python 3.11.5 environment with the [specified libraries](../requirements.txt). The private comparator also used PyArrow 15.0.1 to read archived Parquet tables. It checked 406 original development files against acquisition receipts or source metadata, rebuilt EEG features, applied the original role split and checked 391 behavioural visits, 277 offline comparisons and 165 primary forecast rows by key. Maximum absolute feature difference was 1.28 × 10⁻¹³. The corrected [block order](../src/bci_learning/eeg/replay.py) is essential for the development replay. Sorting those blocks numerically before subsampling had changed 23 of the first case's 40 checked fields.

For the other 20 participants we reused the archived behavioural and offline extension and previously authorised exploratory inputs. We did not repeat preprocessing of all 598 recordings or run the stopped confirmatory test. The data and intermediate files are not distributed.

For each learner, one original fixed-policy trajectory used two dimensions, seed 0, LHS00 and 1,500 episodes. In an additional Windows CPU check (Python 3.12.4, NumPy 1.26.4, SciPy 1.17.0, PyTorch 2.4.0), successes matched exactly (1,500 matrix, 40 GRU). Absolute net reward differences were 3.56 × 10⁻¹⁴ or less and 7.14 × 10⁻⁷ or less, respectively. The initial state digests differed. The companion hashes the in-memory state, while the production record identifies archived artefacts. The checks do not establish identical state bytes. Comparisons within each ledger require shared initialization for paired cells. We did not retrain the entire grid or rerun discovery selection. The synthetic `check` command is a software test and does not supply paper estimates.

[Table S3](screening.md) used 1,236 source runs from the assisted task (61,778 trial rows, 31 paired participants), the original perturbation ZIP (17 pairs) and the PRIT archive (97 blocks, 6,190 attempts and 5,659 hits in one case). All 53 scalar checks against the historical intermediate route agreed within 2.2 × 10⁻¹³. The Python exporter matched the original reader on group, task, target and accuracy across all 1,236 runs. This replay used the archived original relative paths. Automatic directory discovery was checked with fixtures. The MATLAB example has not been executed. Reconstructing the participant allocation from the source metadata with seed 20261207 matched all 62 assignments.
