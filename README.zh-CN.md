# BCI Learning Open Data｜BCI 学习与自适应解码

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat)](#快速上手)
[![Release](https://img.shields.io/badge/release-v0.1.1-286090?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.1)
[![Code license](https://img.shields.io/badge/code-MIT-22863a?style=flat)](LICENSE)
[![Data license](https://img.shields.io/badge/data-CC%20BY%204.0-007C83?style=flat)](data/LICENSE.md)
[![Repository size](https://img.shields.io/github/repo-size/HZNU-DoC-Lab/bci-learning-open-data-companion?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion)
[![Stars](https://img.shields.io/github/stars/HZNU-DoC-Lab/bci-learning-open-data-companion?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/stargazers)
[![Forks](https://img.shields.io/github/forks/HZNU-DoC-Lab/bci-learning-open-data-companion?style=flat)](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/forks)

[English](README.md) · [主要发现](#主要发现) · [快速上手](#快速上手) · [图表与分析](#图表与分析) · [复现范围](#复现范围) · [数据获取](#数据获取)

**论文** · *When learners and machines adapt together: interpreting progress with evidence from longitudinal brain–computer interface training*

## 研究概述

练习用运动想象控制光标后，人们在下一次训练开始时能保留多少进步？如果脑电记录完全相同，换一个校准日期，解码器的成绩又会改变多少？

我们比较了 62 名参与者相邻两次训练的开始和结束表现，再用不同日期校准的解码器对同一批脑电试次做离线重评分。我们还检验了脑电变化能否帮助预测下一次表现，并用两类模拟学习者比较解码器更新策略。

## 主要发现

**怎样读图 1** · 训练后期的平均命中率高于初期（c），但到第 11 次训练时，参加人数也从 62 人降到了 37 人（d）。看同一个人的变化要读 e。下次训练的首个区块比上次开头**高 2.15 个百分点**，比上次结束时**低 4.08 个百分点**。

![图 1。光标控制任务、首末次进步人数、在线命中率、出勤人数和个体内变化](figures/main/Fig1.png)

**源数据** · [图 1](figures/main/Fig1.png) · [访视数据](data/aggregates/figures/visits.csv) · [绘图代码](src/bci_learning/visualization/by_figure/Fig1.R) · [面板索引](data/panels/Panel_index.csv)

我们分析了 62 名参与者的 577 次访视，比较同一个人在不同时间的表现，并用不同解码器回放同一批脑电试次，考察行为变化与校准变化各自的影响。

| 研究问题 | 比较方法 | 主要发现与适用范围 |
| --- | --- | --- |
| 哪些进步延续到了下次访视？ | 比较同一人的首末访视和相邻访视。 | 62 人共完成 577 次纳入分析的训练。44 人末次命中率高于首次，全组平均提高 11.62 个百分点（95% 区间 6.66 至 16.43）。排除从基线到下次训练的那次过渡后，回访时相对上次开头和结尾的差值分别为 +0.83 和 −4.42 个百分点。练习能否缩小相对上次结尾的差距仍不确定（校正后 *P* = 0.070，[图 S3](figures/supplementary/FigS3.png)）。 |
| 校准改善了多少？ | 以当日和既往校准参数回放相同试次。 | 在 58 人的 418 次配对测试中，当日校准的平衡准确率比首次校准高 5.51 个百分点，比最近一次既往校准高 3.94 个百分点。[图 2](figures/main/Fig2.png) 比较的是相同记录上的离线解码，在线控制能否同样获益仍待验证。 [50 轮重抽样](docs/reproduction.zh-CN.md#replay-sensitivity)的平均优势分别为 4.60 和 2.53 个百分点。 |
| 能否预测下一次表现？ | 在开发样本中比较行为历史、信号质量和脑电变化。 | 开发组 42 人中，27 人贡献了 165 次可用于主分析的相邻访视。相对于训练集均值，加入既往表现和信号质量后，Brier 损失降低 10.62%。在已有漂移幅度的基础上加入漂移方向，损失反而增加 0.94%（[图 3](figures/main/Fig3.png)）。损失越低，预测越准。 |
| 哪种更新策略表现最好？ | 比较矩阵学习者和 GRU 学习者的更新策略。 | 与定期更新相比，选择性更新使矩阵学习者获得更高的净回报，却使门控循环单元（GRU）学习者的净回报降低。每日监督校准在两类学习者中都优于选择性更新。矩阵模拟的 16,800 条轨迹均得到有限值。GRU 模拟的 11,760 条轨迹中，11,752 条得到有限值，8 条出现非有限值。策略比较在各模型内使用配对完整的随机种子，两种模型的回报尺度不同。见[图 S2](figures/supplementary/FigS2.png)。 |

预定的确认性预测未达到样本资格门槛。补充表 S5 报告探索性比较。

[研究细节与补充结果](docs/analysis-guide.zh-CN.md)

## 快速上手

### 环境与命令

在仓库根目录使用独立的 Python 3.11 环境，先检查发布包，再复算公开统计。

~~~bash
python run.py verify
python run.py statistics
~~~

### 预期输出

命令核对文件清单并报告 25 个图表面板和 11 项估计。图 2 另从[新增 50 轮抽样表](data/aggregates/sampling/by_seed.csv)复算两项校准增益，并与[汇总结果](data/aggregates/sampling/results.csv)核对。每次运行都会打印在 `outputs/` 下创建的独立目录。

### 重绘论文图表

请安装支持 Cairo 的 R 和 R 包 `png`，并确保命令行可以运行 `Rscript`。

~~~bash
python run.py figures
~~~

在打印出的目录内打开 `build/figures/`，可查看 3 幅主图和 3 幅补图。

如需一次运行以上三步，请使用 `python run.py reproduce`。原始流程见[命令指南](docs/runtime.md)。

## 图表与分析

| 图号 | 分析 | 源数据 | 代码 |
| --- | --- | --- | --- |
| [图 1](figures/main/Fig1.png) | 练习与出勤 | [面板数据](docs/figure-inputs.zh-CN.md#图-1) | [绘图脚本](src/bci_learning/visualization/by_figure/Fig1.R) |
| [图 2](figures/main/Fig2.png) | 相同试次的离线回放 | [面板数据](docs/figure-inputs.zh-CN.md#图-2) | [绘图脚本](src/bci_learning/visualization/by_figure/Fig2.R) |
| [图 3](figures/main/Fig3.png) | 下次访视预测与对照 | [面板数据](docs/figure-inputs.zh-CN.md#图-3) | [绘图脚本](src/bci_learning/visualization/by_figure/Fig3.R) |
| [图 S1](figures/supplementary/FigS1.png) | 区间覆盖率与更新成本 | [面板数据](docs/figure-inputs.zh-CN.md#图-s1) | [绘图脚本](src/bci_learning/visualization/by_figure/FigS1.R) |
| [图 S2](figures/supplementary/FigS2.png) | 更新策略的配对比较 | [面板数据](docs/figure-inputs.zh-CN.md#图-s2) | [绘图脚本](src/bci_learning/visualization/by_figure/FigS2.R) |
| [图 S3](figures/supplementary/FigS3.png) | 基线间隔后的回访表现 | [面板数据](docs/figure-inputs.zh-CN.md#图-s3) | [绘图脚本](src/bci_learning/visualization/by_figure/FigS3.R) |

[访视增益与回访斜率](docs/methods.md#visit-gains-and-return-slopes)

## 复现范围

| 复现任务 | 已提供材料 | 额外条件 |
| --- | --- | --- |
| L1 · 重绘图表 | [面板表](data/panels) · [绘图代码](src/bci_learning/visualization/render.R) | R 与 png 包 |
| L2 · 核对统计 | [练习、校准与预测](docs/analysis-guide.zh-CN.md) | 复算策略与资源均值，核对已保存区间。重新估计逐人区间需要会话记录。 |
| L3 · 重跑实验 | [方法与输入要求](docs/data-availability.md) | 会话记录、脑电信号和原参与者划分 |

[详细方法、结果与局限](docs/analysis-guide.zh-CN.md)

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| [run.py](run.py) | 运行入口 |
| [configs](configs) | 命令、依赖与原始路径 |
| [src/bci_learning](src/bci_learning) | 科研与绘图代码 |
| [scripts](scripts) | 流程工具 |
| [data/aggregates](data/aggregates) | 汇总输入 |
| [data/panels](data/panels) | 图源表与面板索引 |
| [figures/main](figures/main) | 主图 |
| [figures/supplementary](figures/supplementary) | 补图 |
| [figures/artwork](figures/artwork) | 原始示意图 |
| [examples](examples) | 运行示例 |
| [tests](tests) | 软件检查 |
| [docs](docs) | 方法与复现说明 |

## 数据获取

我们提供六幅图的汇总估计、面板数据和[模拟汇总表](data/aggregates/simulation)。统计入口从分组均值复算 12 项策略差异中的 10 项。另两项的有效种子集合不同，仅核对原配对结果。重新分析脑电信号需从 Figshare 获取[原始记录](https://doi.org/10.6084/m9.figshare.13123148.v1)。公开文件不含参与者记录、拟合权重和保留组逐人预测结果。

[下载源数据](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/download/v0.1.1/BCI-Source-Data.zip) · [数据来源与条款](docs/data-availability.zh-CN.md) · [全部下载](DOWNLOADS.md)

## 引用

引用软件时，请按 [CITATION.cff](CITATION.cff) 引用 HZNU-DoC-Lab 发布的 [v0.1.1](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.1)。使用脑电记录时，请同时引用 [Stieger 等的数据论文](https://doi.org/10.1038/s41597-021-00883-1)和[原始数据集](https://doi.org/10.6084/m9.figshare.13123148.v1)。引用论文时请注明所用版本。

首次发布 · 2026-12-27 UTC

## 许可

作者编写的代码采用 [MIT 许可](LICENSE)。作者原创的汇总数据和图表采用 [CC BY 4.0 许可](data/LICENSE.md)。第三方数据、模型及其他材料沿用各自的许可条款。

## 联系与反馈

如有复现问题，请在 [Issue](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/issues) 中注明软件版本、运行命令、相关图号或分析及实际输出。请勿附上个人数据或受限材料。
