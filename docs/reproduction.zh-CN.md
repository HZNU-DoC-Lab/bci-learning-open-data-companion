[Original command paths / 原始命令路径](runtime.md)

# 论文科研复现

[English](../README.md) · [中文](../README.zh-CN.md) · [方法](methods.zh-CN.md) · [图表与分析](results-map.zh-CN.md) · **复现指南** · [数据来源](data-availability.zh-CN.md) · [下载](../DOWNLOADS.md)

## 安装

请在仓库根目录使用独立的 Python 3.11 环境。两条命令都只用标准库。第一条核验整个归档，第二条读取七份[汇总表](../data/aggregates/figures)并核对[十一项估计值](../data/aggregates/figures/key-estimates.csv)。

```sh
python verify.py
python -m bci_learning summary
```

处理脑电和运行矩阵学习者自检需要[基础依赖](../requirements.txt)。请保留 Python 断言。回归测试检查缺行、重复记录、分折隔离、预测时点和 Brier 损失。集成检查使用包含命中和超时的合成 MATLAB 文件，覆盖脑电特征、离线重评分、嵌套预测、七项对照、一条完整的固定策略矩阵轨迹和一次选择性更新。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m bci_learning check
```

如需检查 CPU 版 GRU 或运行完整模拟，可直接安装[含 GRU 的依赖](requirements-gru.txt)。它包含基础依赖，GRU 自检也包含上一组集成检查。还可使用 [Conda 环境](environment.yml)。

```sh
python -m pip install -r docs/requirements-gru.txt
python -m bci_learning check --gru
```

## 重绘图表

绘图需要 R、Cairo 和 png 包，已在 R 4.4.1 与 png 0.1-8 上验证。缺少 png 时，在 R 中运行 `install.packages("png")`。从仓库根目录检查原有图件，再生成一套新图。

```sh
Rscript --vanilla tests/verify.R
python plot.py
```

[plot.py](../scripts/plot.py) 调用[原版 R 绘图程序](../src/bci_learning/visualization/render.R)并检查全部 18 个图件，默认输出到 `build/figures`。若只需两幅图并要更换输出目录，运行 `python plot.py Fig1 FigS2 --out ../bci-output`。

直接用 R 绘图时运行 `Rscript --vanilla paper_figures/render.R`。只复算 11 项统计量时，基础 R 即可运行 `Rscript --vanilla paper_figures/analyse.R`。二者都将汇总表写入 `build/results/key-estimates.csv`。设置 `BCI_OUTPUT_DIR` 后，[R 核验程序](../tests/verify.R)检查指定目录中的新表和全部重绘图。未设置时检查仓库原件。

六幅图均宽 180 mm，PNG 为 600 dpi。图 1a 和 2b 使用[原始示意图](../figures/artwork)。字体差异可能影响渲染。

## 从原始记录开始

按 [Figshare 第 1 版](https://doi.org/10.6084/m9.figshare.13123148.v1) 的使用条款获取并按平台元数据校验文件。解压 598 份会话，保留原文件名 `S<number>_Session_<number>.mat`，每份仅保留一份。替换下列示例路径，输出目录应为新目录。

```sh
python -m bci_learning inventory --raw ../sessions
python -m bci_learning human --raw ../sessions --out ../human-results --cache ../local-cache.json
python -m bci_learning compare --human ../human-results
```

| 论文位置 | 程序和口径 | 输出 |
|---|---|---|
| 图 1、S3 | [读入及筛选](../src/bci_learning/human.py)、[逐人统计](../src/bci_learning/visits/comparisons.py)。62 人，577 次训练，超时记未命中，日期矛盾处截断 | development.json、expanded.json |
| 图 2 | [跨次重评分](../src/bci_learning/eeg/cross_session.py)。58 人，418 次匹配，在相同试次比较不同校准日期 | 同上 |
| 图 3、表 S1 | [嵌套预测](../src/bci_learning/prediction/selection.py)、[模型](../src/bci_learning/prediction/forecast.py)、[统计及对照](../src/bci_learning/prediction/evaluation.py) | prediction.json、controls.json、conditional.json |
| 图 S1a–b | [精度模拟](../src/bci_learning/prediction/precision.py)、[覆盖率](../src/bci_learning/prediction/coverage.py) | interval.json |
| 图 S1c–d、S2、表 S2、S4 | [模拟](../src/bci_learning/simulate.py)、[策略](../src/bci_learning/simulation/policy.py)、[配对比较](../src/bci_learning/simulation/effects.py) | 各架构的 JSONL 和 CSV |

[划分代码](../src/bci_learning/visits/allocation.py)按组别和会话数以种子 20261207 重建划分。[脑电配置](../src/bci_learning/eeg.json)给出七个通道、头皮电极布局及 100 Hz 四阶抗混叠滤波设置。[会话读取器](../src/bci_learning/eeg/sessions.py)用于提取左右运动想象任务记录。`human` 命令仅对开发组进行预测。先使用既往表现和信号质量，再依次加入无符号漂移幅度（B2）和有符号的兼容性指标（F）。主分析 27 人 165 段，敏感性分析在参考模型内层划分缺少类别时使用原定 C = 0.1，保留原资格标准，预期 28 人 174 段。Brier 损失越低越好，增益为正说明新增特征有帮助。七项对照各执行一次。条件模型分别使用此前会话均值和回顾性均值。区间校准保留全部 42 人的缺失模式，按每组 10 人模拟，不需要独立组的预测成绩。区间只反映给定已拟合预测的变异。独立模拟覆盖率 93.6%，低于原采用标准 94%。表 S3 为其他来源的可比性说明。表 S5 的探索性分析单独运行。

原始记录、临时目录和结果目录请放在仓库外，每次分析指定新的输出目录。62 人共有 598 份输入文件，各序列在首次日期倒序处截断后保留 577 次访视，共 515 对相邻访视。图 3 的预测只用开发组，同一参与者的记录在[内外层分折](../src/bci_learning/prediction/selection.py)时保持在一起。

## 本地复算与表 S3

有独立下载回执时，在 `inventory` 后加 `--checksums ../receipt.csv`。CSV 首行为 `name,size,sha256`，每个原文件一行，按文件名核对字节数和 SHA-256。省略回执时只核对名称、编号和数量。不得用待验文件现场生成回执，再声称来源已经验证。

`human` 可省略 `--cache`。指定时会把重评分记录、访视统计和开发组预测变量写入新的私有文件，同时打印其摘要。缓存含个人级数据，放在仓库外并限制访问。用上次生成时记录的摘要替换下列占位符。复算将重新拟合开发模型、运行七项对照和两组各 2,000 次区间模拟。原始脑电无需再次处理。

```sh
python -m bci_learning recalculate --input ../local-cache.json --sha256 SAVED_SHA256 --out ../recomputed
python -m bci_learning compare --human ../recomputed
python -m bci_learning screening --input ../aligned --out ../screening-results --check
```

运行最后一条命令前，按[输入转换说明](screening.zh-CN.md)生成 `../aligned`。最后一条命令独立复算表 S3 的三项量化比较，写出 `screening.json`。按[来源条款](data-availability.zh-CN.md)取得数据，保留原匿名代号的排序。D6、D7 按人重采样，D9 按日重采样。输入为 UTF-8 CSV，小数命中率范围 0 到 1，列名如下。

- `D6_units.csv` — `participant,source_cohort,task_stratum,first_shared_session,last_shared_session,first_online_accuracy,last_online_accuracy`
- `D7_paired_recovery.csv` — `participant,WMP_session,OMP_session,WMP_early,WMP_late,OMP_early,OMP_late,WMP_after_OMP,source_order_verified_by_tracker`
- `blocks.csv` — `day,block,method,round,n,hits,fraction,protocol,matching_files,verified_deployment`

## Table S5

[v0.1.1 源码包](../DOWNLOADS.md)包含探索性预测和独立核对两步。按上文安装核心依赖，使用同一批 598 份会话文件。单独运行以下命令，将结果写到仓库外一个尚不存在的目录。

```sh
python -m bci_learning exploratory --raw ../sessions --out ../exploratory-results
python -m bci_learning compare --exploratory ../exploratory-results
```

[读取程序](../src/bci_learning/human.py)重建原人员划分。[预测程序](../src/bci_learning/prediction/exploratory.py)仅在开发组按参与者分四折选择惩罚系数，再用相应开发样本拟合。先用截至预测时点的信息生成概率，再与下一次训练的实际结局配对。

- 历史表现与记录质量模型使用 11 个变量，分别与按人等权的开发组均值和最近一次训练的平滑命中率比较。此项不要求参考分类器达标。
- 神经比较沿用开发组主分析样本。两种模型使用相同的历史、记录质量、漂移幅度和试次，只有一个模型加入神经变化方向。本项仅在保留组校准的内层分折缺少类别时使用原定备用值 C = 0.1，仍要求平衡准确率至少为 55%。

程序显示四组样本量，只写出一个含三行汇总结果的 `table-s5.csv`。增益为正表示 Brier 损失下降。先对每段内的试次求均值，再在每个人内平均各段，最后按人等权。百分位区间固定预测值，以种子 20261209 对参与者整组重采样 2,000 次，未计入选参和拟合的不确定性。神经样本属于历史样本的子集，请在同一行内比较两种模型。

这些探索性比较使用同一研究中此前已做行为及离线分类分析的保留参与者。确认性检验止于资格核对。此命令不启动正式检验，也不改动原开发分析。复核使用既有会话特征、开发组记录和已保存的预测核对配对结果，未重新处理全部原始文件。

核对命令 `compare --exploratory` 以分析名、基线、模型联合定位三行，检查表 S5 刊列精度、人数、有效段数、胜负人数及试次关系。只有另有独立冻结的同格式表时，才加 `--reference ../frozen/table-s5.csv` 逐项比较全部 54 格。禁止把输出或其链接用作参考。参照表不随公开包提供。

## 复跑模拟

```sh
python -m bci_learning simulate --out ../simulation-results
python -m bci_learning compare --simulation ../simulation-results
```

完整串行复跑计算量大。先从 960 条发现条件轨迹拟合模拟预测器，默认沿用两个权重各 10。需要重做选参时，在第一次模拟命令加 `--selection`，程序在发现条件检验 16 种组合，核对选择后复用入选单元。28 个条件、两种维度、30 个种子，每条完整轨迹 1,500 个回合。矩阵模型覆盖六个基线、选择性更新及三种消融，GRU 覆盖七种主策略。保留数值发散行，按各对照的完整种子配对，计算一半、原值、两倍成本下的净收益。模拟表现不能证明真实在线控制获益。

[模拟入口](../src/bci_learning/simulate.py)只需 CPU 和含 PyTorch 的环境，无需脑电文件。[协议](../src/bci_learning/simulation/calibration.py)和[更新规则](../src/bci_learning/simulation/policy.py)给出参数及标签预算。八个留出条件提供报告中的策略对照。程序生成 `simulated-models.json`、`matrix.jsonl`、`gru.jsonl`、`matrix-effects.csv` 和 `gru-effects.csv`。加上 `--selection` 时还会写入 `selection.json`。


```sh
python -m bci_learning.simulation.audit --simulation ../simulation-results --out ../audit-results
```

从已有两份轨迹账本重建策略效应、配对表、分母及可用的逐日端点无需训练。每个计划键必须恰好出现一次，原始发散也要保留。旧账本若完全没有逐日端点，程序跳过该项并记录状态。缺行、重复、测试轨迹或端点字段不全均会报错。请对照[实测范围](validation.zh-CN.md)和[图表索引](results-map.zh-CN.md)。

<a id="replay-sensitivity"></a>

## 图 2 试次抽样敏感性（补充说明 S1.1）

在仓库根目录或源数据包根目录用 Python 3.11 及以上版本运行 `python -B scripts/check_sampling.py`。仓库的 `python -B run.py statistics` 也调用同一[复核脚本](../scripts/check_sampling.py)。

[逐轮表](../data/aggregates/sampling/by_seed.csv)只收录新增 50 轮（种子 20261208–20261257）。每轮先对每人的访视取平均，再对 58 人等权平均。first、recent、same 依次表示首次、最近一次既往和当日分类器的平衡准确率（%）。same 分别减去前两者，得到 gain_first 和 gain_recent（百分点）。[汇总表](../data/aggregates/sampling/results.csv)记录原估计和区间、新增轮次均值及按人重抽的区间、轮间样本标准差、范围和正值轮数。

脚本复算 100 项差值及每个指标的 5 项汇总统计，绝对容差为 1e-10。原始估计和参与者区间沿用存档值。与完整复跑对照时按种子匹配，排除原始种子 20261207。复算区间和个体差值变号人数需要参与者记录。

在仓库根目录安装核心依赖后，用依法取得的同一套 v1 数据（598 个会话）和新的输出路径运行。只执行离线分类。

```sh
python -B run.py prepare --out ../replay-code
cd ../replay-code
python -B -m bci_learning.eeg.sensitivity ../sessions ../replay-results
```

可用 --checksums 提供独立的 name,size,sha256 清单。保留主图的整场每类至少 30 次、训练和评价分别有两类以及逐人等量抽样规则。每次重新抽取两部分试次，按 run 重新选择正则化参数并拟合。同次评价的所有模型共享测试试次。5/58 人每类测试仅 2–5 次。

by_seed.csv 首行是主图种子 20261207，其余为 20261208–20261257。summary.csv 的均值和区间仅使用新增 50 轮，先在每人内平均访视和轮次，再等权平均 58 人，按人自助重抽 2,000 次（种子 20261209）。budgets.csv 按每类试次数统计人数。准确率为百分比，差值为百分点。418 次配对评价中，同日相对初始和最近旧模型的群体优势在每轮都为正，均值分别为 4.60 [3.13, 5.99] 和 2.53 [1.63, 3.39]。分别有 49 和 53 人的差值跨轮次出现正负两个方向。此检查只改变抽样，不检验新的纳入条件或在线效果。
