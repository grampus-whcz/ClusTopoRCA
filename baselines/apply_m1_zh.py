#!/usr/bin/env python
"""M1 (rev1): formal metric definition + OpenRCA pinned-version disclosure, zh tex."""
import io, sys

PATH = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article-zh.tex"
ANCHOR = "组件定位单独以组件命中@k 报告。"
ADDITION = """

形式化地，记查询 $q$ 要求的要素集合为 $N(q)\\subseteq\\{\\text{组件},\\text{时刻},\\text{原因}\\}$，$m=|N(q)|\\in\\{1,2,3\\}$ 由任务类型决定：task\\_1 至 task\\_7 依次为 $\\{\\text{时刻}\\}$、$\\{\\text{原因}\\}$、$\\{\\text{组件}\\}$、$\\{\\text{时刻},\\text{原因}\\}$、$\\{\\text{时刻},\\text{组件}\\}$、$\\{\\text{组件},\\text{原因}\\}$ 与三要素全集。对每要素 $e\\in N(q)$ 定义命中指示 $h_e(q)\\in\\{0,1\\}$，其中时刻要素的判据为 $|t_{\\text{pred}}-t_{\\text{gt}}|\\leq 60$ 秒；查询得分为 $s(q)=\\frac{1}{m}\\sum_{e\\in N(q)} h_e(q)$。对含 $n_c$ 条产出的配置 $c$：完全正确 $\\mathrm{C}_c=\\frac{|\\{q:\\,s(q)=1\\}|}{n_c}\\times 100\\%$，部分正确 $\\mathrm{P}_c=\\frac{|\\{q:\\,0<s(q)<1\\}|}{n_c}\\times 100\\%$，总分 $\\mathrm{T}_c=\\mathrm{C}_c+\\mathrm{P}_c$。组件定位另以 hit@$k$ 报告，分母口径在每张表注中标明（主表与消融表为全部查询，要素分解表为要求该要素的查询子集）。

\\textbf{评分口径的锁定与对账。}本文的逐查询得分与 OpenRCA 官方评分代码（\\texttt{main/evaluate.py}）的逐查询输出一致。我们锁定的版本为 \\texttt{microsoft/OpenRCA} 仓库 commit \\texttt{04552d3d5693}（2025-02-24；本研究使用的本地副本与该版本逐字节一致），其评分核心为：正则抽取预测三元组、在预测与真值间取最优排列对齐、时刻判据 $\\leq$60 秒、预测故障数与真值不符时该查询得 0 分——在本文的单答案协议下每条查询恰好输出一个三元组，最后一条规则不会被触发。上游 \\texttt{main} 分支此后仅改动汇总层（\\texttt{evaluate.py} 最后于 2026-04-14 被修改，分支 HEAD 为 \\texttt{2a481ae}，2026-10-22）：新增按 \\texttt{row\\_id} 对齐预测文件的排序，并把“部分正确”的汇总改为逐查询得分的均值；逐查询评分核心未变。本文报告的是互斥的完全/部分正确计数口径而非均值口径（均值口径的数值见对账产物的 \\texttt{mean\\_element\\_score} 列）。主表、消融表、路由表与要素表的每一格均由同一冻结预测文件经 \\texttt{baselines/freeze\\_results\\_rev1.py} 自动生成，可逐格溯源到查询 ID、配置与分母（产物位于 \\texttt{results/rev1\\_audit/}：\\texttt{manifest.json}、\\texttt{per\\_query\\_scores.csv}、\\texttt{table\\_data.csv}、\\texttt{audit\\_report.md}），复算值与论文数值全部一致。两处口径细节在此披露：(i) 端到端主实验无查询被静默丢弃（16 个配置文件均满行数），仅个别骨干产生 1--2 条无效模型输出（按 0 分计入）；(ii) 消融批次共 8 个配置各有 1--6 条查询因流水线未产出答案而未写入结果文件，论文报告分母为实际产出数，对账产物同时给出全分母口径（总分差异 $\\leq$0.71 分），两种口径下结论不变。"""

def main():
    with io.open(PATH, encoding="utf-8") as f:
        text = f.read()
    assert text.count(ANCHOR) == 1, "anchor count = %d" % text.count(ANCHOR)
    assert "评分口径的锁定与对账" not in text, "already applied"
    text = text.replace(ANCHOR, ANCHOR + ADDITION)
    with io.open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("zh OK")

if __name__ == "__main__":
    main()
