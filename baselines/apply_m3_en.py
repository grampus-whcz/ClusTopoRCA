#!/usr/bin/env python
"""M3 (rev1): line-by-line pseudocode (Algorithm 1) + contract paragraph, en tex."""
import io

PATH = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article.tex"

ANCHOR = "likely sources of broad system impact."
ALG = r"""

\begin{algorithm}[t]
\caption{The ClusTopoRCA fixed pipeline (exactly one model call per query)}
\label{alg:pipeline}
\begin{algorithmic}[1]
\Require query window $[w_s,w_e]$; anomaly artifacts $\mathcal{A}$; dependency graph $\mathcal{G}_{\mathrm{dep}}$; KPI wide table; fault vocabulary $V$
\Ensure answer triple $(e^{*},t^{*},r^{*})$ and an explanatory report
\State \textbf{Load \& filter:} filter $\mathcal{A}$ by dataset-specific rules---\textit{Telecom} keeps only (entity, attribute) groups occurring $\geq 4$ times; \textit{Market} keeps, per modality, only the most frequent (entity, attribute) group ($\geq 4$ occurrences); \textit{Bank} uses the detector's anomaly output as-is
\State \textbf{Temporal clustering:} run DBSCAN on record timestamps (eps $=60$\,s, min\_samples $=3$, counting records) yielding clusters $C_1,\dots,C_k$; noise records do not enter scoring
\ForAll{clusters $C_i$ (each normalized independently)}
  \State concentration window $=[s_i,\, s_i+\mathrm{num}]$: $s_i$ is the 3rd (\textit{Bank}/\textit{Telecom}) or 1st (\textit{Market}) distinct anomalous minute in the cluster; num $=4/5/5$ minutes
  \State candidates $=\{e:\mathrm{count}(e)\geq\tau\}$, $\tau=2/1/3$ (\textit{Bank}/\textit{Telecom}/\textit{Market}); if empty, fall back to $\tau{=}1$; if still empty, the cluster yields nothing
  \State compute and normalize the time/topo/count dimensions within the cluster; out-of-graph nodes receive degree and reachability 0 (they are not excluded)
\EndFor
\State \textbf{Cross-cluster merge:} order clusters by record count descending (ties by cluster-label order), concatenate entity lists keeping first occurrences, yielding a deterministic global entity order
\State \textbf{Causal dimension (per-query offline cache):} SLI anchor $t_a$ $=$ first in-window minute with robust SLI $z\geq3$ (fallback: window midpoint; does not affect $t^{*}$); entity prefilter $=$ top-20 by maximal robust $z$ in the window, with the SLI column forced in; PC+RHT yields $z_e$---parentless entities use their own KPI $z$, and re-included entities need no in-event anomaly; min-max normalize over the query's candidate set, missing scores counted as 0 before normalization
\State \textbf{Fusion:} $\mathrm{fused}(e)=\dfrac{base(e)+W_{\mathrm{causal}}\cdot norm(e)}{1+W_{\mathrm{causal}}}\cdot component\_weight(e)$, with $base$ weights $(0.3,0.4,0.3)$ on \textit{Bank}, $(0.025,0.025,0.95)$ on \textit{Telecom}, $(0.1,0.8,0.1)$ on \textit{Market}; $component\_weight$ applies only on \textit{Telecom} (db 1.0 / os 0.9 / docker 0.85)
\State \textbf{Final selection:} pure argmax over $\mathrm{fused}$; exact ties (zero float difference) are broken by the deterministic entity order of step 6; no near-tie margin rule exists
\State $e^{*}\gets\arg\max_e\;\mathrm{fused}(e)$; \quad $t^{*}\gets$ earliest anomaly minute of $e^{*}$ in the window (candidate construction guarantees $e^{*}$ has anomaly records, so $t^{*}$ is always defined)
\State \textbf{Single call:} the prompt contains only $e^{*}$, $t^{*}$ and capped evidence---top-4 anomalous attributes (by count), a top-3-line KPI profile (filtered at $z\geq2$; each line: baseline median / window max / $z$ / first $\geq5\sigma$ minute), and upstream-neighbor timing for the top-3 (by earliest anomaly); temperature 0, fixed JSON schema
\State $r^{*}\gets$ vocabulary-constrained fault type; JSON extraction or parse failure $\Rightarrow r^{*}\gets\varnothing$ (scored as wrong; raw response archived; up to 3 transport-level retries plus one thinking-switch retry)
\State \textbf{Exit policies:} no valid cluster (all clusters without candidates) $\Rightarrow$ the query produces no answer (zero occurrences in the end-to-end main experiments; the ablation-batch disclosure is in the Metrics section); a missing SLI alert only falls the causal anchor back to the window midpoint
\end{algorithmic}
\end{algorithm}

Algorithm~\ref{alg:pipeline} corresponds line-by-line to the public implementation (loading/filtering and per-cluster scoring in \texttt{offline\_scorer.py}, cross-cluster merge and fusion in \texttt{run\_route\_ab.py}, single call and exit policies in \texttt{e2e\_pipeline\_test.py}); every boundary behavior---no valid cluster, no SLI alert, out-of-graph node, invalid JSON, exact ties---has a minimal reproducible contract example (multi-cluster, all-noise, no-alert, out-of-graph, near-tie toy cases with expected outputs) shipped with the repository."""

def main():
    with io.open(PATH, encoding="utf-8") as f:
        text = f.read()
    assert text.count(ANCHOR) == 1, "body anchor"
    assert "alg:pipeline" not in text, "algorithm already present"
    text = text.replace(ANCHOR, ANCHOR + ALG, 1)
    with io.open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("en OK")

if __name__ == "__main__":
    main()
