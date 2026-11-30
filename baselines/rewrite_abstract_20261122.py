# -*- coding: utf-8 -*-
"""Rewrite abstracts (four-step structure) in zh and en sources."""
import io

ZH_NEW = ("微服务架构已成为大型企业系统的事实标准，快速而准确的根因分析（RCA）是保障其可靠性的关键。"
"现有方法存在两点不足：传统统计与图分析 AIOps 方法依赖硬编码规则把底层遥测异动桥接到高层故障语义，"
"输出不透明的相似度排名、可解释性不足；LLM 中心式设计则把组件定位、时刻推断与故障分型全部交由模型在原始遥测中自主探索，"
"单故障即消耗数十万 token，且易引发多步推理漂移与骨干敏感性。"
"针对上述不足，本文提出 ClusTopoRCA——一种带受限语言模型的聚类增强拓扑微服务根因分析框架。"
"首先，基于密度的自适应时间聚类把粗粒度查询窗切分为候选故障事件，缓解故障起点不确定并抑制背景噪声；"
"其次，构建融合静态架构先验与运行时异常证据的全局依赖图，"
"以结合时序、拓扑、异常频次与因果一致性假设检验的多维打分模型定位根因组件并确定性锚定发生时刻，"
"其中因果一致性维度完全从运行时数据学习、无需人工设定；"
"最后，把定量证据压缩为约 1.1K token 的结构化提示，将 LLM 聚焦于封闭词表下的故障分型与可解释报告生成。"
"在 OpenRCA 三个基准数据集与四个骨干上的实验表明：ClusTopoRCA 在 \\textit{Bank}（30.15\\%）与 \\textit{Telecom}（37.25\\%）上"
"取得参评方法中的最高总分，token 消耗仅为 RCA-agent 的 0.4--0.7\\%；"
"逐要素消融进一步刻画了 LLM 的价值边界——其增益正比于遥测表象与故障语义的距离，"
"在 \\textit{Bank} 上轻量分类器甚至显著超过本地 8B 模型（36.8\\% 对 19.8\\%，Holm 校正 $p{=}0.038$）。")

EN_NEW = ("Microservice architectures have become the de facto standard for large enterprise systems, "
"and rapid, accurate root cause analysis (RCA) is essential to their reliability. "
"Existing approaches fall short in two ways: statistical and graph-based AIOps methods bridge raw telemetry anomalies "
"to high-level fault semantics only through hard-coded rules, yielding opaque rankings of limited interpretability; "
"LLM-centric designs instead delegate all three answer elements---component, occurrence time, and fault type---to "
"autonomous exploration over raw telemetry, consuming hundreds of thousands of tokens per incident and suffering "
"multi-step reasoning drift and severe sensitivity to backbone substitution. "
"To address these limitations, we propose ClusTopoRCA, a clustering-enhanced topological RCA framework with a scoped language model. "
"First, density-based adaptive temporal clustering partitions the coarse query window into candidate fault events, "
"mitigating onset uncertainty and suppressing background noise. "
"Second, a global dependency graph fusing static architectural priors with runtime anomaly evidence supports "
"a multi-dimensional scorer combining temporal, topological, anomaly-frequency, and causal-consistency hypothesis-testing evidence "
"to localize the root-cause component and deterministically anchor the occurrence time, "
"where the causal-consistency dimension is learned purely from runtime data. "
"Third, the quantitative evidence is compressed into a structured prompt of about 1.1K tokens, "
"restricting the LLM to fault typing within a closed vocabulary and interpretable report generation. "
"Evaluated on three OpenRCA benchmark datasets with four backbones, ClusTopoRCA attains the highest Total among evaluated methods "
"on Bank (30.15\\%) and Telecom (37.25\\%) with 0.4--0.7\\% of the RCA-agent's per-query token consumption; "
"element-wise ablation further characterizes the LLM's value boundary---its gain is proportional to the semantic distance "
"between telemetry observations and the fault vocabulary, and on Bank a lightweight classifier significantly outperforms "
"the local 8B model (36.8\\% vs.\\ 19.8\\%, Holm-corrected $p{=}0.038$).")

def replace_between(s, a, b, n):
    assert s.count(a) == 1, ("start", a[:60], s.count(a))
    ia = s.find(a)
    ib = s.find(b, ia)
    assert ib > 0, ("end", b[:60])
    return s[:ia] + a + n + s[ib + len(b):]

zp = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article-zh.tex"
zs = io.open(zp, encoding="utf-8").read()
a_zh = "微服务 RCA 评测通常要求一次输出"
b_zh = "波动 9.6--21.6 分。"
assert zs.count(a_zh) == 1 and zs.count(b_zh) == 1
ia = zs.find(a_zh); ib = zs.find(b_zh, ia)
zs = zs[:ia] + ZH_NEW + zs[ib + len(b_zh):]
io.open(zp, "w", encoding="utf-8").write(zs)
print("zh abstract replaced")

ep = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article.tex"
es = io.open(ep, encoding="utf-8").read()
a_en = "\\abstract{Benchmarks for microservice root cause analysis"
b_en = "swings the agent baseline by 9.6--21.6 points.}"
assert es.count(a_en) == 1 and es.count(b_en) == 1, (es.count(a_en), es.count(b_en))
ia = es.find(a_en); ib = es.find(b_en, ia)
es = es[:ia] + "\\abstract{" + EN_NEW + "}" + es[ib + len(b_en):]
io.open(ep, "w", encoding="utf-8").write(es)
print("en abstract replaced")
