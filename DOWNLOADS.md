# Downloads

[English](README.md) · [中文](README.zh-CN.md) · [Methods](docs/methods.md) · [Figures and analyses](docs/results-map.md) · [Reproduction guide](docs/reproduction.md) · [Data sources](docs/data-availability.md) · **Downloads**

## [v0.1.0](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.0)

[Complete ZIP](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/download/v0.1.0/bci-learning-open-data-companion-v0.1.0.zip) · [SHA-256](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/download/v0.1.0/SHA256SUMS.txt) · [Data terms](data/LICENSE.md)

Source files · [BCI-Source-Data.zip](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/download/v0.1.0/BCI-Source-Data.zip)

Extract the named ZIP and run `python -B run.py verify` from its root. SHA256SUMS.txt covers the uploaded files, excluding itself. GitHub also generates separate source archives.

解压本版完整 ZIP，在根目录运行 `python -B run.py verify`。摘要清单覆盖上传附件，不含自身。GitHub 自动生成的源码包单独提供。

## Files and resources

| Download | Contents |
| --- | --- |
| [v0.1.0](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.0) | Release notes and checksums · 发布说明与校验值 |
| [Source code](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/archive/refs/tags/v0.1.0.zip) | Python analyses including [Table S5](docs/reproduction.md#table-s5), R scripts, tests, aggregate tables and figures · 含[表 S5](docs/reproduction.zh-CN.md#table-s5)的 Python 分析、R 绘图、测试、汇总表和图件 |
| [BCI-Source-Data.zip](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/download/v0.1.0/BCI-Source-Data.zip) | Six figures in PNG, PDF and SVG, eight plot tables and six simulation summaries, two illustrations and a panel index · 六幅论文图的三种格式、八份绘图表和六份模拟汇总表、两张示意图及面板索引 |

To check the source archive, extract the source archive and run `python run.py verify` from its root. [MANIFEST.csv](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/blob/v0.1.0/MANIFEST.csv) covers every source file except itself. For the Source Data archive, use the SHA-256 digest in the [release notes](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.0) and the enclosed SHA256SUMS.txt.

核对源码包时，请先解压，在根目录运行 `python run.py verify`。[文件清单](MANIFEST.csv)覆盖清单自身以外的全部源文件。图源压缩包的完整校验值见[发布说明](https://github.com/HZNU-DoC-Lab/bci-learning-open-data-companion/releases/tag/v0.1.0)，包内每个文件的校验值见 SHA256SUMS.txt。

[Reproduction](docs/reproduction.md) covers recording checks, the three [Table S3 comparisons](docs/screening.md), [exploratory forecasts and checks for Table S5](docs/reproduction.md#table-s5), simulation ledgers and figure rendering. See the [validation report](docs/validation.md) for tested inputs and numerical tolerances.

[复现指南](docs/reproduction.zh-CN.md)介绍会话检查、[表 S3 三项比较](docs/screening.zh-CN.md)、[表 S5 探索性预测与核对](docs/reproduction.zh-CN.md#table-s5)、模拟统计和绘图。[核验报告](docs/validation.zh-CN.md)列出了实测范围与数值容差。

The [data guide](docs/data-availability.md) explains how to obtain the original EEG recordings. [数据获取说明](docs/data-availability.zh-CN.md)列出了原始脑电记录的来源及使用条件。

[Code license](LICENSE) · [Aggregate data and figures](data/LICENSE.md)
