[Original command paths / 原始命令路径](runtime.md)

# 数据获取

[English](../README.md) · [中文](../README.zh-CN.md) · [方法](methods.zh-CN.md) · [图表与分析](results-map.zh-CN.md) · [复现指南](reproduction.zh-CN.md) · **数据来源** · [下载](../DOWNLOADS.md)

## 随图提供的文件

六幅图用到七份[汇总源表](../data/aggregates/figures)。第八份 [key-estimates.csv](../data/aggregates/figures/key-estimates.csv) 记录 11 项供比较的估计。[面板索引](../data/panels/Panel_index.csv)将 23 个数值面板和两张示意图对应到输入文件。[下载说明](../DOWNLOADS.md)列出图源与分析代码的不同用途。模拟自行生成输入。

[图 2 抽样表](../data/aggregates/sampling)由 HZNU-DoC-Lab 根据 James Stieger 的 [Figshare v1 数据](https://doi.org/10.6084/m9.figshare.13123148.v1)计算（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，[DOI 登记](https://api.datacite.org/dois/10.6084/m9.figshare.13123148.v1)）。我们重抽试次、重新拟合分类器，先在每位参与者内平均，再按人等权汇总。使用时请引用数据集和 [Stieger 等（2020）](https://doi.org/10.1093/cercor/bhaa234)。表中不含脑电信号或个人得分。

## 图 1–3、S1a–b、S3 和表 S1、S5 所用记录

阅读 [Stieger 等人的数据论文](https://doi.org/10.1038/s41597-021-00883-1)，按发布方条款取得 [Figshare 第 1 版](https://doi.org/10.6084/m9.figshare.13123148.v1)，按发布方元数据核对下载文件。将 62 人的 598 份 MATLAB 会话文件各解压一次，存于仓库外，保留原文件名 `S<number>_Session_<number>.mat`。

```sh
python -m bci_learning inventory --raw ../sessions
python -m bci_learning inventory --raw ../sessions --checksums ../receipt.csv
```

第一条命令检查文件名、重复会话、编号和总数。第二条可选，需提供此前独立记录的可信 CSV，列名依次为 `name,size,sha256`，每份解压后的文件一行，依次填写不带目录的文件名、字节数和 SHA-256 摘要。检查时临时从待核文件本身生成清单，无法验证来源。清点过程不提取行为结局。

[参与者划分](../src/bci_learning/visits/allocation.py)使用原参与者编号、研究组别和会话数，开发组 42 人、保留组 20 人。核对时间顺序后保留 577 次访视。行为分析使用全部 62 人，离线重评分使用 58 人。图 3 只涉及开发组。表 S5 单独报告保留组中符合各项条件者的探索性预测。详见[各分析的输入和输出](results-map.zh-CN.md)。

## 表 S3 筛查的其他研究

下列标识对应表 S3 的六行，资料来源独立于上述 Figshare 队列。各研究资料须按相应发布条款取得。

| 任务 | 发布 DOI | 可用证据 |
| --- | --- | --- |
| 映射扰动 | [10.5061/dryad.9cnp5hr0w](https://doi.org/10.5061/dryad.9cnp5hr0w) | `D7_paired_recovery.csv` 对应 17 对流形内外扰动。短期恢复与跨访视预测的终点不同。 |
| 有协助的运动想象 | [10.1184/R1/32293995.v1](https://doi.org/10.1184/R1/32293995.v1) | `D6_units.csv` 对应 31 名可配对使用者。预测误差对应协助条件下的分类。 |
| 重新校准方案 | [10.5061/dryad.1jwstqk6g](https://doi.org/10.5061/dryad.1jwstqk6g) | 可用 `blocks.csv` 中的方案区块做同期比较，不能据此认定设备实际部署时间。 |
| 临床固定映射 | [10.5061/dryad.n2z34tn5s](https://doi.org/10.5061/dryad.n2z34tn5s) · [10.5061/dryad.x0k6djj1h](https://doi.org/10.5061/dryad.x0k6djj1h) | 仅说明原任务表现。跨日电极对应及前瞻效率判据仍不明确。 |
| 多效应器技能 | [10.5061/dryad.1jwstqk4f](https://doi.org/10.5061/dryad.1jwstqk4f) · [10.5061/dryad.cz8w9gjjk](https://doi.org/10.5061/dryad.cz8w9gjjk) · [10.5061/dryad.sn02v6xbb](https://doi.org/10.5061/dryad.sn02v6xbb) | 连续控制、打字和双手任务的目标及协助方式各异。 |
| 另一份纵向脑电记录 | [10.82901/nemar.nm000305](https://doi.org/10.82901/nemar.nm000305) | 仅核查元数据，没有可对齐的前瞻在线光标控制终点。 |

前三行的[筛查命令](reproduction.zh-CN.md)需要使用有权访问的资料，先整理并对齐中间记录。[输入转换说明](screening.zh-CN.md)列出从扰动研究和 PRIT 原始压缩包、协助任务 MAT 文件（需单独获取固定版本的 Python 读取器）重建统计输入的步骤。中间记录由用户本地保管。后三行说明可比性限制。上述任务均未提供下一次访视预测的确认性验证。

## 使用范围

仓库不含个体原始记录、逐人预测、已拟合的研究模型权重或内部源文件。[MIT 许可](../LICENSE)只覆盖自有软件代码。

作者原创的汇总数据和图表采用 [CC BY 4.0 许可](../data/LICENSE.md)。第三方材料沿用原许可。
