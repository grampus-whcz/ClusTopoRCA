#!/usr/bin/env python
"""M6 (rev1) closure: rewrite response-letter M6 section + append changelog entry."""
import io

REV = "/root/shared-nvme/work/agent/OpenRCA/reviews/review_2026-11-17"

with io.open(REV + "/response_letter_rev1.md", encoding="utf-8") as f:
    letter = f.read()

OLD = "**中文导读：** 这是本轮补实验最多的一条：X7 干净消融（wo_causal 0.0956 vs causal_only 0.250，对称图景）、X9 LLM 选候选（0.272→0.427，p=0.00094，说明弱环在单点决策而非\"LLM 全面更差\"）、X18 聚类策略变体。剩余问题：w/o topo 未按建议更名（见下）。"
NEW = "**中文导读：** 这是本轮补实验最多的一条：X7 干净消融（wo_causal 0.0956 vs causal_only 0.250，对称图景）、X9 LLM 选候选（0.272→0.427，p=0.00094，说明弱环在单点决策而非\"LLM 全面更差\"）、X18 聚类策略变体。命名问题已按建议解决（11-19）：消融表中的 w/o topo 更名为 \\emph{w/o scorer}——该变体实际移除整个定量打分器（四个排序维度全部停用、组件改由模型选择），新名称如实反映其语义；真正的\"仅去拓扑\"变体（$W_{\\text{topo}}{=}0$、候选构造与其余维度不变）即表~\\ref{tab:topo_variants} 的 drop\\_topo 行，已在消融表注中互相指引。RQ3 正文两处表述同步更名（\"去掉拓扑阶段\"→\"去掉打分器、让模型直接选组件\"；\"去掉拓扑排序损失\"→\"去掉打分器排序损失\"）。"
assert letter.count(OLD) == 1
letter = letter.replace(OLD, NEW)

# append an English bullet at the end of the M6 Response (after the X18 bullet, before the next --- section)
marker = "Topology-aware clustering is statistically indistinguishable from the deployed density-based clustering (all $p\\geq0.31$)."
if marker in letter:
    add = marker + "\n- **Renaming (done).** The ablation variant previously labeled ``w/o topo'' is renamed \\emph{w/o scorer}: it removes the entire quantitative scorer (all four ranking dimensions; the LLM then chooses the component from the same candidate evidence), so the new name states exactly what the variant does. The genuine topology-only ablation ($W_{\\text{topo}}{=}0$, candidate construction and the other dimensions unchanged) already exists as the \\emph{drop\\_topo} row of Table~\\ref{tab:topo_variants} ($-1.5$ points on \\textit{Bank}, $-1.3$ on \\textit{Market-2}, no change elsewhere), and the two tables now cross-reference each other. Two sentences in the RQ3 text are reworded accordingly."
    letter = letter.replace(marker, add)
else:
    # fallback: append to the M6 section end
    sec_start = letter.index("## M6")
    sec_end = letter.index("\n---\n", sec_start)
    letter = letter[:sec_end] + "\n- **Renaming (done).** The ablation variant previously labeled ``w/o topo'' is renamed \\emph{w/o scorer}: it removes the entire quantitative scorer (all four ranking dimensions; the LLM then chooses the component from the same candidate evidence). The genuine topology-only ablation ($W_{\\text{topo}}{=}0$) already exists as the \\emph{drop\\_topo} row of Table~\\ref{tab:topo_variants}, and the two tables now cross-reference each other.\n" + letter[sec_end:]

with io.open(REV + "/response_letter_rev1.md", "w", encoding="utf-8", newline="\n") as f:
    f.write(letter)
print("letter OK")

ENTRY = """
## M6 收尾：消融变体更名 w/o topo → w/o scorer（2026-11-19）

- 更名动机（评审）：w/o topo 实际移除整个四维打分器并改变组件决策者，差异不能归因于拓扑维度单独的贡献。
- 论文修改（中英同步，`apply_m6_tex.py`）：消融表（`tab:ablation`）行标签与表注、RQ3 正文两处（"去掉拓扑阶段"→"去掉打分器、让模型直接选组件"；"去掉拓扑排序损失"→"去掉打分器排序损失"）统一更名；表注新增语义澄清（隔离的是"打分器 vs. 模型选组件"的整体决策差异）并与真正的仅拓扑消融互相指引：`tab:topo_variants` 的 `drop_topo` 行（$W_{\\text{topo}}{=}0$、候选构造与其余维度不变：Bank −1.5 分、Market-2 −1.3 分、其余不变）。
- 验证：两版 tex 旧提法（w/o topo / 去掉拓扑排序 / 去掉拓扑阶段）清零；编译通过（英文 0 错误 0 溢出；中文 0 错误）。
"""
with io.open(REV + "/rev1_tex_changelog.md", "a", encoding="utf-8", newline="\n") as f:
    f.write(ENTRY)
print("changelog OK")
