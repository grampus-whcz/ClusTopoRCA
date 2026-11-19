#!/usr/bin/env python
"""M1 (rev1): formal metric definition + OpenRCA pinned-version disclosure, en tex."""
import io, sys

PATH = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article.tex"
ANCHOR = "and component localization is reported separately as component hit@k."
ADDITION = """

Formally, let $N(q)\\subseteq\\{\\text{component},\\text{time},\\text{reason}\\}$ be the set of elements required by query $q$, with $m=|N(q)|\\in\\{1,2,3\\}$ fixed by the task type: task\\_1 through task\\_7 require $\\{\\text{time}\\}$, $\\{\\text{reason}\\}$, $\\{\\text{component}\\}$, $\\{\\text{time},\\text{reason}\\}$, $\\{\\text{time},\\text{component}\\}$, $\\{\\text{component},\\text{reason}\\}$, and all three elements, respectively. For each element $e\\in N(q)$ the per-element hit indicator is $h_e(q)\\in\\{0,1\\}$, where the time element passes iff $|t_{\\text{pred}}-t_{\\text{gt}}|\\leq 60$ seconds; the per-query score is $s(q)=\\frac{1}{m}\\sum_{e\\in N(q)} h_e(q)$. For a configuration $c$ with $n_c$ produced queries: Absolutely Correct $\\mathrm{C}_c=\\frac{|\\{q:\\,s(q)=1\\}|}{n_c}\\times 100\\%$, Partial Correct $\\mathrm{P}_c=\\frac{|\\{q:\\,0<s(q)<1\\}|}{n_c}\\times 100\\%$, and Total $\\mathrm{T}_c=\\mathrm{C}_c+\\mathrm{P}_c$. Component localization is reported separately as hit@$k$, with the denominator stated in each table note (all queries for the main and ablation tables; the element-requiring subset for the element-decomposition table).

\\textbf{Pinned scoring protocol and result reconciliation.} Our per-query score coincides with the per-query output of the official OpenRCA scoring code (\\texttt{main/evaluate.py}). We pin \\texttt{microsoft/OpenRCA} at commit \\texttt{04552d3d5693} (2025-02-24; the local copy used in this study is byte-identical to that version). Its scoring core is: regex extraction of predicted triples, best-permutation alignment between predictions and ground truth, a $\\leq$60-second time criterion, and a zero score whenever the predicted number of root causes differs from ground truth---under our single-answer protocol each query emits exactly one triple, so the last rule never fires. Since our snapshot, upstream \\texttt{main} has modified only the aggregation layer (\\texttt{evaluate.py} was last touched on 2026-04-14; branch HEAD \\texttt{2a481ae}, 2026-10-22): it adds a \\texttt{row\\_id}-based alignment sort and redefines the ``Partial Accuracy'' aggregate as the mean of per-query scores; the per-query scoring core is unchanged. We report the mutually exclusive Absolutely/Partially Correct counts rather than the mean-score aggregate (mean-score values appear in the reconciliation artifacts as the \\texttt{mean\\_element\\_score} column). Every cell of the main, ablation, routing, and element tables is regenerated from a single frozen set of prediction files by \\texttt{baselines/freeze\\_results\\_rev1.py}, and is traceable to the query IDs, configuration, and denominator (artifacts in \\texttt{results/rev1\\_audit/}: \\texttt{manifest.json}, \\texttt{per\\_query\\_scores.csv}, \\texttt{table\\_data.csv}, \\texttt{audit\\_report.md}); all recomputed values match the paper. Two accounting details are disclosed: (i) no query was silently dropped in the end-to-end main experiments (all 16 configuration files have full row counts), with only 1--2 invalid model outputs on individual backbones (counted as zero score); (ii) in the ablation batch, 8 configurations each missed 1--6 queries whose pipeline produced no answer, and the paper reports denominators of actually produced queries; the reconciliation artifacts also provide full-denominator values (Total differs by $\\leq$0.71 points), under which all conclusions are unchanged."""

def main():
    with io.open(PATH, encoding="utf-8") as f:
        text = f.read()
    assert text.count(ANCHOR) == 1, "anchor count = %d" % text.count(ANCHOR)
    assert "Pinned scoring protocol" not in text, "already applied"
    text = text.replace(ANCHOR, ANCHOR + ADDITION)
    with io.open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("en OK")

if __name__ == "__main__":
    main()
