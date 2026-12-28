[Original command paths / 原始命令路径](../runtime.md)

# Manuscript figures

[English](../../README.md) · [中文](../../README.zh-CN.md) · [Panel index](../../data/panels/Panel_index.csv) · [Source tables](../../data/aggregates/figures) · [Reproduction guide](../reproduction.md)

The [panel index](../../data/panels/Panel_index.csv) links the 23 numerical panels to their source rows and two schematics to the [original images](../../figures/artwork). Paths in the index start at the repository root. The [figure scripts](../../src/bci_learning/visualization/by_figure) share the [R functions](../../src/bci_learning/visualization/lib). See the [PNG previews](../../figures) and the [PDF and SVG files](../../figures).

Run from the repository root with R, Cairo and the png package installed.

```sh
python plot.py
python plot.py Fig2 --out ../replay
```

The first command renders and verifies all six figures under `build/figures`. The second redraws only Figure 2. To call R directly, run `Rscript --vanilla paper_figures/render.R`. The [figure guide](../results-map.md) links every figure to the corresponding analysis.

[面板索引](../../data/panels/Panel_index.csv)按仓库根目录记录 23 个数值面板及两张示意图的来源。在根目录运行第一条命令重绘并核验六幅图，第二条命令单独重绘图 2。详见[图表与分析](../results-map.zh-CN.md)。
