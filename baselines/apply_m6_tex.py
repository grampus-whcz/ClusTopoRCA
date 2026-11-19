#!/usr/bin/env python
"""M6 (rev1): rename 'w/o topo' -> 'w/o scorer' with accurate semantics, zh+en."""
import io

ZH = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article-zh.tex"
EN = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article.tex"

ZH_REPS = [
    # caption: rename + clarify semantics + pointer to drop_topo
    ("\\emph{w/o topo} 去掉打分器排序，让模型从同样的候选证据中选择组件，时间锚点与原因任务不变。hit@1 列为组件定位精度：前两行的组件由打分器产生，因而与模型无关、四行共享；w/o topo 行的组件由模型选择，该列给出跨骨干的区间。",
     "\\emph{w/o scorer} 移除整个定量打分器（四个排序维度全部停用），组件改由模型从同样的候选证据中选择，时间锚点与原因任务不变——该变体隔离的是“打分器 \\emph{vs.}\\ 模型选组件”的整体决策差异，而非单独的拓扑维度；仅隔离拓扑维度（$W_{\\text{topo}}{=}0$、候选构造与其余维度不变）的变体见表~\\ref{tab:topo_variants} 的 drop\\_topo 行。hit@1 列为组件定位精度：前两行的组件由打分器产生，因而与模型无关、四行共享；w/o scorer 行的组件由模型选择，该列给出跨骨干的区间。"),
    # table row label
    ("去掉拓扑排序   & 0.059--0.081$^{\\dagger}$",
     "去掉打分器     & 0.059--0.081$^{\\dagger}$"),
    # RQ3 body
    ("在四个骨干上，去掉拓扑阶段都是破坏性更大的改动。",
     "在四个骨干上，去掉打分器、让模型直接选组件是破坏性更大的改动。"),
    # RQ3 answer box
    ("去掉拓扑排序损失 11 至 19 分总分",
     "去掉打分器排序损失 11 至 19 分总分"),
]

EN_REPS = [
    ("\\emph{w/o topo} removes the scorer's ranking and lets the LLM choose the component from the same candidate evidence, with the time anchor and the reason task unchanged.",
     "\\emph{w/o scorer} removes the entire quantitative scorer (all four ranking dimensions) and lets the LLM choose the component from the same candidate evidence, with the time anchor and the reason task unchanged---this variant isolates ``scorer vs.\\ model component selection'' rather than the topology dimension alone; the topology-only ablation ($W_{\\text{topo}}{=}0$, with candidate construction and the other dimensions unchanged) is the \\emph{drop\\_topo} row of Table~\\ref{tab:topo_variants}."),
    ("in the w/o-topo row the model chooses the component",
     "in the w/o-scorer row the model chooses the component"),
    ("w/o topo       & 0.059--0.081$^{\\dagger}$",
     "w/o scorer     & 0.059--0.081$^{\\dagger}$"),
    ("Removing the topological stage is the more damaging change on every backbone.",
     "Removing the scorer (so that the model chooses the component directly) is the more damaging change on every backbone."),
    ("Removing the topological ranking costs 11 to 19 points",
     "Removing the scorer's ranking costs 11 to 19 points"),
]

def apply(path, reps, tag):
    with io.open(path, encoding="utf-8") as f:
        text = f.read()
    for old, new in reps:
        assert text.count(old) == 1, "[%s] count=%d: %s" % (tag, text.count(old), old[:60])
        text = text.replace(old, new)
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(tag, "OK")

apply(ZH, ZH_REPS, "zh")
apply(EN, EN_REPS, "en")
