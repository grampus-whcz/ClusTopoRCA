# X16 成本同次运行重测 + 吞吐校验报告（rev1, M11）

日期：2026-11-18
数据源（全部为既有产物，0 次新 LLM 调用）：
- `results/stage_cost_bench.json`（10-22，每数据集 30 条逐阶段计时；单调用 LLM 基准；并发吞吐）
- `results/e2e_circa_combo_qwen3_8b.jsonl`（X8，212 次调用的 llm_runtime_s）
- `results/e2e_llm_select_Bank_qwen3_8b.jsonl`（X9，136 次调用的 llm_runtime_s）
- `results/token_usage_sample.json`（每数据集 8 个 token 采样）
产物：`results/cost_audit.csv`、`rev1_audit/x16_cost_aggregate.csv`、`x16_stage_total_by_dataset.csv`

## 一、核心发现

### F1. "分阶段中位数之和"混算误差实锤（M11 评审要点证实）
- sum-of-medians = **19.79 s**，median-of-sums = **4.19 s**，相差 **15.6 s（4.7 倍）**。
- 原因：causal 阶段（LLM）右偏长尾（个别查询 5 s+，多数 2 s 内），把各阶段中位数相加显著高估单查询时延。
- **论文时延表（表 15）必须改为"逐请求总时延的 mean/median/p95"**，per-dataset 结果：

| dataset | n | mean | median | p95 |
|---|---|---|---|---|
| Bank | 30 | 3.81 | 3.61 | 5.28 |
| Telecom | 30 | 2.65 | 2.66 | 3.28 |
| Market-1 | 30 | 6.22 | 6.61 | 6.93 |
| Market-2 | 30 | 6.29 | 6.82 | 7.26 |

### F2. "0.18 query/s 与均时延矛盾"已消除
- 并发基准 conc=1：0.1822 query/s（单查询墙钟 5.5 s）；conc=4/8：0.219/0.217 query/s。
- 由 stage-total 均值推算的串行吞吐 = 0.211 query/s，与 conc=1 基准**一致**。
- 矛盾的根源就是 F1 的混算：用 19.8 s 的伪均值才对不上 0.18 query/s；用正确的 2.7–6.9 s 中位数则完全自洽。**0.18 query/s 数据本身可保留。**

### F3. Qwen3-14B "单调用 46.2 s"不被数据支持
- 同次单调用基准（n=6，qwen3-14b-8k）：mean **28.47 s**、median **27.36 s**、p95 35.36 s。
- 46.2 s 超出 p95；36.4 s 的"端到端均值"在冻结结果文件中无逐请求时间戳可核对。
- 处置建议：表 15 的 14B 行改为同条件基准值（28.5 s，n=6），或明确标注"46.2 s 为冷启动单发、36.4 s 为热批均值"并补一次同条件重测。**推荐前者（数据已在手）。**

### F4. X8 墙钟吞吐与逐请求耗时可交叉验证（互相印证）
- Bank：50 次调用 / 1329.2 s = 26.6 s/调用（含全部开销）vs 逐请求 llm_runtime mean 26.56 s —— 一致。
- Telecom 20.7 vs 20.69 s；Market-1 16.3 vs 16.10 s；Market-2 16.7 vs 16.51 s —— 全部一致。
- 说明 e2e 计时口径干净，无隐性开销。

### F5. token 口径核对（表 14）
- 输入均值 384.6–449.9（与正文"prompt 385–450 token"**吻合**）。
- 输入+输出合计：Bank 1310 / Telecom 1145 / M1 886 / M2 888，池化均值 **1058 ≈ 1.1K**——"1.1K"作为四数据集均值成立，但必须改为分数据集报告（差异达 424 token，不能合并表述）。
- 单调用基准输出 token：gpt-oss8k 522、qwen3-14b 1113（短输出设置）。

## 二、对论文的修改指令（M11 逐条落实）

1. 表 15 改为逐请求总时延 mean/median/p95（F1 数值直接可用），禁止分阶段中位数相加。
2. 0.18 query/s 保留，脚注说明与逐请求时延的自洽性（F2）。
3. 14B 行用 28.5 s（n=6 同条件基准）替换 46.2 s，删除无法核对的 36.4 s 或注明口径（F3）。
4. 表 14 分数据集报 token，"1.1K"仅作池化均值并标注（F5）。
5. "<1% of all agentic counterparts"限定为 RCA-agent（X10 已证实小模型 agent 不可行，该比较仅对 API 级模型成立）；mABC/FoA 单独报告 2.5%–4.2%。
6. 能耗 0.5/1.9 Wh 标注"单点功率×时长的粗略估计"或删除。
7. 基线 token 无法逐项核对者移入"参考背景"小节并标注非同条件测量。

## 三、口径与局限（须在论文脚注说明）
- stage bench 与单调用基准为 10-22 同批运行（n=30/dataset、n=6），模型 qwen3-8b（e2e 推断）/gpt-oss8k/qwen3-14b-8k；X8/X9 为 11-18 运行（qwen3-8b）。
- GPU warm/cold、重试次数未在旧日志中记录；X8/X9 的 elapsed 与 llm_runtime 互相印证，说明重试开销可忽略。
- 检测阶段成本（异常产物生成）不在本表范围内，按 M11 计划单独给出按日摊销公式。
