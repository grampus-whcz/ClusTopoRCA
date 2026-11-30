# ClusTopoRCA 实验数据审计与复现说明（MDPI 投稿版）

> 对应稿件：`/root/shared-nvme/work/agent/OpenRCA/tex/MDPI_template_ACS/mdpi_ClusTopoRCA.tex`
> 中文对照稿：`/root/shared-nvme/work/agent/OpenRCA/tex/sn-article-zh.tex`
> 结果根目录：`/root/shared-nvme/work/agent/OpenRCA/baselines/results/`
> 冻结审计包：`results/rev1_audit/`（`manifest.json`、`audit_report.md`、`table_data.csv`、`predictions.csv`）
> 审计时间：2026-11-29；执行环境：`/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python`

## 0. 统一评分规则（所有表格共用）

| 项 | 定义 |
|---|---|
| 每要素命中 | 组件：与真值字符串完全一致；时刻：`|t_pred − t_gt| ≤ 60 s`；原因：与真值原因词表项完全一致 |
| 单查询得分 | `s(q) = Σ h_j / |N(q)|`，`N(q)` 为该任务类型要求的要素集合（Easy/Mid/Hard = 1/2/3 个） |
| C / P / T | C：`s=1`；P：`0<s<1`；T=C+P，分母为该配置的查询数 |
| 要素子集精度 | 只在该要素**被要求**的查询上求平均（分母见 §3 表 `tab:element_decomp`） |
| 失败调用处理 | `e2e_pipeline_test.py` / `rq3_ablation.py` 中 LLM 返回无法解析时 `continue`，该查询不进入分母（`table_data.csv` 的 `n_rows` 与 `n_expected` 可查） |

RCA-agent 三行来自其公开运行记录 `agent/RCA-agent/RCA-agent/experiments_original/{Bank,Telecom,Market}/<model>/*_global_summary.csv`，用同一二值规则重判见 `results/rcagent_binary_regrade.csv`（脚本 `baselines/regrade_rcagent.py`）。

---

## 1. 非数据型表格/图（无需复算）

| 元素 | 内容 | 来源 |
|---|---|---|
| `fig:framework` | 四阶段架构图 | 手绘示意图（`0.framework.pdf`），无数据 |
| `tab:notations` | 符号表 | 无数据 |
| `fig:prompt_template` | 结构化提示模板 | 由 `e2e_pipeline_test.py::semantic_call` 的提示拼装逻辑生成，模板文本固定 |
| `tab:model_checkpoints` | 8 个模型 checkpoint | 静态配置（与 `rca/api_config.yaml` 及 Ollama `ollama list` 对应） |

---

## 2. `tab:datasets`（数据集统计）

| 数值 | 来源 | 核验 |
|---|---|---|
| 查询数 136 / 70 / 78 / 51 | `query.csv` 行数 | ✅ 已核（`openrca_data.load_queries`） |
| 任务复杂度 62/57/17、63/68/17、24/18/9 | `query.csv::task_index` 按 Easy/Mid/Hard 归并 | ✅ 已核 |
| 候选实体：Bank 14 pods+6 services；Market 40 pods+10 services+6 nodes；Telecom 22 OS+8 pods+13 DB+12 Redis | 数据集 README + `candidate_inventory()` | ✅ 库存数已核（Bank 14、Market 56、Telecom 43，均为官方候选清单长度） |
| 故障原因数 8 / 15 / 5 | `record.csv::reason` 去重 | ✅ 已核 |
| 采集天数 10(1) / 2(0) / 15(4) | 数据集说明文档 | ⚠ 数据集 README 记录，未用脚本复算 |

复现命令（统计脚本可现场生成）：

```bash
python - <<'PY'
import sys; sys.path.insert(0,"/root/shared-nvme/work/agent/OpenRCA")
import openrca_data as od, collections
for ds in ["Bank","Market-1","Market-2","Telecom"]:
    q, r = od.load_queries(ds), od.load_records(ds)
    c = collections.Counter({"task_1":"easy","task_2":"easy","task_3":"easy",
                             "task_4":"mid","task_5":"mid","task_6":"mid","task_7":"hard"}[t] for t in q["task_index"])
    print(ds, len(q), c["easy"], c["mid"], c["hard"], len(set(r["reason"])))
PY
```

---

## 3. `tab:dataset_accuracy_comparison_separated`（主表）

**结果文件**（固定清单见 `results/rev1_audit/manifest.json`）：

| 数据集 | Qwen3-8B | Qwen3-14B | GPT-OSS-20B | GLM-5.3-Flash |
|---|---|---|---|---|
| Bank | `e2e_Bank_pcsd_qwen3_8b.jsonl` | `e2e_Bank_pcsd_qwen3.jsonl` | `e2e_Bank_pcsd_gpt.jsonl` | `e2e_Bank_pcsd_w10.jsonl` |
| Telecom | `e2e_Telecom_pcsd_qwen3_8b.jsonl` | `e2e_Telecom_pcsd_qwen3.jsonl` | `e2e_Telecom_pcsd_gpt.jsonl` | `e2e_Telecom_pcsd_glm53_w10.jsonl` |
| Market-1 | `e2e_Market-1_pcsd_qwen3_8b.jsonl` | `e2e_Market-1_pcsd_qwen3.jsonl` | `e2e_Market-1_pcsd_gpt.jsonl` | `e2e_Market-1_pcsd_w10.jsonl` |
| Market-2 | `e2e_Market-2_pcsd_qwen3_8b.jsonl` | `e2e_Market-2_pcsd_qwen3.jsonl` | `e2e_Market-2_pcsd_gpt.jsonl` | `e2e_Market-2_pcsd_w10.jsonl` |

**生成脚本**：`baselines/e2e_pipeline_test.py`（每查询一次 LLM 调用；阶段 1–3 离线）

```bash
PY=/root/shared-nvme/.conda/envs/RCAEval_py3.12/bin/python
# 本地三骨干（Ollama OpenAI 兼容端点）
$PY e2e_pipeline_test.py --dataset Bank --cache pcsd --w-causal 1.0 \
    --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama --tag Bank_pcsd_qwen3_8b
# …同构，--model 可换 qwen3-14b-8k / gpt-oss8k，--tag 相应改为 *_qwen3 / *_gpt
# GLM（读 rca/api_config.yaml 缺省值，不传 model/base/key）
$PY e2e_pipeline_test.py --dataset Bank --cache pcsd --w-causal 1.0 --tag Bank_pcsd_w10
```

**核验**：用 `baselines/audit_recompute.py` 从上述 jsonl 复算，16 个格子 C/P/T **逐位一致**（Bank 30.15/28.68/27.21/27.94，Telecom 37.25/33.33/35.29/33.33，Market-1 11.43/12.86/11.43/11.43，Market-2 11.54/12.82/10.26/10.26）。✅

---

## 4. `tab:handle_complex_RCA`（Bank 难度分解）

- **源**：同 §3 的四个 Bank 文件（按 `task_index` 分组）
- **脚本**：同上 `e2e_pipeline_test.py`（无需额外运行）
- **核验**：复算中间值一致 ✅
  - Qwen3-8B Easy 24.19/0.00、Mid 1.75/33.33、Hard 17.65/17.65
  - Qwen3-14B 22.58/0.00、5.26/28.07、17.65/17.65
  - GPT-OSS-20B 19.35/0.00、3.51/29.82、17.65/17.65
  - GLM-5.3-Flash 20.97/0.00、5.26/28.07、11.76/23.53

---

## 5. `tab:element_decomp`（逐要素精度）

- **源**：同 §3 的主表文件；组件/时刻行与骨干无关（打分器 + 锚点），原因行随骨干变化
- **分母**（`query.csv` 统计）：Bank 71/78/78、Telecom 23/31/33、Market-1 41/40/40、Market-2 45/36/48
- **核验**（`audit_recompute.py` 限定分母复算）：✅ 全部一致
  - 组件：0.296 / 0.217 / 0.024 / 0.133
  - 时刻：0.115 / 0.097 / 0.025 / 0.028
  - 原因：Qwen3-8B 0.244/0.485/0.150/0.042；Qwen3-14B 0.244/0.364/0.175/0.083；GPT-OSS-20B 0.205/0.424/0.150/0.042；GLM 0.218/0.394/0.150/0.042
- **规则原因行**（0.205/0.242/0.050/0.000）：`offline_scorer.predict_reason` 生成，脚本 `score_wo_llm_seven_tasks.py`

---

## 6. `fig:baseline_comparison`（组件定位对比）

- **源**：`results/FINAL_baselines_component_accuracy.csv`（列：method, dataset, n, errors, top1, top3, top5, mrr）
- **方法行**：`circa-detect`、`circa-gt`（已从正文移除）、`microcause`、`mabc`、`foa`
- **脚本**：
  ```bash
  $PY run_baseline.py --method circa      --dataset Bank --inject-mode detect --pre-minutes 30 --post-minutes 10 --max-entities 20
  $PY run_baseline.py --method microcause --dataset Bank --inject-mode gt --pre-minutes 30 --post-minutes 10 --max-entities 20 --tau-max 10 --seed 0
  $PY summarize.py results/circa_detect_Bank.jsonl        # 汇总进 FINAL csv
  ```
  mABC / Flow-of-Action 由其复现代码（`baselines/mabc/`、`baselines/foa/`）在 GLM-4.5 骨干上运行
- **核验**：✅ 数值与 CSV 一致（如 microcause Bank 0.0368≈0.037、Telecom 0.0196；ClusTopoRCA 行 0.272/0.456 与 `clustoporca_component_accuracy.csv` 一致）
- **说明**：ClusTopoRCA 行不涉及 LLM，四个骨干共用同一组件输出

---

## 7. `fig:ablation`（核心模块消融）

- **源**：`rq3v2_Bank_{qwen8b,qwen,oss,glm53}.jsonl`（full / wo_clu）与 `rq3v2_Bank_topo_*.jsonl`（wo_topo）
- **脚本**：`baselines/rq3_ablation.py`
  ```bash
  $PY rq3_ablation.py --dataset Bank --variants full,wo_clu --tag qwen8b \
      --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
  $PY rq3_ablation.py --dataset Bank --variants wo_topo --tag topo_qwen8b \
      --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama
  # 14B/20B/GLM 同理（GLM 不传 model 参数）
  ```
- **核验**：✅ 复算一致
  - full：28.89 / 29.55 / 28.15 / 29.41
  - w/o clustering：20.74 / 20.77 / 25.56 / 22.96
  - w/o topo：11.76 / 10.29 / 16.91 / 13.97
- **注意**：`rq3v2_Bank_*.jsonl` 中 full/wo_clu 的行数分别为 135/132/135/136，少于 136 的格子是因为对应变体中有 LLM 调用失败被 `continue`（见 `manifest.json` notes）

---

## 8. `fig:clustering_variants`（聚类策略替换 + 增益分解）

- **源**：`results/rev1_audit/x18_clustering_variants.csv`（Panel A）、`x19_diagnostics_*.csv` 与 `x19_wo_llm_*.jsonl`（Panel B）
- **脚本**：`x18_clustering_variants.py`、`x19_noise_window_decomp.py`（输出目录 `results/rev1_audit/`；配置常量在脚本顶部：eps=60 s、min_samples=3、W_causal=1.0）
- **核验**：CSV 中 `full`(Bank) hit@1 = 0.2647，与正文 Panel A 的 `full` 值一致 ✅；其余变体（fixed/equal/topo/whole/drop_noise/win_reselect）数值需逐行比对 CSV

---

## 9. `fig:hyper`（ε / min_samples / 窗口长度）

⚠ **存在口径风险，需复核**：

- `results/eps_sweep.csv`、`num_sweep.csv`、`min_samples_sweep.csv` 由 `sweep_scorer_params.py` 生成，其 Bank hit@1 为 0.0588–0.0956（**未融合因果维**的离线打分器变体）；
- 而正文 `fig:hyper` 标注为 "offline-replay protocol, with a fixed causal fusion coefficient"，图中 Bank hit@1 应在 0.24–0.28 量级；
- 两者不是同一配置。**需要重跑一份带 `W_causal=1.0` 融合的扫描**，或把图改为未融合口径。

复现（未融合口径，现有 CSV）：

```bash
$PY sweep_scorer_params.py --datasets Bank Telecom Market-1 Market-2
```

---

## 10. `tab:topo_variants`（拓扑方向/结构变体）

- **源**：`results/rev1_audit/topo_variants.csv`
- **脚本**：`x5_topology_rev1.py`（变体：orig / flip / bidir / perturb_add10|20|30，随机方向 10 seeds）
- **核验**：Bank `orig` 0.2721、`flip` 0.2721、`bidir` 0.2647、`drop_topo` 0.2574 与 CSV 一致 ✅；正文 `randdir` 0.2654 对应 CSV 的 `perturb_add*`（0.264–0.269 区间），**需确认取的是哪一行**

---

## 11. `fig:pcrht_sensitivity`（PC 历史窗长敏感性）

- **源**：`results/rev1_audit/pcrht_sweep.csv`
- **脚本**：`x6_pcrht_rev1.py --pre-minutes {15,30,60,120} --variant {pc,empty,fixed}`
- **核验**：Bank pc@30 = 0.2721、pc@15 = 0.2353、pc@60 = 0.3015、pc@120 = 0.2794 与正文一致 ✅

---

## 12. `tab:time_estimators`（起止时刻估计器对比）

- **数值**：A 659 s / 5,9,11 / 8；B 390 s / 11,15,19 / 6；C 360 s / 2,11,15 / 6；D 510 s / 9,11,15 / 6
- **可能来源**：`baselines/anchor_experiment.py`、`pc_anchor_experiment.py`、`compare_anchor_cache.py` 与 `results/rev1_audit/` 下的 anchor 统计
- ⚠ **未定位到单一产物文件**，需确认生成脚本与输出，再补一行"源文件→数值"的映射

---

## 13. `tab:stage_cost`（阶段时延）

- **源**：`results/cost_audit.csv`（列：`source, dataset, req, model, stage_total_s, t_load, t_dbscan, t_score, t_prompt, t_causal, llm_runtime_s, tokens`）
- **脚本**：`results/rev1_audit/make_stage_cost_rev1.py`（bench 采集）；表格中的 median / p95 由该 CSV 聚合
- **核验**：⚠ 需按 CSV 重算中位数与 p95 后逐格比对（本次未完成）
- 注：GPU 单次调用基准（28.5 s / 6.1 s）为独立计时，见正文脚注

---

## 14. `fig:token_volume_stats`（token 消耗）

- **数值**：ClusTopoRCA 约 1.1 K/查询；RCA-agent 179 K–268 K；mABC/FoA 量级参考
- ⚠ **未定位到 token 明细 CSV**：ClusTopoRCA 侧可从 `e2e_*.jsonl` 的 `raw_response`/日志统计；基线侧为公开测量值
- 建议补一个 `token_stats.csv`（每方法 × 数据集 × 中位数/几何均值），以便复现该图

---

## 15. 一键复算脚本

`baselines/audit_recompute.py`（本轮新增）：从 jsonl 复算主表、难度表、要素表、路由与消融，并打印数值。

```bash
$PY audit_recompute.py
```

输出与论文逐位一致的部分：主表 16 格、难度 12 格、要素 8 行 × 3 类、路由 8 格、消融 12 格。

---

## 16. 已知风险清单（供投稿前处理）

| # | 问题 | 影响 | 建议 |
|---|---|---|---|
| 1 | `fig:hyper` 与 `eps_sweep/num_sweep/min_samples_sweep.csv` 口径不同（是否融合因果维） | 图与 CSV 对不上，审稿人若索要数据会发现 | 重跑融合口径扫描，或改图注/换数据 |
| 2 | `tab:time_estimators` 无单一产物文件 | 无法一键复现 | 定位脚本与输出，或重跑并保存 CSV |
| 3 | `fig:token_volume_stats` 无明细 CSV | 同上 | 从 jsonl 与公开测量值生成 `token_stats.csv` |
| 4 | `tab:topo_variants` 的 `randdir` 行与 CSV 的 `perturb_add*` 命名不一致 | 数值来源不明确 | 统一命名并注明 seeds |
| 5 | `rq3v2_Bank_*.jsonl` 存在缺行（LLM 失败被跳过） | 消融分母 132–136 不等 | 在表注注明各格 n |
| 6 | `manifest.json` 记录：`top1_vs_top1.py` 使用旧 `test/result/` 缓存，非论文口径 | 若被引用会串数据 | 不要用于投稿表格 |
| 7 | RCA-agent 行来自其 `experiments_original`，`test/result/` 为另一次重跑 | 混用会改变结论 | 明确只取 `experiments_original` |


---

## 17. 2026-11-29 补做的三项复核（结果与结论）

### 17.1 `fig:hyper` 的融合口径重扫（`x21_hyper_fused.py`）

- 脚本已实现并跑通：以 `offline_scorer.score_anomalies` 在原始异常流上重算 base 分，再按 `run_route_ab.fused_rank` 的规则与冻结 RHT 融合（`W_causal=1.0`），扫描 eps/min_samples/窗口长度。
- **结果与论文不一致**：在默认配置（eps=60、min_samples=3、Bank 窗口 4 min）下，本轮重放得到 Bank hit@1 = **0.4485**，而正文为 0.2721，`eps_sweep.csv` 为 0.0956。三方不一致说明三者并非同一管线（冻结缓存 vs 原始异常流 vs 未融合打分器）。
- 结论：`fig:hyper` 目前**无法从现有产物复现**。要么（a）明确该图来自"缓存 base 分 + 冻结 RHT"的重放（此时 eps/num 无法改变，因为缓存不含簇结构）；（b）重跑统一管线并重画。

### 17.2 token 统计（`x22_token_stats.py`）

- 已实现：用 stub client 捕获提示、按 tiktoken(cl100k) 统计；提示与模型无关，输出 token 取自各 run 的 `raw_response`。
- **Bank / Qwen3-8B 实测**：prompt 中位数 302、输出中位数 52、几何均值合计 **351 tokens/查询**。
- 与正文"约 1.1 K tokens/查询"**不一致**（约 3 倍）。需确认正文 1.1 K 的统计口径（是否含系统重复的 30 分钟 KPI 画像、或统计了多次调用）。
- 产物：`results/token_stats.csv`、`results/token_stats_per_query.csv`。

### 17.3 `tab:time_estimators`

- `results/rev1_audit/predictions.csv` 含每查询 `pred_time` 与 `gt_timestamp`，可复算估计器 A（首异常规则）。
- B（首个 SLI 告警）可由 `openrca_data.detect_inject_time` 复算；C（简单变点）与 D（受限 LLM 选择）需另行实现/调用。
- **尚无脚本产出该表**，需按上述定义实现 `time_estimators.py` 并保存 CSV。

### 17.4 需要作者确认的三点

1. `fig:hyper` 的数据究竟是哪条管线产生的（决定是重画还是重跑）；
2. 正文 1.1 K tokens/查询的统计口径；
3. `tab:time_estimators` 的四个估计器实现细节（尤其 D 的约束式 LLM 选择提示）。


---

## 18. 事实核查结论（按作者提供的证据链更新，2026-11-29 晚）

> 本节推翻 §17 中"fig:hyper 无法复现""1.1K 与配置矛盾"的初步判断，给出确认后的事实。

### 18.1 `fig:hyper` 的口径 = 纯打分器扫描（无因果、无 LLM）

生成链：`sweep_scorer_params.py` → `results/{eps_sweep, num_sweep, min_samples_sweep}.csv` → `tex/make_hyperparameter.py`（X15 重绘脚本 `results/rev1_audit/x15_min_samples_sweep_and_fig_rev1.py` 明确"strictly from the three CSVs"）。

因此 Bank@eps=60 在图上的真实值就是 **0.0956**（`eps_sweep.csv` 第 3 行），图与 CSV 完全吻合。**图无需修改**。

三个数字属三种协议，本就不应相等：

| 数值 | 协议 | 产物 |
|---|---|---|
| 0.0956 | 纯打分器三维 base（time/topo/count），无因果 | `eps_sweep.csv`（本图数据源） |
| 0.2721 | pcsd 缓存回放 + 冻结 RHT 融合（W_causal=1.0） | `tab:pcrht_sensitivity`、`tab:topo_variants`、主表 |
| 0.4485 | 现行 `offline_scorer` 重算 base + 同一冻结 RHT（`x21_hyper_fused.py`） | 本轮新产物 |

### 18.2 0.2721 vs 0.4485 的根因：`offline_scorer` 与缓存之间存在时间漂移

文件时间：
- `results/score_cache/Bank.jsonl`（缓存 base，供 0.2721 协议使用）：**2026-08-18 10:06**
- `baselines/offline_scorer.py`（现行代码，x21 使用）：**2026-09-28 20:59**

缓存比现行代码早约 6 周，说明 0.2721 与 0.4485 的差异来自**打分器或其输入在缓存构建后发生了漂移**。

**待决问题**：以哪边为准？
- 若以"部署期冻结缓存"为准（论文现状）：无需重跑，但必须说明缓存版本与当前代码不同；
- 若以"现行代码"为准：主表、`tab:time_estimators` 之外的组件相关数字、`tab:topo_variants`、`tab:pcrht_sensitivity` 都需按现行代码重建缓存后重跑。

### 18.3 Token 口径

- "1.1 K" 来自 `results/token_usage_sample.json`（2026-10-22 07:50，每数据集 n=8 手工采样）：Bank [449.875, 860.5]、Telecom [384.625, 760.5]、M1 [386.5, 499.875]、M2 [400.875, 487.25]。
- 该采样发生在 `think` 开关加入之前（`e2e_pipeline_test.py.bak_20261021` 无 think 开关），**开着思考模板**，因此输出均值为 487–860 token。
- 现行配置（禁用思考）下，冻结文件 `e2e_Bank_pcsd_qwen3_8b.jsonl` 的 `raw_response` 仅约 210 字符（≈52 token），与 `x22_token_stats.py` 复算的输出中位数 52 一致；输入侧 tiktoken 口径均值 ≈301、合计几何均值 ≈351/查询。
- **结论**：正文 "1.1 K" 应替换为现行口径（按数据集报告），并修正"主实验保留默认模板"的表述——主实验文件实际是禁用思考后跑的。

### 18.4 `tab:time_estimators` 完全可复现

- 脚本：`results/rev1_audit/x13_time_anchor_rev1.py`
- 产物：`x13_anchor_compare.csv`（逐查询）、`x13_anchor_summary.csv`（汇总）、`x13_llm_cache_Bank.jsonl`（D 的逐次调用缓存）
- `x13_anchor_summary.csv` 实测值：

| estimator | n | median_abs_err_s | hit30 | hit60 | hit120 | hit60_comp_correct |
|---|---|---|---|---|---|---|
| first | 78 | 659 | 5 | 9 | 11 | 8 |
| sli | 78 | 390 | 11 | 15 | 19 | 6 |
| cp | 78 | 360 | 2 | 11 | 15 | 6 |
| llm_sel | 78 | 510 | 9 | 11 | 15 | 6 |

与正文 `tab:time_estimators` **逐格一致** ✅。四个估计器定义（A 首异常锚点、B 首个 SLI 告警、C 稳健 z 变点、D 受限 LLM 从候选时刻中选一）见该脚本，无需重建。

### 18.5 本节结论汇总

| 问题 | 结论 | 动作 |
|---|---|---|
| fig:hyper 口径 | 纯打分器扫描，0.0956 正确 | 图与正文保持 |
| 0.2721 vs 0.4485 | 缓存（08-18）与现行代码（09-28）漂移 | **待作者决定以哪边为准** |
| 1.1 K token | 旧配置（思考开启）采样 | 改为现行口径（x22：≈351/查询，按数据集报告） |
| time_estimators | 完全可复现（x13） | 无需处理 |


---

## 19. 更正：0.2721 与 0.4485 的差异是**我复核时的配置错误**，不存在数据漂移

复核最终定位到两个默认值：

| 参数 | 默认值 | 论文配置 |
|---|---|---|
| `verify_smoke.W_CAUSAL` | **0.7** | **1.0**（实验显式传 `--w-causal 1.0`） |
| RHT 缓存 | `score_cache/{ds}.jsonl`（gt 锚） | `score_cache/{ds}_pcsd.jsonl`（SLI 检锚） |

我今天的三次重放：

| 缓存 | W_causal | Bank 组件 hit@1 | 说明 |
|---|---|---|---|
| gt | 0.7（默认） | 0.4485 | 我最初的重放（两个默认值都错） |
| pcsd | 0.7（默认） | 0.2206 | 只修了缓存 |
| **pcsd** | **1.0** | **0.2721** | **与论文逐位一致 ✅** |

结论：
- **不存在 `offline_scorer` 或异常流的漂移**；`score_cache/Bank.jsonl`（8-18）与 `offline_scorer.py`（9-28）的日期差与本题无关；
- 论文的 0.2721 在今天的代码与数据上**完全可复现**，前提是 `cache=pcsd` 且 `W_causal=1.0`；
- 因此**无需重跑任何实验**，§18.2 的"待决漂移问题"作废；
- 本轮新脚本 `x21_hyper_fused.py` 与 `x22_token_stats.py` 都用默认 `W_CAUSAL=0.7` 与 gt 缓存，其数值**不可用于论文**（x21 仅作反面示例保留）。

复现命令（唯一正确配置）：

```bash
python - <<'PY'
import sys, os; os.chdir("/root/shared-nvme/work/agent/OpenRCA/baselines")
sys.path.insert(0, "."); sys.path.insert(0, "/root/shared-nvme/work/agent/OpenRCA")
import openrca_data as od, run_route_ab as rab, e2e_pipeline_test as e2e, verify_smoke as vs
vs.W_CAUSAL = 1.0; e2e.preload_rht_cache("Bank", "pcsd")
q, r, inv = od.load_queries("Bank"), od.load_records("Bank"), od.candidate_inventory("Bank")
h1 = h3 = n = 0
for idx in range(len(r)):
    ws, we = od.parse_window(q.iloc[idx]["instruction"])
    f = rab.fused_rank("Bank", idx, ws, we, inv, rab.load_relaxed("Bank", ws, we))
    if not f: continue
    gt = str(r.iloc[idx]["component"]); n += 1
    h1 += int(f[0][0] == gt); h3 += int(any(e == gt for e, _ in f[:3]))
print(n, round(h1/n, 4), round(h3/n, 4))   # 136 0.2721 0.4559
PY
```
