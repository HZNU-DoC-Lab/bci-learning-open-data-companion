# 逐图输入

[首页](../README.zh-CN.md)

## 图 1

练习与出勤

| 面板 | 分析与筛选 | 源数据 | 绘图入口 |
| --- | --- | --- | --- |
| 1a | Motor imagery and cursor control | [Fig1a.png](../figures/artwork/Fig1a.png) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1b | Improved / Online success | [sample.csv](../data/aggregates/figures/sample.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1c | success by visit | [visits.csv](../data/aggregates/figures/visits.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1d | users by visit | [visits.csv](../data/aggregates/figures/visits.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |
| 1e | practice | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig1.R](../src/bci_learning/visualization/by_figure/Fig1.R#L1) |

## 图 2

相同试次的离线回放。图中估计沿用原始种子，补充说明 S1.1 另用[新增 50 轮抽样表](../data/aggregates/sampling/by_seed.csv)做[敏感性复核](reproduction.zh-CN.md#replay-sensitivity)。

| 面板 | 分析与筛选 | 源数据 | 绘图入口 |
| --- | --- | --- | --- |
| 2a | Online success, Offline replay, Forecast cohort, Primary forecast | [sample.csv](../data/aggregates/figures/sample.csv) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |
| 2b | Calibration and replay | [Fig2b.png](../figures/artwork/Fig2b.png) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |
| 2c | replay | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |
| 2d | advantage | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig2.R](../src/bci_learning/visualization/by_figure/Fig2.R#L1) |

## 图 3

下次访视预测与对照

| 面板 | 分析与筛选 | 源数据 | 绘图入口 |
| --- | --- | --- | --- |
| 3a | loss | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |
| 3b | gain | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |
| 3c | sensitivity | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |
| 3d | controls | [outcomes.csv](../data/aggregates/figures/outcomes.csv) | [Fig3.R](../src/bci_learning/visualization/by_figure/Fig3.R#L1) |

## 图 S1

区间覆盖率与更新成本

| 面板 | 分析与筛选 | 源数据 | 绘图入口 |
| --- | --- | --- | --- |
| S1a | coverage_original, coverage_corrected | [diagnostics.csv](../data/aggregates/figures/diagnostics.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |
| S1b | width_original, width_corrected | [diagnostics.csv](../data/aggregates/figures/diagnostics.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |
| S1c | updates | [resources.csv](../data/aggregates/figures/resources.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |
| S1d | labels | [resources.csv](../data/aggregates/figures/resources.csv) | [FigS1.R](../src/bci_learning/visualization/by_figure/FigS1.R#L1) |

## 图 S2

更新策略的配对比较

| 面板 | 分析与筛选 | 源数据 | 绘图入口 |
| --- | --- | --- | --- |
| S2a | Matrix / Fixed, Performance trigger, Periodic | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2b | GRU / Fixed, Performance trigger, Periodic | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2c | Matrix / Drift trigger, Daily supervised | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2d | GRU / Drift trigger, Daily supervised | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2e | Matrix / Unsupervised alignment | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |
| S2f | GRU / Unsupervised alignment | [policy.csv](../data/aggregates/figures/policy.csv) | [FigS2.R](../src/bci_learning/visualization/by_figure/FigS2.R#L1) |

## 图 S3

基线间隔后的回访表现

| 面板 | 分析与筛选 | 源数据 | 绘图入口 |
| --- | --- | --- | --- |
| S3a | all_opening, train_opening, all_close, train_close | [return.csv](../data/aggregates/figures/return.csv) | [FigS3.R](../src/bci_learning/visualization/by_figure/FigS3.R#L1) |
| S3b | all_slope, train_slope | [return.csv](../data/aggregates/figures/return.csv) | [FigS3.R](../src/bci_learning/visualization/by_figure/FigS3.R#L1) |
