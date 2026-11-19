#!/usr/bin/env python
"""M3 (rev1): line-by-line pseudocode (Algorithm 1) + contract paragraph, zh tex."""
import io

PATH = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article-zh.tex"

# 1) preamble: add algorithm packages
PRE_ANCHOR = "\\usepackage{tcolorbox}"
PRE_ADD = "\n\\usepackage{algorithm}\n\\usepackage{algpseudocode}"

# 2) algorithm float + contract paragraph after the argmax paragraph
ANCHOR = "优先选出既可能是故障源、又可能造成大范围系统影响的实体。"
ALG = r"""

\begin{algorithm}[t]
\caption{ClusTopoRCA 固定流水线（每条查询恰好一次模型调用）}
\label{alg:pipeline}
\begin{algorithmic}[1]
\Require 查询窗 $[w_s,w_e]$；异常产物 $\mathcal{A}$；依赖图 $\mathcal{G}_{\mathrm{dep}}$；KPI 宽表；故障词表 $V$
\Ensure 答案三元组 $(e^{*},t^{*},r^{*})$ 与解释性报告
\State \textbf{载入过滤：} 按数据集规则过滤 $\mathcal{A}$——\textit{Telecom} 仅保留频次 $\geq 4$ 的 (实体, 属性) 组；\textit{Market} 每模态仅保留频次最高且 $\geq 4$ 次的 (实体, 属性) 组；\textit{Bank} 直接采用检测器异常输出
\State \textbf{时间聚类：} 对记录时间戳执行 DBSCAN（eps $=60$\,s，min\_samples $=3$，按记录计数）得簇 $C_1,\dots,C_k$；噪声记录不参与打分
\ForAll{簇 $C_i$（逐簇独立归一化）}
  \State 浓缩窗 $=[s_i,\, s_i+\mathrm{num}]$：$s_i$ 取簇内第 3 个（\textit{Bank}/\textit{Telecom}）或第 1 个（\textit{Market}）不同异常时刻，num $=4/5/5$ 分钟
  \State 候选 $=\{e:\mathrm{count}(e)\geq\tau\}$，$\tau=2/1/3$（\textit{Bank}/\textit{Telecom}/\textit{Market}）；为空则回退 $\tau{=}1$；仍为空则该簇不产出
  \State 簇内计算并归一化 time/topo/count 三维；图外节点的度与可达数记 0（不排除出候选）
\EndFor
\State \textbf{跨簇合并：} 簇按记录数降序（并列按簇标签序）排列，实体表拼接且首次出现者保留，得确定性的全局实体序
\State \textbf{因果维度（每查询离线缓存）：} SLI 锚点 $t_a$ $=$ 窗内 SLI 稳健 $z\geq3$ 的首分钟（检测失败回退窗中点，不影响 $t^{*}$）；实体预筛 $=$ 窗内最大稳健 $z$ 的 top-20 并强制纳入 SLI 列；PC+RHT 得 $z_e$——无父节点实体取自身 KPI 的 $z$，被重新纳入者无需事件内异常；在查询候选集上 min-max 归一化，无因果分者归一化前记 0
\State \textbf{融合：} $\mathrm{fused}(e)=\dfrac{base(e)+W_{\mathrm{causal}}\cdot norm(e)}{1+W_{\mathrm{causal}}}\cdot component\_weight(e)$，$base$ 权重 \textit{Bank} $(0.3,0.4,0.3)$、\textit{Telecom} $(0.025,0.025,0.95)$、\textit{Market} $(0.1,0.8,0.1)$；$component\_weight$ 仅 \textit{Telecom} 施加（db 1.0 / os 0.9 / docker 0.85）
\State \textbf{最终选择：} 对 $\mathrm{fused}$ 做纯 argmax；完全并列（浮点分差为零）按第 6 步的确定性实体序打破平局；不存在近似并列阈值规则
\State $e^{*}\gets\arg\max_e\;\mathrm{fused}(e)$；\quad $t^{*}\gets e^{*}$ 在窗内的最早异常分钟（候选构造保证 $e^{*}$ 必有异常记录，$t^{*}$ 恒有定义）
\State \textbf{单次调用：} 提示仅含 $e^{*}$、$t^{*}$ 与固定上限的证据——异常属性 top-4（按计数降序）、KPI 画像 top-3 行（$z\geq2$ 过滤，行内为基线中位/窗内最大/$z$/首个 $\geq5\sigma$ 分钟）、上游邻居时序 top-3（按最早异常升序）；温度 0、固定 JSON schema
\State $r^{*}\gets$ 词表约束的故障类型；JSON 抽取或解析失败 $\Rightarrow r^{*}\gets\varnothing$（按错误计分，原始响应留档；传输级重试 $\leq3$ 次，思考开关重试 1 次）
\State \textbf{退出策略：} 全部簇均无候选 $\Rightarrow$ 该查询不产出答案（端到端主实验 0 发生，消融批次的披露见评价指标节）；无 SLI 告警仅使因果锚点回退窗中点
\end{algorithmic}
\end{algorithm}

算法~\ref{alg:pipeline} 与公开实现逐行对应（载入过滤与逐簇打分见 \texttt{offline\_scorer.py}，跨簇合并与融合见 \texttt{run\_route\_ab.py}，单次调用与退出策略见 \texttt{e2e\_pipeline\_test.py}），全部边界行为——无有效簇、无 SLI 告警、图外节点、无效 JSON、完全并列——都有随仓库公开的最小可复现契约示例（多簇、全噪声、无告警、图外节点、近似并列五类玩具用例及其期望输出）。"""

def main():
    with io.open(PATH, encoding="utf-8") as f:
        text = f.read()
    assert text.count(PRE_ANCHOR) == 1, "preamble anchor"
    assert "algpseudocode" not in text, "packages already added"
    text = text.replace(PRE_ANCHOR, PRE_ANCHOR + PRE_ADD, 1)
    assert text.count(ANCHOR) == 1, "body anchor"
    assert "alg:pipeline" not in text, "algorithm already present"
    text = text.replace(ANCHOR, ANCHOR + ALG, 1)
    with io.open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("zh OK")

if __name__ == "__main__":
    main()
