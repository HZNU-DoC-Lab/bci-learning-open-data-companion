# 研究细节与原始命令

[首页](../README.zh-CN.md) · [运行路径](runtime.md)

以下原始命令在 `python run.py prepare --out outputs/native` 创建的目录中运行。链接指向当前版本中相应的文件。

## 主要发现

**怎样读图 1** · 训练后期的平均命中率高于初期（c），但到第 11 次训练时，参加人数也从 62 人降到了 37 人（d）。看同一个人的变化要读 e。下次训练的首个区块比上次开头**高 2.15 个百分点**，比上次结束时**低 4.08 个百分点**。

![图 1。光标控制任务、首末次进步人数、在线命中率、出勤人数和个体内变化](../figures/main/Fig1.png)

**练习表现。** 62 人共完成 577 次纳入分析的训练。44 人末次命中率高于首次，全组平均提高 11.62 个百分点（95% 区间 6.66 至 16.43）。排除从基线到下次训练的那次过渡后，回访时相对上次开头和结尾的差值分别为 +0.83 和 −4.42 个百分点。练习能否缩小相对上次结尾的差距仍不确定（校正后 *P* = 0.070，[图 S3](../figures/supplementary/FigS3.png)）。

**解码器校准。** 在 58 人的 418 次配对测试中，当日校准的平衡准确率比首次校准高 5.51 个百分点，比最近一次既往校准高 3.94 个百分点。[图 2](../figures/main/Fig2.png) 比较的是相同记录上的离线解码，在线控制能否同样获益仍待验证。

**下一次表现预测。** 开发组 42 人中，27 人贡献了 165 次可用于主分析的相邻访视。相对于训练集均值，加入既往表现和信号质量后，Brier 损失降低 10.62%。在已有漂移幅度的基础上加入漂移方向，损失反而增加 0.94%（[图 3](../figures/main/Fig3.png)）。损失越低，预测越准。

[补充表 S5](reproduction.zh-CN.md#table-s5) 报告了同一研究保留组中的两项探索性分析。原定确认性检验停在资格核查。采用备用校准后，20 名保留参与者中有 10 人符合神经比较条件，加上开发组的 27 人，合计 37 人。原方案要求保留组至少 15 人，两组合计至少 40 人。

| 探索性样本 | 结果 |
| --- | --- |
| 行为历史与记录质量 · 19 人、144 段 | 相对开发组均值，损失降低 9.47%。相对仅用上次表现，损失降低 0.73%，后一项增益的区间包含零。 |
| 脑电变化方向 · 上述 19 人中的 10 人、73 段 | 加入方向信息后，损失增加 0.09%。其中 2 人预测改善，平均增益的区间包含零。 |

**模拟。** 与定期更新相比，选择性更新使矩阵学习者获得更高的净回报，却使门控循环单元（GRU）学习者的净回报降低。每日监督校准在两类学习者中都优于选择性更新。矩阵模拟的 16,800 条轨迹均得到有限值。GRU 模拟的 11,760 条轨迹中，11,752 条得到有限值，8 条出现非有限值。策略比较在各模型内使用配对完整的随机种子，两种模型的回报尺度不同。见[图 S2](../figures/supplementary/FigS2.png)。

## 快速上手

### 环境与命令

下载 [v0.1.1 源码包](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/archive/refs/tags/v0.1.1.zip)并完整解压。在仓库根目录用 Python 3.11 执行以下两条命令，只需标准库。

```sh
python verify.py
python examples/check_replay.py
```

### 预期输出

第一条命令检查[文件哈希](../MANIFEST.csv)、[每个面板的来源](../data/panels/Panel_index.csv)并复算 [11 项统计量](../data/aggregates/figures/key-estimates.csv)。第二条命令从图 2c 的准确率复算图 2d 的两项校准收益。若只想核对统计表，可运行 `python -m bci_learning summary`。

### 重绘论文图表

安装 R、Cairo 和 png 包后，运行 `python plot.py` 重绘六幅图。[复现指南](reproduction.zh-CN.md)另列原始脑电分析、分组预测和两类学习者模拟的操作方法。

## 图表与分析

| 图 | 分析 | 输入 | 绘图脚本 | 输出 |
|---|---|---|---|---|
| 1 | 练习表现与出勤 | [sample](../data/aggregates/figures/sample.csv), [visits](../data/aggregates/figures/visits.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [示意图](../figures/artwork/Fig1a.png) | [Fig1](../src/bci_learning/visualization/by_figure/Fig1.R) | [PNG](../figures/main/Fig1.png) · [PDF](../figures/main/Fig1.pdf) · [SVG](../figures/main/Fig1.svg) |
| 2 | 相同试次的离线重评分 | [sample](../data/aggregates/figures/sample.csv), [outcomes](../data/aggregates/figures/outcomes.csv) · [示意图](../figures/artwork/Fig2b.png) | [Fig2](../src/bci_learning/visualization/by_figure/Fig2.R) | [PNG](../figures/main/Fig2.png) · [PDF](../figures/main/Fig2.pdf) · [SVG](../figures/main/Fig2.svg) |
| 3 | 下一次表现预测与负对照 | [outcomes](../data/aggregates/figures/outcomes.csv) | [Fig3](../src/bci_learning/visualization/by_figure/Fig3.R) | [PNG](../figures/main/Fig3.png) · [PDF](../figures/main/Fig3.pdf) · [SVG](../figures/main/Fig3.svg) |
| S1 | 区间覆盖率与更新成本 | [diagnostics](../data/aggregates/figures/diagnostics.csv), [resources](../data/aggregates/figures/resources.csv) | [FigS1](../src/bci_learning/visualization/by_figure/FigS1.R) | [PNG](../figures/supplementary/FigS1.png) · [PDF](../figures/supplementary/FigS1.pdf) · [SVG](../figures/supplementary/FigS1.svg) |
| S2 | 策略的配对比较 | [policy](../data/aggregates/figures/policy.csv) | [FigS2](../src/bci_learning/visualization/by_figure/FigS2.R) | [PNG](../figures/supplementary/FigS2.png) · [PDF](../figures/supplementary/FigS2.pdf) · [SVG](../figures/supplementary/FigS2.svg) |
| S3 | 排除首次长间隔的敏感性分析 | [return](../data/aggregates/figures/return.csv) | [FigS3](../src/bci_learning/visualization/by_figure/FigS3.R) | [PNG](../figures/supplementary/FigS3.png) · [PDF](../figures/supplementary/FigS3.pdf) · [SVG](../figures/supplementary/FigS3.svg) |

## 复现范围

[Python](../src/bci_learning/tables.py) 和 [R](../src/bci_learning/visualization/lib/estimates.R) 分别从汇总表复算关键数值。区间和未校正的 *P* 值来自原分析。[图 S1](../figures/supplementary/FigS1.png) 中，标称 95% 的区间经修正后覆盖率从 85.7% 提高到 93.6%，仍低于原定的 94% 采用标准。重绘图表不会重新拟合模型。

[人体分析](../src/bci_learning/human.py)需要原始脑电记录，[模拟](../src/bci_learning/simulate.py)自行生成输入。单独运行[探索性预测](../src/bci_learning/prediction/exploratory.py)可生成同一研究内的汇总比较。仓库不含个人记录、拟合权重或确认性评分入口。仅凭观察到的进步还不能判断学习效果能否持久。

[实测结果](validation.zh-CN.md)记录了开发组原始数据复跑的范围。[表 S3](screening.zh-CN.md)说明了另外三项研究的输入转换，[表 S5](reproduction.zh-CN.md#table-s5)提供探索性预测的复算与核对步骤。各节列明需另行获取的输入。

[研究方法](methods.zh-CN.md) · [图表与分析](results-map.zh-CN.md) · [复现说明](reproduction.zh-CN.md) · [数据来源](data-availability.zh-CN.md) · [下载](../DOWNLOADS.md)
