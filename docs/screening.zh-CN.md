[Original command paths / 原始命令路径](runtime.md)

# 复算补充表 S3 的三项比较

[English](screening.md) · [来源与许可](data-availability.zh-CN.md) · [分析步骤](reproduction.zh-CN.md)

按各自的使用条款获取三个原始发行版本。源文件和所有中间 CSV 都应放在仓库之外的私有目录中。核对结果只需使用汇总后的 `screening.json`。三项任务的结局不同，分别报告。

```bash
python -m bci_learning.screening_inputs --d6 ../d6_trials.csv --d7 ../avatarRT_subject_data.zip --d9 ../PRIT_paper_data.tar.gz --out ../aligned
python -m bci_learning screening --input ../aligned --out ../screening-results --check
```

第一条命令也可单独指定一个来源，已生成的文件不会被覆盖。第二条命令需要三份输入，核对汇总值与报告是否一致。程序使用种子 20261209，重采样 2,000 次，计算百分位区间。替换本地参与者代号时需保留原排序，以复现固定种子的抽样。

## D6 · 协助条件下的运动想象

先生成上方命令读取的 `d6_trials.csv`。解压[第 1 版数据](https://doi.org/10.1184/R1/32293995.v1)中的三个组别，让 `D6_ROOT` 直接包含 `BCI2000Control`、`JointLearning` 和 `TactileControl` 目录，保留每人的子目录及原文件名。

### 用 Python 从 MAT 文件导出

另行下载 [prfmodel 的固定版 _matlab.py](https://raw.githubusercontent.com/popylar-org/prfmodel/bac36c494e3c83e6c985c8240b6a128a49e4ea90/src/prfmodel/examples/_matlab.py)，按原字节保存至仓库外的 `../_matlab.py`。该辅助文件采用 Apache-2.0，未随本仓库分发。Python 入口运行前会核对它的 SHA-256，仅加载摘要为 `517308ccdbec62201eb72ff49b0eb77e64502ae9d52c7b6602aabae1930133bd` 的代码。所需 Python 依赖已列入 `requirements.txt`。

```bash
python -m bci_learning.screening_mat --raw ../D6_ROOT --reader ../_matlab.py --out ../d6_trials.csv
```

该命令从 HDF5 MAT 文件的 `runData/meta` 和 MCOS 表中读取训练元数据与逐试次字段。核验覆盖 1,236 个 run，共 61,778 条试次，其中 52,286 条有准确率。缺少 `online_acc` 时保留试次，准确率留空。仅在本地私有工作目录中写入新的 CSV。若已有符合字段要求的导出表，可跳过这一步。

### 可选 MATLAB 示例（未实测）

下面的示例从三个组别目录所在位置运行。

```matlab
groups = ["BCI2000Control","JointLearning","TactileControl"];
rows = {};
for cohort = groups
    files = dir(fullfile(cohort,"S*","*_sess*_run*.mat"));
    for f = files'
        m = regexp(f.name,'^(S\d+)_sess(\d+)_run(\d+(?:UD)?)\.mat$','tokens','once');
        assert(~isempty(m))
        a = load(fullfile(f.folder,f.name),'runData');
        t = a.runData.trialInfo;
        meta = a.runData.meta;
        n = height(t);
        accuracy = nan(n,1);
        if ismember('online_acc',t.Properties.VariableNames)
            accuracy = double(t.online_acc(:));
        end
        col = @(x) repmat(string(x),n,1);
        rows{end+1} = table(col(cohort+":"+string(m{1})),col(cohort), ...
            col(meta.group),col(m{2}),col(m{3}),(0:n-1)',col(meta.task_type), ...
            double(t.target_label(:)),accuracy, ...
            'VariableNames',{'participant','source_cohort','source_group', ...
            'session','run','trial_ordinal0','task_type','target_label','online_acc'});
    end
end
writetable(vertcat(rows{:}),'d6_trials.csv')
```

参与者键由队列和原代号组成。保留 run 后缀，每个 run 内的行号从 0 开始。排除筛查记录和独立的 EEGNet 组。组别与任务取自元数据。内嵌组别与来源不符的记录，包括后期未明确的训练条件，均不参加比较。左右任务包括 `1D` 中已知目标编码属于 {0, 1} 的 run，以及 `BCI2000_LR` 中编码属于 {1, 2} 的 run。按人、按次汇总逐试次 `online_acc` 的非缺失均值。三个组共同的两次训练是第 1 次与第 2 次。每个人两次训练的已知目标编码集合需一致。

`D6_units.csv` 包含 31 人的配对记录。分别用本人首次准确率、同组其他人首次准确率的均值预测第二次准确率。按人重采样，计算同组预测减去个人预测的均方误差差值。结局是有协助时分类窗口的准确率，数据没有提供可比的协助撤除测试。

## D7 · 映射扰动

使用[原 ZIP](https://doi.org/10.5061/dryad.9cnp5hr0w) 内的会话登记表及行为试次记录，排除模拟记录与首次会话。每个 run 内试次键须唯一，TR 边界从 1 起算，包含首尾。逐个扰动 run 计算连续指标 `brain_control` 的已知均值。逐项核对实测条件与登记的会话。18 人中有 1 人的条件冲突，未进入配对比较。

`D7_paired_recovery.csv` 包含 17 对记录。先按条件计算末次 run 减首次 run，再用流形内恢复减去流形外恢复。差值以百分点表示。按人重采样，并枚举全部 131,072 种配对符号组合。Holm 校正仅涉及一个可估计的比较。该指标描述短期恢复。

## D9 · 重新校准协议

使用 [PRIT 原包](https://doi.org/10.5061/dryad.1jwstqk6g) 内 Fitts 任务区块的状态列。状态从 0 或 1 进入 2 记为命中，进入 3 记为失败。去掉开头孤立的结束状态、重复的结束状态和未结束的尝试。解码器仅索引文件名，不加载模型参数。

`blocks.csv` 包含按顺序排列的 11 天、97 个区块。后 6 天属于实验协议。第一个实验日只有两种条件，用于准备。后续各轮包含同期旧解码器、PRIT 和 FA。保留第 3 个实验日跳号的区块。每个实验条件都须按原时序唯一匹配一个解码器文件。初始映射取自准备日第 3 区块，更新条件沿用原协议的前序来源区块及跨日承接规则。

按同一条件计算日内相邻两轮的命中率变化，再减去同期旧解码器的相邻变化。先求日均值，再以 5 天为单位重采样。每种更新方法有 14 次转换。该结果只代表一个病例的实验条件比较。实际部署时刻及更新的因果收益仍未核实。
