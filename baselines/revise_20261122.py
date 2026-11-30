# -*- coding: utf-8 -*-
"""2026-11-22 审稿意见修订：移动框架图、迁移区别段落、精简评估首段、重写结论。
适用于 /root/shared-nvme/work/agent/OpenRCA/tex/sn-article.tex 与 sn-article-zh.tex。
"""
import re, shutil, sys

TEX = "/root/shared-nvme/work/agent/OpenRCA/tex"


def load(name):
    p = f"{TEX}/{name}"
    with open(p, encoding="utf-8") as f:
        return p, f.read()


def save(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def replace_once(s, old, new, tag):
    n = s.count(old)
    assert n == 1, f"[{tag}] anchor found {n} times (expect 1)"
    return s.replace(old, new)


def replace_span(s, start, end, new, tag, include_end=False):
    i = s.find(start)
    assert i >= 0, f"[{tag}] start anchor not found"
    j = s.find(end, i)
    assert j >= 0, f"[{tag}] end anchor not found"
    if include_end:
        j += len(end)
    return s[:i] + new + s[j:]


def replace_once_flex(s, old, new, tag):
    """允许 old 中空白与实际文件（换行/多空格）不一致。"""
    if s.count(old) == 1:
        return s.replace(old, new)
    pat = re.escape(old)
    pat = re.sub(r"\\\s+", r"\\s+", pat)  # escaped 空白 -> \s+
    ms = list(re.finditer(pat, s))
    assert len(ms) == 1, f"[{tag}] flex anchor matched {len(ms)}"
    return s[:ms[0].start()] + new + s[ms[0].end():]


# ---------------- 英文稿 ----------------
p, en = load("sn-article.tex")
shutil.copy(p, p + ".bak_20261122")

# E1: 把 fig:framework 从引言移到方法部分
m = re.search(r"\n\\begin\{figure\}\[t\]\n    \\centering\n    \\includegraphics\[width=0\.9\\linewidth\]\{0\.framework\.pdf\}.*?\\end\{figure\}\n", en, re.DOTALL)
assert m, "EN figure block not found"
fig_block = m.group(0)
assert en.count("0.framework.pdf") == 1
en = en[:m.start()] + "\n" + en[m.end():]
en = replace_once(en, "\n\\subsection{Problem Formulation}", fig_block + "\n\\subsection{Problem Formulation}", "EN insert figure")

# E2a: 从引言移除 Differences 段落（去掉末两句 accuracy/token，由相关工作处承接）
en = replace_span(en, "\n\\textbf{Differences from prior LLM-based RCA.}", "\n\nThe main contributions of this work", "", "EN remove diff para")
moved_en = (
    "\n\\textbf{Differences from prior LLM-based RCA.} Recent LLM-based RCA systems, such as RCA-agent, "
    "mABC~\\citep{zhang-etal-2024-mabc}, and Flow-of-Action~\\citep{10.1145/3701716.3715225}, share a common "
    "strategy: they let the LLM navigate the telemetry space step by step, with light-weight preprocessing "
    "(script generation, endpoint statistics, or SOP-guided tool calls) in the loop. ClusTopoRCA departs from "
    "that strategy in three ways. (1) \\emph{Explicit fault-event isolation}: temporal clustering partitions "
    "the raw window into candidate fault events before any reasoning, rather than letting the agent sift "
    "through the whole window. (2) \\emph{Localization before generation}: a quantitative scorer fusing a "
    "static topology graph with runtime anomaly awareness and causal-consistency evidence ranks candidate "
    "entities first, so the LLM never searches the full entity space. (3) \\emph{An empirical division of "
    "labor}: each diagnostic element is assigned to the stage best equipped to resolve it: the topological "
    "scorer localizes the component, a deterministic first-anomaly rule infers the failure onset, and the "
    "LLM is reserved strictly for tasks where it exhibits clear empirical advantages---namely, semantic fault "
    "typing and diagnostic report synthesis (Section~\\ref{sec:rq_llm_contribution}).\n"
)
# E2b: 插入相关工作 Agent-based RCA 小节，第二个段落后、表格前
en = replace_once(en, "\n\\begin{table*}\n\\centering\n\\caption{Positioning of ClusTopoRCA",
                  moved_en + "\n\\begin{table*}\n\\centering\n\\caption{Positioning of ClusTopoRCA", "EN insert diff para in RW")
# E2c: 精简表格后段落，避免与移入段落重复
en = replace_span(en, "The essential distinction from prior agentic architectures",
                  "yields no additional accuracy gain.",
                  "The heavy penalties of the navigation-first design are reflected in the extreme token "
                  "consumption documented in Section~\\ref{discussion_cost_analysis} and in the high sensitivity "
                  "of those baselines to backbone model scaling, whereas "
                  "Section~\\ref{sec:rq_llm_contribution} quantitatively evaluates the empirical value of this "
                  "division, including the operational scenarios where model involvement yields no additional "
                  "accuracy gain.", "EN trim RW para", include_end=True)
# 表格后段落承接表格的引用
en = replace_once(en, "settled by the scorer and the anchor. The heavy penalties",
                  "settled by the scorer and the anchor (Table~\\ref{tab:related_comparison}). The heavy penalties",
                  "EN table ref")

# E3: 评估首段只保留研究问题；术语说明移至实验设置
en = replace_once(en,
    "In this section, we conduct a comprehensive empirical evaluation of ClusTopoRCA on three microservice "
    "benchmark datasets with injected faults, evaluated as four partitions: \\textit{Bank}, \\textit{Telecom}, "
    "and the two \\textit{Market} testbeds (\\textit{Market-1} and \\textit{Market-2}, the cb-1 and cb-2 "
    "challenge sets). Throughout the paper, ``three datasets'' refers to the systems and ``four datasets'' to "
    "the evaluation partitions. We formulate six research questions (RQs):",
    "In this section, we conduct a comprehensive empirical evaluation of ClusTopoRCA and formulate six "
    "research questions (RQs):", "EN empirical first para")
en = replace_once(en, "which originate from the AIOps Challenge series AIOps (2018).",
    "which originate from the AIOps Challenge series AIOps (2018).\n\n"
    "The evaluation is organized into four partitions: \\textit{Bank}, \\textit{Telecom}, and the two "
    "\\textit{Market} testbeds (\\textit{Market-1} and \\textit{Market-2}, the cb-1 and cb-2 challenge sets). "
    "Throughout the paper, ``three datasets'' refers to the systems and ``four datasets'' to the evaluation "
    "partitions.", "EN setup partition note")

# E4: 结论去掉消融细节，聚焦方法、有效性、未来工作
en = replace_span(en, "Under a rigorous single-answer evaluation protocol", "Despite these contributions",
    "The framework localizes the root-cause component with the causal-consistency topological scorer, anchors "
    "the occurrence time deterministically to the component's earliest anomaly, and infers the high-level "
    "fault reason with an off-the-shelf LLM, so that each diagnostic element is resolved by the stage best "
    "equipped for it. Under a rigorous single-answer evaluation protocol across three microservice benchmark "
    "datasets with injected faults, ClusTopoRCA achieves the highest total score on \\textit{Bank} (30.15\\%) "
    "and \\textit{Telecom} (37.25\\%) while trailing only on the \\textit{Market} cloud testbeds, all while "
    "consuming 0.4--0.7\\% of the tokens required by the LLM-agent baseline (evaluated across three locally "
    "hosted open-source models on a single commodity GPU and one commercial API backbone). Among the evaluated "
    "methods, both ClusTopoRCA and RCA-agent cover all three answer elements; ClusTopoRCA delivers all three "
    "with a single call per query and achieves 11.76\\%--17.65\\% absolutely-correct rates on three-element "
    "Hard tasks (zero for every RCA-agent backbone). ", "EN conclusion")

save(p, en)
print("EN OK")

# ---------------- 中文版 ----------------
p, zh = load("sn-article-zh.tex")
shutil.copy(p, p + ".bak_20261122")

# Z-E1: 移动框架图
m = re.search(r"\n\\begin\{figure\}\[t\]\n\\centering\n\\includegraphics\[width=0\.92\\linewidth\]\{0\.framework\.pdf\}.*?\\end\{figure\}\n", zh, re.DOTALL)
assert m, "ZH figure block not found"
fig_block = m.group(0)
assert zh.count("0.framework.pdf") == 1
zh = zh[:m.start()] + "\n" + zh[m.end():]
zh = replace_once(zh, "\n\\subsection{问题形式化}", fig_block + "\n\\subsection{问题形式化}", "ZH insert figure")

# Z-E2a: 移除区别段落（去掉末句实验结论，由相关工作承接）
zh = replace_span(zh, "\n\\textbf{与既有 LLM 式 RCA 的区别。}", "\n\n本文的主要贡献如下", "", "ZH remove diff para")
moved_zh = (
    "\n\\textbf{与既有 LLM 式 RCA 的区别。}RCA-agent、mABC~\\citep{r35} 与 Flow-of-Action~\\citep{r36} "
    "共享同一策略：让 LLM 在遥测空间中逐步导航，并在回路中做轻量预处理（脚本生成、端点统计或 "
    "SOP 引导的工具调用）。ClusTopoRCA 与之有三点不同：（1）\\emph{显式事件隔离}：在任何推理之前"
    "先用时间聚类把原始窗口切分为候选故障事件；（2）\\emph{先定位后生成}：以融合静态拓扑图、运行时"
    "异常感知与因果一致性证据的定量打分器先行排序，模型从不搜索整个实体空间；（3）\\emph{可度量的"
    "分工}：每个根因要素都交给可证明擅长它的阶段——打分器定位组件、确定性规则推断发生时刻、模型"
    "只做语义分型与报告生成（第~\\ref{sec:rq_llm_contribution}~节）。\n"
)
zh = replace_once(zh, "\n\\begin{table}[H]\n\\centering\n\\caption{ClusTopoRCA 在 LLM 式 RCA 系统中的定位",
                  moved_zh + "\n\\begin{table}[H]\n\\centering\n\\caption{ClusTopoRCA 在 LLM 式 RCA 系统中的定位",
                  "ZH insert diff para in RW")
# Z-E2c: 精简表后段落
zh = replace_once_flex(zh, "之后才被调用。因此它与上述系统的差别不在工具数量，而在智能在哪里被行使（表~\\ref{tab:related_comparison}）："
                  "在 mABC、Flow-of-Action、RCA-agent 与 RCAgent 中，模型在遥测空间中导航，并在此过程中自行完成归约、"
                  "根因定位与时刻推断；该选择的代价体现在第~\\ref{discussion_cost_analysis}~节的 token 消耗以及这些系统对骨干选择的敏感性上。"
                  "ClusTopoRCA 在任何模型调用之前完成归约与定位，只把一个需要世界知识而非搜索的决定——故障类型——留给模型。"
                  "第~\\ref{sec:rq_llm_contribution}~节度量了这种分工的价值，包括模型一无所获的那些数据集。",
                  "之后才被调用（表~\\ref{tab:related_comparison}）。导航优先设计的代价体现在第~\\ref{discussion_cost_analysis}~节的 "
                  "token 消耗以及这些系统对骨干选择的敏感性上；第~\\ref{sec:rq_llm_contribution}~节度量了这种分工的价值，"
                  "包括模型一无所获的那些数据集。", "ZH trim RW para")

# Z-E3: 评估首段 + 术语说明移位
zh = replace_once_flex(zh,
    "本节在三个微服务基准数据集（真实系统上的故障注入数据，非开放工业生产事故）上对 ClusTopoRCA "
    "展开系统性的实证评估；评估按四个分区进行：\\textit{Bank}、\\textit{Telecom} 与两个 \\textit{Market} "
    "测试床（\\textit{Market-1} 与 \\textit{Market-2}，即 cb-1 与 cb-2 两组挑战赛数据）。下文“三个数据集”"
    "指系统，“四个数据集/分区”指评估分区。我们通过以下六个核心研究问题（RQs）系统评价框架性能：",
    "本节通过以下六个核心研究问题（RQs）系统评价 ClusTopoRCA 的性能：", "ZH empirical first para")
zh = replace_once(zh, "均源自 AIOps 挑战赛系列、在真实部署系统上注入故障所采集的数据。",
    "均源自 AIOps 挑战赛系列、在真实部署系统上注入故障所采集的数据。\n\n"
    "评估按四个分区进行：\\textit{Bank}、\\textit{Telecom} 与两个 \\textit{Market} 测试床"
    "（\\textit{Market-1} 与 \\textit{Market-2}，即 cb-1 与 cb-2 两组挑战赛数据）。"
    "下文“三个数据集”指系统，“四个数据集/分区”指评估分区。", "ZH setup partition note")

# Z-E4: 结论重写（段落为单行，末段用 flex 定位）
zh = replace_span(zh, "在公平的单答案协议下，修正后的 ClusTopoRCA 由因果一致性打分器确定根因组件",
    "\n\n专门的消融实验验证了框架中的分工",
    "框架由因果一致性打分器定位根因组件，把发生时刻确定性地锚定到该组件的首条异常，并由 LLM 判定高层故障原因，"
    "每个诊断要素都由最适合它的阶段完成。在公平的单答案协议下，ClusTopoRCA 在 \\textit{Bank}（30.15\\%）与 "
    "\\textit{Telecom}（37.25\\%）上取得两种方法中最高的总分，仅在 \\textit{Market} 测试床上落后，token 消耗约为 "
    "RCA-agent 的 0.4--0.7\\%，其中三个骨干在单张 GPU 上本地服务、第四个经 API 调用。与经典图方法及 LLM "
    "多智能体系统的比较表明，在参评方法中 ClusTopoRCA 以每查询一次调用完成三要素诊断，并在三要素 Hard 任务上"
    "取得 11.76\\%--17.65\\% 的完全正确率（RCA-agent 各骨干均为 0）。", "ZH conclusion 1")
zh = replace_span(zh, "\n\n专门的消融实验验证了框架中的分工", "\n\n尽管有上述贡献", "", "ZH conclusion ablation para")

save(p, zh)
print("ZH OK")
