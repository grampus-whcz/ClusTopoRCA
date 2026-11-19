# ClusTopoRCA 服务器工程与实验说明

> 本文件描述 `/root/shared-nvme/work/agent/OpenRCA` 下的工程结构、全部实验脚本、完整运行命令、结果文件与论文表格的对应关系，以及各项实验的完成情况。
> 最后更新：2026-11-18

---

## 1. 环境与硬件

| 项 | 值 |
|---|---|
| 代码根目录 | `/root/shared-nvme/work/agent/OpenRCA` |
| 数据集根目录 | `/root/shared-nvme/data_set/OpenRCA`（73 GB，含 `Bank/ Market/ Telecom/` 及对应 zip） |
| Python 环境（实验） | `/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python` |
| Python 环境（RCA-agent 基线） | `/root/shared-nvme/.conda/envs/faiss-env/bin/python`（py3.10） |
| LaTeX | `/root/shared-nvme/.conda/envs/texlive/bin/tectonic` |
| CPU / 内存 | AMD EPYC 7402（96 vCPU）/ 503 GB |
| GPU | NVIDIA GeForce RTX 4090（24 GB） |
| 本地模型服务 | Ollama `http://127.0.0.1:11434/v1`，`OLLAMA_CONTEXT_LENGTH=8192` |
| 本地模型 | `qwen3-8b-8k`（5.2 GB）、`qwen3-14b-8k`（9.3 GB）、`gpt-oss8k`（13 GB） |
| API 模型 | GLM-5.3-Flash（配置见 `rca/api_config.yaml`） |

`openrca_data.py` 通过环境变量 `OPENRCA_DATA` 定位数据，缺省即上表路径。

---

## 2. 目录结构

```
OpenRCA/
├── baselines/                 # ★ 全部实验代码与结果
│   ├── *.py                   # 数据处理、打分器、流水线、基线、统计（见 §3）
│   ├── *.sh                   # 批量运行驱动（见 §6）
│   ├── core/                  # MicroCause / CIRCA 参考实现
│   ├── mabc/  foa/            # mABC、Flow-of-Action 复现代码
│   ├── results/               # 全部结果（jsonl + csv，见 §7）
│   │   ├── score_cache/       # 每查询打分缓存（gt / ws / pcsd 三套）
│   │   └── ...
│   └── logs/                  # 224 个运行日志（含每查询逐条输出）
├── dataset/                   # 原始数据集软链/占位（实际数据在 data_set/OpenRCA）
├── experiments/               # RCA-agent 原始实验记录（各模型 × 各配置）
├── rca/                       # RCA-agent 基线代码与 api_config.yaml
├── camel/  chatdev/  main/    # 上游框架代码（RCA-agent 依赖）
├── tex/                       # 论文源码、图、bib、编译产物（英文 + 中文）
└── EXPERIMENTS.md             # 本文件
```

---

## 3. 核心模块（`baselines/*.py`）

### 3.1 数据与缓存

| 脚本 | 作用 |
|---|---|
| `openrca_data.py` | 数据集适配层：`record.csv`/`query.csv` 解析、时间窗解析、KPI 宽表构建、候选实体清单、SLI 选择、`detect_inject_time`（稳健 z≥3 检测告警时刻） |
| `build_score_cache.py` | 构建每查询、每实体的基础打分缓存（`cand_rows`：time/topo/count 三个维度），输出 `results/score_cache/{ds}.jsonl` |
| `build_cache_pc_slidet.py` | **论文口径**的因果维缓存：PC 学因果图 + RHT，锚点用 SLI 检测时刻，输出 `results/score_cache/{ds}_pcsd.jsonl` |
| `rebuild_cache_ws.py` | 以窗口起点为锚点的旧缓存（`{ds}_ws.jsonl`），仅作对照 |
| `compare_anchor_cache.py` | 比较 gt / pcsd 两套缓存的组件排序差异 |
| `build_causal_sidecar.py` / `regen_causal_reports.py` / `recover_causal_rerun.py` | 因果维重跑与修复（历史产物，主表不再依赖） |

### 3.2 打分器与流水线

| 脚本 | 作用 |
|---|---|
| `offline_scorer.py` | 拓扑打分器的离线复现：DBSCAN 聚类、四维打分、融合、规则原因映射（`predict_reason`）、候选清单映射 |
| `run_route_ab.py` | 轻量异常流重放（`load_relaxed`：Market 取 top-3 组、freq≥2），供流水线使用 |
| `e2e_pipeline_test.py` | **主实验脚本**：阶段 1–3 离线完成 → 组装提示 → 单次 LLM 调用 → 7 任务打分，输出 `e2e_{tag}.jsonl` |
| `e2e_routing.py` | 同上，但支持 `--detector {learned,rule}`，用于检测器路由实验 |
| `rq3_ablation.py` | **RQ3 消融**：`--variants full,wo_clu,wo_topo`，与主流程同提示，输出 `rq3v2_Bank_{tag}.jsonl` |
| `verify_smoke.py` / `verify_smoke_plus.py` | 候选验证式变体（top-3 / top-5 让模型复核），历史探索，未进主表 |
| `route_a_smoke.py` / `route_a_element_decomp.py` | route-a 阶段实验与逐要素分解（旧版） |

### 3.3 基线

| 脚本 | 作用 |
|---|---|
| `run_baseline.py` | MicroCause / CIRCA：`--method {microcause,circa} --inject-mode {gt,detect}`，输出 `results/{method}_{ds}.jsonl` |
| `run_detector_swap.py` | 检测器替换实验：学习型 OmniTransfer ↔ 规则检测器（逐属性对 30 分钟基线做 z≥5） |
| `summarize.py` | 基线 jsonl → hit@1/3/5、MRR 汇总 |
| `top1_vs_top1.py` | 单答案协议下 ClusTopoRCA 与 RCA-agent 的公平对比 |

> RCA-agent 本身在 `/root/shared-nvme/work/agent/RCA-agent/RCA-agent`，其论文口径的逐查询结果在 `experiments_original/{Bank,Telecom,Market}/<model>/*_global_summary.csv` 与 `*_task_summary.csv`；`test/result/` 下是另一批（部分/重跑）结果，**不可混用**。

### 3.4 统计与敏感性

| 脚本 | 作用 |
|---|---|
| `significance.py` | 组件定位的 bootstrap 95% CI 与 McNemar 检验 → `significance_*.csv` |
| `sweep_scorer_params.py` | eps / 窗口长度 / min_samples / 异常间隔统计（离线打分器，无 LLM） |
| `sweep_w_pcsd.py` | 融合权重 $W_{causal}$ 扫描（pcsd 缓存回放） |
| `run_indegree_ablation.py` | 入度方向假设验证 |
| `run_eps_adaptive.py` | 自适应 eps（k-距离拐点）对照 |
| `run_offline_variants.py` | 无 LLM 变体 / RHT 融合变体的离线生成 |
| `score_wo_llm_seven_tasks.py` | 无 LLM 变体按官方 7 任务口径打分 |
| `extract_clustoporca_component.py` / `extract_clustoporca_elements.py` | 从日志抽取组件/要素精度（早期日志口径） |

---

## 4. 数据与缓存构建（复现第一步）

```bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python

# (a) 基础打分缓存（time/topo/count 三维）
$PY build_score_cache.py --dataset Bank        # → results/score_cache/Bank.jsonl

# (b) 论文口径因果维缓存（PC + RHT，SLI 检测锚点）
$PY build_cache_pc_slidet.py --dataset Bank    # → results/score_cache/Bank_pcsd.jsonl
$PY build_cache_pc_slidet.py --dataset Telecom
$PY build_cache_pc_slidet.py --dataset Market-1
$PY build_cache_pc_slidet.py --dataset Market-2
```

缓存行数已核对：`Bank_pcsd` 136、`Telecom_pcsd` 51、`Market-1_pcsd` 70、`Market-2_pcsd` 78，与查询数一致。

---

## 5. 各研究问题的完整运行命令（全参数）

> 统一约定：`PY` 同上；本地模型走 `http://127.0.0.1:11434/v1`、`--api-key ollama`；GLM 用配置文件缺省值（不传 `--model/--api-base/--api-key`）。

### RQ1 / RQ2 主实验（4 骨干 × 4 数据集）

```bash
# Qwen3-8B
$PY e2e_pipeline_test.py --dataset Bank     --cache pcsd --w-causal 1.0 --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Bank_pcsd_qwen3_8b
$PY e2e_pipeline_test.py --dataset Telecom  --cache pcsd --w-causal 1.0 --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Telecom_pcsd_qwen3_8b
$PY e2e_pipeline_test.py --dataset Market-1 --cache pcsd --w-causal 1.0 --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Market-1_pcsd_qwen3_8b
$PY e2e_pipeline_test.py --dataset Market-2 --cache pcsd --w-causal 1.0 --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Market-2_pcsd_qwen3_8b

# Qwen3-14B
$PY e2e_pipeline_test.py --dataset Bank     --cache pcsd --w-causal 1.0 --model qwen3-14b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Bank_pcsd_qwen3
# … Telecom / Market-1 / Market-2 同理，tag 分别为 Telecom_pcsd_qwen3 等

# GPT-OSS-20B
$PY e2e_pipeline_test.py --dataset Bank     --cache pcsd --w-causal 1.0 --model gpt-oss8k    --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Bank_pcsd_gpt
# … 其余同理，tag 为 {ds}_pcsd_gpt

# GLM-5.3-Flash（API，读 rca/api_config.yaml）
$PY e2e_pipeline_test.py --dataset Bank     --cache pcsd --w-causal 1.0 --tag Bank_pcsd_w10
$PY e2e_pipeline_test.py --dataset Telecom  --cache pcsd --w-causal 1.0 --tag Telecom_pcsd_glm53_w10
$PY e2e_pipeline_test.py --dataset Market-1 --cache pcsd --w-causal 1.0 --tag Market-1_pcsd_w10
$PY e2e_pipeline_test.py --dataset Market-2 --cache pcsd --w-causal 1.0 --tag Market-2_pcsd_w10
```

输出：`results/e2e_{tag}.jsonl`，每行含 `gt / component / anchored_time / llm{reason,propagation,confidence} / hits / score`。

### RQ3 消融（4 骨干 × 3 变体，Bank）

```bash
# full + w/o clustering
$PY rq3_ablation.py --dataset Bank --variants full,wo_clu --tag qwen8b \
    --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
$PY rq3_ablation.py --dataset Bank --variants full,wo_clu --tag qwen \
    --model qwen3-14b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
$PY rq3_ablation.py --dataset Bank --variants full,wo_clu --tag oss \
    --model gpt-oss8k   --api-base http://127.0.0.1:11434/v1 --api-key ollama
$PY rq3_ablation.py --dataset Bank --variants full,wo_clu --tag glm53      # GLM（配置文件缺省）

# w/o topo（无打分器，模型自选组件）
$PY rq3_ablation.py --dataset Bank --variants wo_topo --tag topo_qwen8b --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama
$PY rq3_ablation.py --dataset Bank --variants wo_topo --tag topo_qwen   --model qwen3-14b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
$PY rq3_ablation.py --dataset Bank --variants wo_topo --tag topo_oss    --model gpt-oss8k   --api-base http://127.0.0.1:11434/v1 --api-key ollama
$PY rq3_ablation.py --dataset Bank --variants wo_topo --tag topo_glm53     # GLM
```

输出：`results/rq3v2_Bank_{tag}.jsonl`（full/wo_clu，每查询 2 行）、`results/rq3v2_Bank_topo_{tag}.jsonl`（wo_topo）。

### RQ4 超参数与检测器

```bash
# 聚类参数 / 窗口长度 / 间隔统计（离线，无 LLM；--datasets 缺省即四个数据集）
$PY sweep_scorer_params.py --datasets Bank Telecom Market-1 Market-2
# → results/eps_sweep.csv, results/num_sweep.csv, results/anomaly_gap_stats.csv

# 融合权重 W_causal
$PY sweep_w_pcsd.py                        # → 控制台 + results/（pcsd 口径）

# 入度方向（无参数，脚本内固定四数据集）
$PY run_indegree_ablation.py               # → results/indegree_assumption.csv

# 检测器替换（组件级）
$PY run_detector_swap.py                   # → detector_swap.csv

# 检测器路由（端到端，Market 两云床 × 4 骨干）
$PY e2e_routing.py --dataset Market-1 --detector rule --cache pcsd --w-causal 1.0 --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Market-1_rule_8b
$PY e2e_routing.py --dataset Market-2 --detector rule --cache pcsd --w-causal 1.0 --model qwen3-8b-8k  --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Market-2_rule_8b
$PY e2e_routing.py --dataset Market-1 --detector rule --cache pcsd --w-causal 1.0 --model qwen3-14b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Market-1_rule_14b
$PY e2e_routing.py --dataset Market-1 --detector rule --cache pcsd --w-causal 1.0 --model gpt-oss8k   --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Market-1_rule_20b
$PY e2e_routing.py --dataset Market-1 --detector rule --cache pcsd --w-causal 1.0 --tag Market-1_rule_glm     # GLM
# Market-2 同理（tag 后缀 _rule_14b / _rule_20b / _rule_glm）
```

### RQ5 无 LLM 对照与逐要素分解

```bash
# 无 LLM 变体（规则原因映射）
$PY run_offline_variants.py --variant wo_llm --dataset Bank --replay-cache --summary
$PY score_wo_llm_seven_tasks.py            # → wo_llm_seven_task_scores.csv

# 逐要素精度直接由 e2e_*.jsonl 的 hits 字段按任务类型统计（脚本见 §9 校验说明）
```

### RQ6 基线与显著性

```bash
# 经典基线（论文仅使用 detect 模式；gt 模式已从论文移除）
for ds in Bank Telecom Market-1 Market-2; do
  $PY run_baseline.py --method circa      --dataset $ds --inject-mode detect --pre-minutes 30 --post-minutes 10 --max-entities 20 --out results/circa_detect_${ds}.jsonl
  $PY run_baseline.py --method microcause --dataset $ds --inject-mode detect --pre-minutes 30 --post-minutes 10 --max-entities 20 --tau-max 10 --seed 0 --out results/microcause_${ds}.jsonl
done
$PY summarize.py results/circa_detect_Bank.jsonl   # 汇总 → FINAL_baselines_component_accuracy.csv

# 显著性（bootstrap CI + McNemar；脚本内固定四数据集，无参数）
$PY significance.py

# ClusTopoRCA vs RCA-agent 的单答案公平对比（无参数）
$PY top1_vs_top1.py
```

### 成本与耗时（Discussion）

```bash
# 三面板成本图（数据取自 tab:stage_cost 的实测值）
$PY /root/shared-nvme/work/agent/OpenRCA/tex/make_stage_cost.py
```

---

## 6. 批量驱动脚本（`baselines/*.sh`）

| 脚本 | 用途 |
|---|---|
| `run_all.sh` | MicroCause + CIRCA 全数据集批量跑 |
| `run_e2e_local.sh` | 本地模型 e2e 批量（早期） |
| `run_qwen8b.sh` | Qwen3-8B：4 数据集 e2e → RQ3 full/wo_clu → RQ3 wo_topo（含断点续跑） |
| `run_qwen14b.sh` | Qwen3-14B：同上，并在开始前把旧结果备份到 `results/thinkon_backup/` |
| `run_rule.sh` | 检测器路由：Market-1/2 × 4 骨干（rule 检测器） |
| `run_rq3v2.sh` / `run_rq3_qwen.sh` / `run_rq3_fix2.sh` / `run_rq3topo.sh` | RQ3 各轮排队驱动（历史） |
| `run_rq3v2_glm_delayed.sh` | GLM 配额重置后延时启动 RQ3 补跑 |
| `run_causal_rerun_all.sh` / `watchdog_causal_rerun.sh` | 因果维重跑的批量与看门狗（历史） |

所有驱动均为 `setsid nohup ... &` 后台方式，日志写入 `logs/`。

---

## 7. 结果文件 ↔ 论文表格

| 论文表格 | 结果文件 |
|---|---|
| 表 3 主结果（4 骨干 × 3 数据集） | `e2e_{Bank,Telecom,Market-1,Market-2}_pcsd_{qwen3_8b,qwen3,gpt,w10}.jsonl`、`e2e_Telecom_pcsd_glm53_w10.jsonl` |
| 表 4 难度分解（Bank） | 同表 3 的 Bank 四个文件，按 `task_index` 分组 |
| 表 5 消融（4 骨干 × 3 变体） | `rq3v2_Bank_{qwen8b,qwen,oss,glm53}.jsonl` + `rq3v2_Bank_topo_{qwen8b,qwen,oss,glm53}.jsonl` |
| 表 6 `min_samples` | `results/…`（`sweep_scorer_params.py` 输出） |
| 表 7 eps 扫描 | `results/eps_sweep.csv` |
| 表 8 窗口长度 | `results/num_sweep.csv` |
| 表 9 间隔分布 | `results/anomaly_gap_stats.csv` |
| 表 10 无 LLM 对照 | 当前口径：`e2e_*` 的组件/时刻 + `offline_scorer.predict_reason` 重算（见 §9）；历史文件 `wo_llm_*.jsonl` + `wo_llm_seven_task_scores.csv` 为旧缓存口径 |
| 表 11 逐要素精度 | `e2e_*` 的 `hits.{component,time,reason}` 按 `verify_smoke.NEED` 限定分母 |
| 表 12 检测器路由 | `e2e_Market-{1,2}_rule_{8b,14b,20b,glm}.jsonl` |
| 表 13 基线定位 | `results/FINAL_baselines_component_accuracy.csv`（由 `summarize.py` 汇总） |
| 表 14 token 消耗 | 实测（每查询 prompt/completion token，见 `e2e_*` 与日志） |
| 表 15 阶段时延 | 实测（`tab:stage_cost`），绘图脚本 `tex/make_stage_cost.py` |
| 表 16 相关工作对照 | 定性，无数据文件 |
| RCA-agent 各行 | `/root/shared-nvme/work/agent/RCA-agent/RCA-agent/experiments_original/{Bank,Telecom,Market}/<model>/*_global_summary.csv` |

---

## 8. 实验完成情况

### 8.1 主实验（RQ1/RQ2）

| 数据集 | 查询数 | Qwen3-8B | Qwen3-14B | GPT-OSS-20B | GLM-5.3-Flash |
|---|---|---|---|---|---|
| Bank | 136 | ✅ 136 | ✅ 136 | ✅ 136 | ✅ 136 |
| Telecom | 51 | ✅ 51 | ✅ 51 | ✅ 51 | ✅ 51 |
| Market-1 | 70 | ✅ 70 | ✅ 70 | ✅ 70 | ✅ 70 |
| Market-2 | 78 | ✅ 78 | ✅ 78 | ✅ 78 | ✅ 78 |

### 8.2 消融（RQ3，Bank）

| 变体 | Qwen3-8B | Qwen3-14B | GPT-OSS-20B | GLM-5.3-Flash |
|---|---|---|---|---|
| full | ✅ | ✅ | ✅ | ✅ |
| w/o clustering | ✅ | ✅ | ✅ | ✅ |
| w/o topo | ✅ 136 | ✅ 136 | ✅ 136 | ✅ 136 |

### 8.3 检测器路由（RQ4，Market）

| 云床 | Qwen3-8B | Qwen3-14B | GPT-OSS-20B | GLM-5.3-Flash |
|---|---|---|---|---|
| Market-1 | ✅ 70 | ✅ 70 | ✅ 70 | ✅ 70 |
| Market-2 | ✅ 78 | ✅ 78 | ✅ 78 | ✅ 78 |

### 8.4 基线与统计

| 项 | 状态 |
|---|---|
| CIRCA（detect 模式，4 数据集） | ✅ `circa_detect_*.jsonl` |
| MicroCause（4 数据集） | ✅ `microcause_*.jsonl` |
| mABC / Flow-of-Action（GLM-4.5 骨干） | ✅ `results/FINAL_baselines_component_accuracy.csv` |
| McNemar + bootstrap CI | ✅ `significance_mcnemar.csv`、`significance_ci.csv` |
| 超参扫描（eps/窗口/间隔/入度/权重） | ✅ 对应 csv 齐全 |

### 8.5 论文

| 产物 | 文件 | 状态 |
|---|---|---|
| 英文版 | `tex/sn-article.tex` → `tex/sn-article.pdf` | ✅ 57 页，0 未定义引用 |
| 中文版 | `tex/sn-article-zh.tex` + `tex/zh-bibliography.tex` → `tex/sn-article-zh.pdf` | ✅ 41 页，0 未定义引用 |

---

## 9. 数据一致性与注意事项

1. **无 LLM 对照的正确口径。** 仓库中 `results/wo_llm_{ds}.jsonl` 由 2026-08-15 的旧缓存生成（组件与当前主表不同），对应 `wo_llm_seven_task_scores.csv` 给出 Bank 14.71 / Telecom 27.45 等。论文表 10 采用的是**当前 pcsd 组件 + 规则原因**重算的结果（Bank 27.21 / Telecom 29.41 / Market-1 5.71 / Market-2 8.97），可用如下方式复现：取任一 `e2e_*_pcsd_*.jsonl` 的 `component` 与 `anchored_time`，用 `offline_scorer.predict_reason` 由该实体的异常属性得到原因，再按 `verify_smoke.NEED` 打分。**不要**混用旧 jsonl。
2. **RCA-agent 结果有两套目录。** 论文数字来自 `experiments_original/`（`*_global_summary.csv` 的 `total_correct_rate_percent`），与 `test/result/*.csv`（部分重跑）不是同一批，后者不可用于论文表。
3. **CIRCA 只保留 detect 模式。** `--inject-mode gt` 的产物（`circa_{ds}.jsonl`、`*_gtunion.jsonl.bak`）是早期"给定标注时刻"的对照，因不公平已从论文中删除，仅作留档。
4. **Qwen3 的 thinking 未被真正关闭。** `e2e_pipeline_test.py` 中对本地 Qwen3 传了 `extra_body={"think": False}`，但 Ollama 的 OpenAI 兼容端点会忽略该字段（实测 token 数与开启时一致）。因此 Qwen3 的时延包含推理链开销；论文中已如实说明，不声称关闭。
5. **GLM 配额与 key。** GLM-5.3-Flash 走 `rca/api_config.yaml`；曾出现 429（配额）与 401（key 失效），`run_rq3v2_glm_delayed.sh` 为配额重置后的延时补跑脚本。
6. **RQ3 命名陷阱。** `rq3_ablation.py --tag X` 生成 `rq3v2_Bank_X.jsonl`；`wo_topo` 变体务必用**不同 tag**（如 `topo_X`），否则会覆盖 full/wo_clu 的结果（历史上发生过一次）。
7. **温度与确定性。** 所有 LLM 调用 `temperature=0`，但本地模型与 API 均非严格确定性，同配置不同批次的总分可相差 1–3 分；论文表 5 的 Full 行与表 3 的差异即来源于此（已在表注说明）。

---

## 10. 端到端复现顺序

```bash
cd /root/shared-nvme/work/agent/OpenRCA/baselines
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python

# 1) 缓存
for ds in Bank Telecom Market-1 Market-2; do
  $PY build_score_cache.py --dataset $ds
  $PY build_cache_pc_slidet.py --dataset $ds
done

# 2) 主实验（以 Qwen3-8B 为例）
for ds in Bank Telecom Market-1 Market-2; do
  $PY e2e_pipeline_test.py --dataset $ds --cache pcsd --w-causal 1.0 \
      --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama \
      --tag ${ds}_pcsd_qwen3_8b
done

# 3) 消融
$PY rq3_ablation.py --dataset Bank --variants full,wo_clu --tag qwen8b \
    --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
$PY rq3_ablation.py --dataset Bank --variants wo_topo --tag topo_qwen8b \
    --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama

# 4) 路由
for ds in Market-1 Market-2; do
  $PY e2e_routing.py --dataset $ds --detector rule --cache pcsd --w-causal 1.0 \
      --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama \
      --tag ${ds}_rule_8b
done

# 5) 基线与统计
for ds in Bank Telecom Market-1 Market-2; do
  $PY run_baseline.py --method circa --dataset $ds --inject-mode detect --out results/circa_detect_${ds}.jsonl
done
$PY significance.py

# 6) 论文
cd ../tex
/root/shared-nvme/.conda/envs/texlive/bin/tectonic -X compile sn-article.tex
/root/shared-nvme/.conda/envs/texlive/bin/tectonic -X compile sn-article-zh.tex
```


---

## 11. Major Revision 修订实验台账（2026-11-17 评审，2026-11-18 执行）

评审原文：`reviews/review_2026-11-17/peer_review_zh.md`。修订计划：`reviews/review_2026-11-17/revision_plan_by_item_2026-11-18.md`。
全部审计产物在 `baselines/results/rev1_audit/`（脚本 `*_rev1.py` / `x*_audit_rev1.py` + 数据 csv + 报告 md），可直接复跑；LLM 相关复跑需 Ollama 服务（`http://127.0.0.1:11434/v1`）。

| 编号 | 内容 | 关键结论 | 主要产物 |
|---|---|---|---|
| X1 | 主表整数复现 + 样本丢失审计 | 主表全部可复现；表 5 存在静默丢样本 | `audit_report.md`、`manifest.json` |
| X2 | $W_{causal}$=1.0 测试集扫描核查 | 调参排除表述为假，但 LOSO 每折均选 1.0、留出不变，主张可保留需改写 | `w_causal_loso.csv`、`tuning_split_check.*` |
| X3 | 检测器污染受控实验（±8σ 注入） | GT 最终召回随污染单调崩塌（Bank .897→.632、Telecom .686→.431），Market 失败机制获受控证据 | `x3_contamination_*` |
| X4 | 打分器算法契约审计 | 335/335 确定性；265/335 多簇；正文"分差 0.05 改序"与实现不符（纯 argmax），须更正 | `x4_contract_*`、`x4_contract_toys/` |
| X5 | 图方向/退化/扰动全量变体（orig/flip/bidir/randdir×10/drop_topo/perturb±30%×10，335 查询，纯离线） | in≡out 比例：Telecom 100%、Market 83–84%、Bank 44%（退化披露成立）；方向随机化不改变任何数据集命中（恒等操作于 Telecom）；drop_topo 仅 Bank −1.5pp、Market-2 −1.3pp；±30% 边扰动 Bank ≤1.3pp、其余数据集不变 | `x5_topology_summary.md`、`results/rev1_audit/topo_variants.csv`、`topo_degeneracy_summary.csv` |
| X6 | 窗口语义与 SLI 回退审计 | 论文"4–5 分钟窗"与实现不符（窗前 30 + 窗后 10 分钟回顾式）；SLI 回退率 M1 41% / M2 27% | `x6_pcrht_summary.md`、`pcrht_query_stats_*.csv` |
| X7 | 干净消融（同组件集） | Bank 因果主导（p<0.001）；Telecom heuristic-only > full 须如实写；causal_only≈full | `x7_clean_ablation*` |
| X8 | CIRCA + 同锚点 + 同 LLM 组合基线（212 次调用） | Bank 打平、Telecom Full 胜、Market CIRCA 组件命中反超 | `x8_circa_combo_*`、`e2e_circa_combo_qwen3_8b.jsonl` |
| X9 | LLM-selected 固定候选基线（Bank 136 次） | 组件命中 37→59（p≈0.041），打分器 top-1 是弱环 | `x9_llm_select_*`、`e2e_llm_select_Bank_qwen3_8b.jsonl` |
| X10 | 共同骨干 RCA-agent（Qwen3-14B） | **已按作者指示终止**：本地小模型生成代码不可靠（F2 失败类别），2 条完成均 0 分；转化为"agent 式方法依赖大 API 模型"的部署论据 | `x10_shared_backbone_report.md` |
| X11 | 离线统计增强（exact McNemar + Holm + 非劣效） | M7 | 0（复用 X7/X8/X9 逐查询） | 统计 |
| X12 | 同证据分类基线 + 混淆矩阵（majority/rules/LR/GBDT vs LLM） | M8 | 0 | 离线 |
| X13 | LLM 时间全零排查 + 锚点比较 | 现行 schema 从未请求 LLM 时间，"0.000"主张撤回；受约束 LLM 选择 78 次有效输出率 100% | `x13_*` |
| X14 | 事件隔离六策略对比 | 增益来自窗口重置非去噪；DBSCAN(60s)≈间隙切分；SLI 窗 Telecom 最强 | `x14_event_isolation_*` |
| X15 | 超参数图重绘 + 叙述核对 | "平台"表述推翻：eps=60s 为峰值、min_samples 2–5 平稳、num Bank 平坦 Telecom 饱和；min_samples 面板数据首次补齐 | `x15_figure_verification.*`、`min_samples_sweep.csv`、`tex/0.hyperparameter.pdf`（重绘） |
| X16 | 成本同次重测 + 吞吐校验 | 分阶段中位数之和混算高估 4.7×（须改为逐请求 mean/median/p95）；0.18 query/s 自洽可保留；14B 46.2 s 不被支持（同条件基准 28.5 s，n=6）；token "1.1K" 成立但须分数据集 | `x16_cost_*`、`results/cost_audit.csv` |
| X17 | 框架图重绘（M12） | 四维特征、时间锚定移出 LLM 模块、self-reported confidence、删除 Troubleshooting Steps | `x17_framework_redraw.py`、`tex/0.framework.pdf`（重绘） |
| X18 | 聚类策略消融（新增审稿质疑） | fixed/等宽/拓扑感知聚类均不显著优于 DBSCAN 时间聚类（配对 p>=0.31）；topo 与 full 统计不可区分；Market-1 四变体相同（瓶颈在候选池） | baselines/x18_clustering_variants.py、results/rev1_audit/x18_clustering_variants.csv、x18_audit_note.md |
| X19 | 聚类收益机制分解（M10）：噪声删除 vs 窗口重选 | 仅删噪声（0.1–1%）在 335 条查询 top-1 零变化（0 对 0）；窗口重选即复现全部收益（Bank 七任务总分与部署一致）；按簇分离无增量（p>=0.13）；纯打分器层面去聚类与部署不可区分（p>=0.31）——收益机制=分析窗对齐事件跨度，端到端损失经 LLM 证据起作用 | baselines/x19_noise_window_decomp.py、results/rev1_audit/x19_noise_window_decomp.csv、x19_wo_llm_*.jsonl、x19_diagnostics_*.csv、x19_noise_window_decomp_report.md |
| X20 | PC+RHT 小样本失败审计 + 在线口径对照（M5 收尾） | 论文配置复算 0.2721/0.2353/0.0286/0.1538 完全一致；回归秩亏 0.9–3.6%、无父回退 19–22%、零异常；未定向边 33–43%；在线对照（无窗后数据）损失至多 2.6 分（Bank/M1 不变） | baselines/x20_pcrht_audit.py、results/rev1_audit/x20_pcrht_audit.csv、x20_query_hits_*.jsonl、x20_pcrht_audit_report.md |

复现要点：
1. 离线实验（X3/X4/X5/X6/X7/X14/X15/X16）无需 LLM，直接运行 rev1_audit 下对应脚本，环境 `RCAEval_py3.12`。
2. LLM 实验（X8/X9）脚本内含缓存断点续跑（`x8_llm_cache_*.jsonl` / `x9_llm_cache_Bank.jsonl`），缓存命中时不重复调用。
3. 重绘图件：`x15_min_samples_sweep_and_fig_rev1.py`（超参数图）、`x17_framework_redraw.py`（框架图），均直接覆盖 `tex/0.*.pdf`。
4. 论文文本修改清单见修订计划第 13、14 节（M 编号逐条对应），未在本台账内的 X11/X12 视投稿前时间取舍。
