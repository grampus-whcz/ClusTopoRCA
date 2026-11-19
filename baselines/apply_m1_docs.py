#!/usr/bin/env python
"""M1 (rev1) closure: rewrite response-letter M1 section + append changelog entry."""
import io

REV = "/root/shared-nvme/work/agent/OpenRCA/reviews/review_2026-11-17"

# ---------------- response letter: replace M1 section ----------------
with io.open(REV + "/response_letter_rev1.md", encoding="utf-8") as f:
    letter = f.read()

OLD_START = "## M1｜评分口径与结果来源"
OLD_END = "\n---\n"
i = letter.index(OLD_START)
j = letter.index(OLD_END, i)

NEW_M1 = """## M1｜评分口径与结果来源

**中文导读：** 30 项更正清单中凡属算术/表述层面的问题已全部更正（分母口径、批次差异 −1.26/+1.47、跨骨干极值等，台账第 12–16、19、21 项）。本轮（11-19）进一步完成两项原列为边界的工作：① Metrics 节给出 C/P/T 的完整数学定义（要素集合 N(q)、逐要素命中指示、查询得分 s(q)、配置级聚合公式、各表分母口径）；② 锁定 OpenRCA 评分代码版本并逐字节比对——本地副本与 \\texttt{microsoft/OpenRCA} commit \\texttt{04552d3d5693}（2025-02-24）逐字节一致，上游 main 此后仅改动汇总层（row\\_id 对齐排序、"Partial Accuracy"改为逐查询得分均值），逐查询评分核心未变；并披露两处口径细节（主实验零静默丢弃、消融批次 1–6 条未产出查询按实际产出数为分母、全分母口径差异 ≤0.71 分）。全部主表/消融表/路由表/要素表已由单冻结预测文件经 \\texttt{freeze\\_results\\_rev1.py} 自动复算（\\texttt{results/rev1\\_audit/}），逐格溯源到查询 ID 与配置，复算值与论文数值全部一致。

**Response.**

We have corrected every arithmetic or wording-level inconsistency identified in the confirmed-corrections list: denominators are now explicitly stated for the element-level table (71/23/41/45 for component, 78/31/40/36 for time, 78/33/40/48 for reason vs. 136/51/70/78 for the full query set), cross-backbone spreads are reported separately (Full 1.40 pp, w/o clustering 4.82 pp, w/o scorer 6.62 pp), the Qwen3-8B and GLM batch deviations are stated as −1.26 pp and +1.47 pp, and the w/o-topo range is unified to 0.059–0.081. The Metrics section now gives the complete mathematical definition of our scoring: for a query $q$ with required-element set $N(q)$ ($m=|N(q)|\\in\\{1,2,3\\}$ by task type) and per-element hit indicators $h_e(q)$ (time passes iff $|t_{\\text{pred}}-t_{\\text{gt}}|\\leq 60$ s), the per-query score is $s(q)=\\frac{1}{m}\\sum_{e\\in N(q)} h_e(q)$, and Absolutely/Partially Correct/Total are the fractions of queries with $s(q)=1$, $0<s(q)<1$, and $s(q)>0$, respectively.

**Version pinning and reconciliation.** We pin the official OpenRCA scoring code at \\texttt{microsoft/OpenRCA} commit \\texttt{04552d3d5693} (2025-02-24) and confirm our local copy is byte-identical to it. Since that snapshot, upstream \\texttt{main} (\\texttt{evaluate.py} last modified 2026-04-14, branch HEAD \\texttt{2a481ae} of 2026-10-22) changed only the aggregation layer---a \\texttt{row\\_id} alignment sort and redefining the ``Partial Accuracy'' aggregate as the mean of per-query scores; the per-query scoring core (regex extraction, best-permutation alignment, the 60-second time criterion, zero score on count mismatch) is unchanged, and under our single-answer protocol the count-mismatch rule never fires. Our reported C/P/T counts are computed from the same frozen prediction files by \\texttt{baselines/freeze\\_results\\_rev1.py}; every cell of the main, ablation, routing, and element tables is regenerated and traceable to query IDs, configuration, and denominator (artifacts in \\texttt{results/rev1\\_audit/}: \\texttt{manifest.json}, \\texttt{per\\_query\\_scores.csv}, \\texttt{table\\_data.csv}, \\texttt{audit\\_report.md}), and all recomputed values match the paper. Two accounting details are disclosed in the Metrics section: (i) no query was silently dropped in the end-to-end main experiments (all 16 configuration files are full-row), with only 1--2 invalid model outputs on individual backbones counted as zero; (ii) in the ablation batch, 8 configurations each missed 1--6 queries whose pipeline produced no answer, and the paper reports denominators of actually produced queries; the reconciliation artifacts also provide full-denominator values (Total differs by $\\leq$0.71 points), under which all conclusions are unchanged.
"""
letter = letter[:i] + NEW_M1 + letter[j:]
# fix stale changelog path reference
letter = letter.replace("对应修改台账：`tex/rev1_tex_changelog.md`",
                        "对应修改台账：`reviews/review_2026-11-17/rev1_tex_changelog.md`")
with io.open(REV + "/response_letter_rev1.md", "w", encoding="utf-8", newline="\n") as f:
    f.write(letter)
print("letter OK")

# ---------------- changelog: append M1 entry ----------------
ENTRY = """
## M1 收尾：评分口径数学定义 + 版本锁定与单文件对账（2026-11-19）

- **数学定义入稿**（中英同步，`apply_m1_zh/en.py`）：Metrics 节新增形式化定义——查询 $q$ 的要素集合 $N(q)$（task_1–task_7 分别为时刻/原因/组件/时刻+原因/时刻+组件/组件+原因/三要素）、逐要素命中指示 $h_e(q)$（时刻判据 ≤60 s）、查询得分 $s(q)=\\frac{1}{m}\\sum h_e$、配置级 C/P/T 聚合公式、各表分母口径声明。
- **版本锁定**：本地 `main/evaluate.py` 与 `microsoft/OpenRCA` commit `04552d3d5693`（2025-02-24）逐字节一致（GitHub API 拉取三个历史版本逐一哈希比对确认）；上游 main（HEAD `2a481ae`，2026-10-22；evaluate.py 最后修改 `c1bd4af`，2026-04-14）此后仅改汇总层：row_id 对齐排序 + "Partial Accuracy"改为逐查询得分均值；逐查询评分核心（正则抽取、最优排列对齐、60 s 判据、预测数不符判 0）未变。单答案协议下"预测故障数参与评分"规则不会触发，已在文中披露。
- **单文件对账**：`baselines/freeze_results_rev1.py` 从冻结 jsonl 自动复算主表（16 配置）、消融表（12 配置）、路由表、要素表与 RCA-agent 行（`results/rev1_audit/`：manifest.json、predictions.csv、per_query_scores.csv、table_data.csv、audit_report.md），逐格溯源查询 ID/配置/分母；**复算值与论文数值全部一致**。
- **口径披露**：(i) 端到端主实验零静默丢弃（16 文件均满行数），个别骨干 1–2 条无效输出按 0 分计入；(ii) 消融批次 8 个配置各缺 1–6 条未产出查询，论文分母=实际产出数，对账产物同时给全分母口径（总分差异 ≤0.71 分），结论不变。
- 编译：两版通过，无新增警告（英文仅既有 underfull；中文仅 3 处既有溢出）。
"""
with io.open(REV + "/rev1_tex_changelog.md", "a", encoding="utf-8", newline="\n") as f:
    f.write(ENTRY)
print("changelog OK")
