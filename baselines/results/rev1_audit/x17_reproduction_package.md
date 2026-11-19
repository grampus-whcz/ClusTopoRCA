# X17 复现包总结报告（rev1, M12 收尾）

日期：2026-11-18

## 一、图件重绘（3 张，全部改由脚本从数据生成）

| 图件 | 脚本 | 变更 |
|---|---|---|
| `tex/0.framework.pdf/png` | `rev1_audit/x17_framework_redraw.py` | 四维特征（时间/拓扑/异常频次/因果一致性）；故障时间锚定移出 LLM 模块（标注 deterministic, no LLM involvement）；confidence 改 self-reported (not calibrated)；输出报告删除 Troubleshooting Steps 字段（标注 fields exactly as produced） |
| `tex/0.hyperparameter.pdf/png` | `rev1_audit/x15_min_samples_sweep_and_fig_rev1.py` | 三面板严格由 `eps_sweep.csv` / `min_samples_sweep.csv`（本次新扫）/ `num_sweep.csv` 生成；默认值灰虚线标注 |
| `tex/0.stage_cost.pdf/png` | `rev1_audit/make_stage_cost_rev1.py` | (a) CPU 阶段中位数（n=30/数据集）；(b) 逐请求总时延 mean + median-to-p95 须线 + 同条件单调用基准（Qwen3-14B 28.5s、GPT-OSS-8B 6.1s，n=6）+ 吞吐 0.182 query/s 注记；(c) token 预算 ours 改为分数据集 0.9–1.3K，基线标注 * 文献值非同条件。旧图备份 `0.stage_cost.pdf.bak_20261118` |

## 二、M12 剩余非图件条目（文本修改，落在 tex）

1. **公开仓库入口指向旧 agent 文件**：把匿名仓库/附录中的入口从旧 agent 脚本改为本仓库 `baselines/` 端到端入口（`e2e_pipeline_test.py` + `EXPERIMENTS.md` §10 复现顺序）。
2. **confidence 表述**：正文所有 "confidence" 输出统一标注 self-reported / not calibrated（图已同步）。
3. **词表约束**：把 "closed vocabulary" 描述为结构化输出约束（JSON schema + 词表双重约束），与自然语言约束区分——图 panel 4 已写 constrained to system fault vocabulary。
4. 中英文 tex 同步修改（`sn-article.tex` 与 `sn-article-zh.tex`）。

## 三、复现包结构（服务器 `/root/shared-nvme/work/agent/OpenRCA/`）

```
EXPERIMENTS.md            # §11 修订实验台账（本次新增，X1–X17 逐条结论与产物索引）
reviews/review_2026-11-17/              # 评审原文 + 修订计划
baselines/results/rev1_audit/           # 本次修订全部产物（92 个文件）
  ├── x1 审计: audit_report.md, manifest.json
  ├── x2: w_causal_loso.csv, tuning_split_check.*
  ├── x3: x3_contamination_*.{py,csv,md}
  ├── x4: x4_contract_*.{py,csv,md,txt}, x4_contract_toys/
  ├── x5/x6: x5_topology_summary.md, x6_pcrht_summary.md, pcrht_query_stats_*.csv
  ├── x7: x7_clean_ablation*.{csv,md}
  ├── x8/x9: x8_circa_combo_*, x9_llm_select_*（含 LLM 缓存 jsonl，可断点续跑）
  ├── x10: x10_shared_backbone_report.md（终止结论）
  ├── x13: x13_*（时间全零排查 + 锚点比较）
  ├── x14: x14_event_isolation_*（六策略逐查询 csv）
  ├── x15: x15_figure_verification.*, min_samples_sweep.csv, x15_min_samples_sweep_and_fig_rev1.py
  ├── x16: x16_cost_*.{py,csv,md}, ../cost_audit.csv, make_stage_cost_rev1.py
  └── x17: x17_framework_redraw.py, x17_reproduction_package.md（本文件）
baselines/results/
  ├── cost_audit.csv, min_samples_sweep.csv, eps_sweep.csv, num_sweep.csv
  ├── e2e_*_pcsd_qwen3_8b.jsonl（冻结主结果）, e2e_circa_combo_qwen3_8b.jsonl, e2e_llm_select_Bank_qwen3_8b.jsonl
  └── score_cache/（离线打分缓存，X3/X4/X7/X14/X15 全部可复现的数据基础）
tex/ 0.framework.pdf, 0.hyperparameter.pdf, 0.stage_cost.pdf（均已重绘）
```

## 四、复现验证方式

- 离线实验（X3/X4/X5/X6/X7/X14/X15/X16）：`RCAEval_py3.12` 环境直接运行 rev1_audit 下对应 `*_rev1.py`，无需 LLM。
- LLM 实验（X8/X9）：需 Ollama（`http://127.0.0.1:11434/v1`，qwen3-8b-8k）；缓存 jsonl 存在时自动跳过已完成的调用。
- 图件：`x15_min_samples_sweep_and_fig_rev1.py`、`x17_framework_redraw.py`、`make_stage_cost_rev1.py` 直接覆盖 `tex/0.*.pdf`。

## 五、遗留取舍（需作者决定）

- **X11**（统计增强：exact McNemar、Holm、非劣效、3 次重复运行）：3×136 次重复运行需 LLM 批次；McNemar/Holm 可用 X7/X8/X9 既有逐查询结果离线完成大部分，建议至少做离线部分。
- **X12**（同证据分类基线 + 混淆矩阵）：离线可做（轻量模型），工作量约 X14 同级。
- 论文正文 30 项文本更正清单见修订计划第 13 节，逐条回应信见第 14 节（E 阶段）。
