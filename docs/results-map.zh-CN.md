[Original command paths / 原始命令路径](runtime.md)

# 图表与分析

[English](../README.md) · [中文](../README.zh-CN.md) · [方法](methods.zh-CN.md) · **图表与分析** · [复现指南](reproduction.zh-CN.md) · [数据来源](data-availability.zh-CN.md) · [下载](../DOWNLOADS.md)

## 重绘论文图

在仓库根目录运行 `python plot.py Fig2` 可单独重绘图 2。运行 `python plot.py` 可重绘全部六幅图。程序读取下表列出的汇总文件，将新的 PNG、PDF 和 SVG 写入 `build/figures/`。末列链接指向归档图。绘制全部六图时，程序还会将 11 项估计写入 `build/results/key-estimates.csv`。

| 图 | 分析 | 输入 | 绘图脚本 | 输出 |
|---|---|---|---|---|
| 1 | 练习表现与出勤 | [sample](../data/aggregates/figures/sample.csv), [visits](../data/aggregates/figures/visits.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [示意图](../figures/artwork/Fig1a.png) | [Fig1](../src/bci_learning/visualization/by_figure/Fig1.R) | [PNG](../figures/main/Fig1.png) · [PDF](../figures/main/Fig1.pdf) · [SVG](../figures/main/Fig1.svg) |
| 2 | 相同试次的离线重评分 | [sample](../data/aggregates/figures/sample.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [示意图](../figures/artwork/Fig2b.png) | [Fig2](../src/bci_learning/visualization/by_figure/Fig2.R) | [PNG](../figures/main/Fig2.png) · [PDF](../figures/main/Fig2.pdf) · [SVG](../figures/main/Fig2.svg) |
| 3 | 下一次表现预测与负对照 | [outcomes](../data/aggregates/figures/outcomes.csv) | [Fig3](../src/bci_learning/visualization/by_figure/Fig3.R) | [PNG](../figures/main/Fig3.png) · [PDF](../figures/main/Fig3.pdf) · [SVG](../figures/main/Fig3.svg) |
| S1 | 区间覆盖率与更新成本 | [diagnostics](../data/aggregates/figures/diagnostics.csv), [resources](../data/aggregates/figures/resources.csv) | [FigS1](../src/bci_learning/visualization/by_figure/FigS1.R) | [PNG](../figures/supplementary/FigS1.png) · [PDF](../figures/supplementary/FigS1.pdf) · [SVG](../figures/supplementary/FigS1.svg) |
| S2 | 策略的配对比较 | [policy](../data/aggregates/figures/policy.csv) | [FigS2](../src/bci_learning/visualization/by_figure/FigS2.R) | [PNG](../figures/supplementary/FigS2.png) · [PDF](../figures/supplementary/FigS2.pdf) · [SVG](../figures/supplementary/FigS2.svg) |
| S3 | 计入与排除基线过渡的返训比较 | [return](../data/aggregates/figures/return.csv) | [FigS3](../src/bci_learning/visualization/by_figure/FigS3.R) | [PNG](../figures/supplementary/FigS3.png) · [PDF](../figures/supplementary/FigS3.pdf) · [SVG](../figures/supplementary/FigS3.svg) |

[面板索引](../data/panels/Panel_index.csv)逐项列出来源、选取的行和绘图代码。也可查看[六图总览](overview.png)。

## 复算论文分析

[复现指南](reproduction.zh-CN.md)列出软件、输入格式和核对方法。下文的 `../sessions` 指 [Figshare 原始记录](data-availability.zh-CN.md)所在目录，`../aligned` 另存其他研究已对齐的中间记录。每个输出目录均应在仓库外，运行前不存在。

### 行为、离线重评分与开发组预测

```sh
python -m bci_learning human --raw ../sessions --out ../human-results
python -m bci_learning compare --human ../human-results
```

| 论文位置 | 计算方法和样本 | `../human-results` 中的文件 |
| --- | --- | --- |
| 图 1、图 S3、说明 S2.1 | [访视比较](../src/bci_learning/visits/comparisons.py)涉及 62 人、577 次访视、515 对相邻访视。各次出勤人数会变。返训分析将下一次的首轮表现分别与上次首轮、末轮比较，敏感性分析去掉第一次访视与第二次之间的过渡。原 42 人已包含在扩展样本中。 | `expanded.json`、`development.json` |
| 图 2、说明 S1.1 | [离线重评分](../src/bci_learning/eeg/cross_session.py)改变校准日期，在相同试次上比较提示目标分类的平衡准确率。扩展样本有 58 人、418 次配对测试访视，原样本有 40 人、277 次。 | `expanded.json`、`development.json` |
| 图 3a–c、表 S1、说明 S1.2–S1.4 和 S3.1 | [按人分组选择模型](../src/bci_learning/prediction/selection.py)并计算 [Brier 损失](../src/bci_learning/prediction/evaluation.py)。主分析 27 人、165 段，敏感性分析 28 人、174 段。仅用历史与记录质量的单独分析有 41 人、307 段。图 3b–d 的收益是表 S1 数值的 1,000 倍。 | `prediction.json` |
| 图 3d、表 S1 | [七项诊断](../src/bci_learning/prediction/controls.py)各做一次。六项与含漂移幅度的模型比较，仅用干扰变量的一项与训练均值比较。另算的条件系数衡量关联。 | `controls.json`、`conditional.json` |
| 图 S1a–b | [区间覆盖率](../src/bci_learning/prediction/coverage.py)使用四种设定，每种独立验证 500 次。名义 95% 区间修正后的平均覆盖率为 93.6%。区间以已拟合的预测为条件。 | `interval.json` |

### 探索性预测与其他研究的可比性

```sh
python -m bci_learning exploratory --raw ../sessions --out ../exploratory-results
python -m bci_learning compare --exploratory ../exploratory-results
python -m bci_learning screening --input ../aligned --out ../screening-results --check
```

| 论文位置 | 输入和解释范围 | 输出 |
| --- | --- | --- |
| 表 S5、说明 S2.1 和 S3.3 | [探索性预测](../src/bci_learning/prediction/exploratory.py)使用同一研究中未参与模型开发的人。历史信息比较有 19 人、144 段，神经增量比较使用其中 10 人、73 段。损失只在同一行内比较。原计划的确认性检验止于资格核查。 | `../exploratory-results/table-s5.csv` 含三行汇总。[核对命令](../src/bci_learning/prediction/s5_check.py)可加 `--reference FILE` 与独立汇总 CSV 比较。 |
| 表 S3 | [筛查统计](../src/bci_learning/screening.py)需按[数据来源](data-availability.zh-CN.md)合法取得各研究的资料，先对齐中间记录。具体步骤见[输入转换说明](screening.zh-CN.md)。其余行说明任务差异。这些研究均不能等同于图 3 的独立验证。 | `../screening-results/screening.json` |

### 更新策略模拟

```sh
python -m bci_learning simulate --out ../simulation-results --selection
python -m bci_learning compare --simulation ../simulation-results
```

| 论文位置 | 计算和比较单位 | `../simulation-results` 中的文件 |
| --- | --- | --- |
| 说明 S1.5–S1.8 和 S3.2 | [学习者与策略模型](../src/bci_learning/simulate.py)自行生成输入。可选的[选参步骤](../src/bci_learning/simulation/selection.py)对 16 组惩罚权重共做 15,360 次评价，未计入表 S4。省略 `--selection` 时直接使用论文给出的惩罚权重（10，10）。 | `simulated-models.json`，重复选参时另有 `selection.json` |
| 表 S4、说明 S2.2 | [轨迹核查](../src/bci_learning/simulation/audit.py)计入七种共同策略和矩阵模型的三项消融。论文中有 16,800 条矩阵轨迹产生有限结果，GRU 有 11,752 条有限结果和 8 条发散。 | `matrix.jsonl`、`gru.jsonl` 和两份 `*-audit.json` |
| 图 S1c–d、图 S2、表 S2 | [配对比较](../src/bci_learning/simulation/effects.py)使用八个留出条件。资源用量针对选择性更新，净收益扣除成本后在每种学习者内部比较。两项 GRU 比较各保留 29 个完整种子，其余各有 30 个。 | 每种学习者的 `*-paired.csv`、`*-effects.csv`，有逐日终点时另有 `*-trajectories.csv` |

已有两份 JSONL 时，运行 `python -m bci_learning.simulation.audit --simulation ../simulation-results --out ../audit-results` 即可复算轨迹汇总，无需重新训练。模拟只在模型学习者中比较策略。要对真人开展延迟测试，还需新的数据。
