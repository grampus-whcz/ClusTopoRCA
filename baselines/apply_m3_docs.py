#!/usr/bin/env python
"""M3 (rev1) closure: rewrite response-letter M3 section + append changelog entry."""
import io

REV = "/root/shared-nvme/work/agent/OpenRCA/reviews/review_2026-11-17"

# ---------------- response letter: replace M3 section ----------------
with io.open(REV + "/response_letter_rev1.md", encoding="utf-8") as f:
    letter = f.read()

OLD_START = "## M3｜单答案流水线算法契约"
OLD_END = "\n---\n"
i = letter.index(OLD_START)
j = letter.index(OLD_END, i)

NEW_M3 = """## M3｜单答案流水线算法契约

**中文导读：** 已新增算法 1（中英两版），与公开代码逐行对应，覆盖评审要求的全部契约：异常过滤阈值（Telecom 频次 ≥4 组、Market 每模态 top-1 组 ≥4 次）、簇选择与跨簇聚合（逐簇独立归一化 + 按簇大小降序的确定性拼接、首次出现者保留）、候选集与因果重纳入规则（τ=2/1/3 回退 1；top-20 稳健 z 预筛 + 强制 SLI 列；无父节点者取自身 KPI 的 z，重纳入者无需事件内异常；锚点 t* 为查询级 SLI 告警分钟）、单次调用前的最终选择（纯 argmax + 确定性平局打破，无近似并列阈值）、证据上限（异常属性 top-4、KPI 画像 top-3 行、上游邻居 top-3，提示规模与遥测量解耦）、截断排序键，以及五类退出策略（无有效簇、无 SLI 告警、图外节点、无效 JSON、完全并列）。五类边界行为的最小可复现玩具用例（多簇、全噪声、无告警、图外节点、近似并列）随仓库公开（x4 契约导出）。

**Response.**

We added Algorithm~\\ref{alg:pipeline} to the method section (both language versions), which corresponds line-by-line to the public implementation (loading/filtering and per-cluster scoring: \\texttt{offline\\_scorer.py}; cross-cluster merge and fusion: \\texttt{run\\_route\\_ab.py}; single call and exit policies: \\texttt{e2e\\_pipeline\\_test.py}). The pseudocode covers every contract the reviewer lists:

- **Anomaly filtering thresholds.** Telecom retains only (entity, attribute) groups occurring $\\geq 4$ times; \\textit{Market} retains, per modality, only the most frequent group ($\\geq 4$); \\textit{Bank} uses the detector output as-is.
- **Cluster selection / cross-cluster aggregation.** Each cluster is scored and normalized independently (scores are comparable across clusters because every dimension is min-max normalized against the cluster's own candidate set); the global entity order is a deterministic concatenation---clusters by record count descending, ties by cluster-label order, first occurrence of each entity kept. The final answer is a single argmax over the fused score on this merged candidate set, with exactly one prompt and one call.
- **Candidate set and causal re-inclusion.** Per-cluster candidates require record counts $\\geq\\tau$ ($\\tau{=}2/1/3$, falling back to 1 and then to no output); the causal module separately re-includes the top-20 entities by maximal robust $z$ plus the forced SLI column, and re-included entities need no in-event anomaly---the anchor $t^{*}$ is query-level (the SLI-detected alert minute, or the window midpoint on detection failure), and a parentless entity is scored by its own KPI residual $z$.
- **Final selection before the single call.** Pure argmax over $\\mathrm{fused}(e)$; exact float ties are broken by the deterministic entity order; there is deliberately no near-tie margin rule (the earlier $\\leq 0.05$ phrasing has been removed).
- **Evidence caps and truncation.** The prompt carries only the top-4 anomalous attributes (by count), a top-3-line KPI profile (filtered at $z\\geq2$), and upstream-neighbor timing for the top-3 (by earliest anomaly), so its size is independent of telemetry scale; each list is sorted before truncation by a fixed key.
- **Exit policies.** No valid cluster $\\Rightarrow$ the query yields no answer (zero occurrences in the end-to-end main experiments; the ablation-batch occurrence is disclosed in the Metrics section); no SLI alert $\\Rightarrow$ only the causal anchor falls back to the window midpoint; out-of-graph nodes receive zero degree/reachability rather than being excluded; invalid JSON $\\Rightarrow$ the reason element is scored as wrong with the raw response archived (transport retries $\\leq 3$ plus one thinking-switch retry); exact ties follow the deterministic order above.

We also ship minimal reproducible contract examples for the five boundary behaviors (multi-cluster, all-noise, no-alert, out-of-graph, near-tie toy cases with expected outputs, exported by \\texttt{x4\\_contract\\_export\\_rev1.py} under \\texttt{results/rev1\\_audit/x4\\_contract\\_toys/}), and per-query predictions with scores are published in \\texttt{results/rev1\\_audit/per\\_query\\_scores.csv} and \\texttt{predictions.csv}.
"""
letter = letter[:i] + NEW_M3 + letter[j:]
with io.open(REV + "/response_letter_rev1.md", "w", encoding="utf-8", newline="\n") as f:
    f.write(letter)
print("letter OK")

# ---------------- changelog: append M3 entry ----------------
ENTRY = """
## M3 收尾：算法 1 逐行伪代码入稿（2026-11-19）

- 方法节（topo RCA 与 LLM 合成两小节之间）新增算法 1"ClusTopoRCA 固定流水线"（中英同步，`apply_m3_zh/en.py`；中文版补 `algorithm`+`algpseudocode` 宏包），与公开代码逐行对应：载入过滤与逐簇打分 `offline_scorer.py`、跨簇合并与融合 `run_route_ab.py`、单次调用与退出策略 `e2e_pipeline_test.py`。
- 覆盖评审契约清单：① 异常过滤阈值（Telecom 组频次 ≥4；Market 每模态 top-1 组 ≥4 次；Bank 直通）；② 簇选择/跨簇聚合（逐簇独立归一化，簇按记录数降序+标签序平局，首次出现保留）；③ 候选集与因果重纳入（τ=2/1/3 回退 1；top-20 稳健 z 预筛+强制 SLI；无父节点取自身 KPI z；t* 为查询级 SLI 锚点）；④ 单次调用前最终选择（纯 argmax，无近似并列阈值）；⑤ 证据上限（属性 top-4、KPI 画像 top-3、上游邻居 top-3）与截断排序键；⑥ 五类退出策略（无有效簇/无告警/图外节点/无效 JSON/完全并列）。
- 伪代码内容经与源码逐行核对（score_anomalies、fused_rank、semantic_call、detect_inject_time、prefilter_entities、data_profile、upstream_timing）。
- 编译：两版通过（英文 0 错误 0 溢出；中文仅 3 处既有溢出），PDF 中算法块渲染已验证。
"""
with io.open(REV + "/rev1_tex_changelog.md", "a", encoding="utf-8", newline="\n") as f:
    f.write(ENTRY)
print("changelog OK")
