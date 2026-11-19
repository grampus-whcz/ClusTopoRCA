# X11 离线统计增强报告（rev1, M7）：exact McNemar + Holm 校正 + 非劣效检验

日期：2026-11-18
数据源：X7 干净消融（`x7_paired_stats.csv`）、X8 CIRCA 组合基线（逐查询重组 + 冻结文件交叉验证）、X9 LLM-selected（逐查询重组）。**0 次新 LLM 调用。**
产物：`rev1_audit/x11_exact_stats.csv`（31 行，全部配对检验）、`x11_exact_stats_rev1.py`（可复跑）。

## 方法

- **精确 McNemar**（双侧二项式，替代原渐近卡方）：p = min(1, 2·BinomCDF(min(b,c); b+c, ½))。
- **Holm-Bonferroni** 校正：X7 家族每数据集 5 个检验；X8 家族每数据集 2 个检验（组件命中 + 联合 C）；X9 单检验。
- **配对差值精确条件 CI**：d = (c−b)/N，对 θ = c/(b+c) 做 Clopper-Pearson 区间再线性变换。
- **非劣效检验**：界值 δ = 5 pp（hit@1）；CI 下界 > −δ 判 non-inferior，上界 < −δ 判 INFERIOR，其余 inconclusive。
- **交叉验证**：X8/X9 的 b/c 从逐查询 jsonl 用冻结主结果文件重算，边际命中数与 X8/X9 摘要完全一致（`marginals_match=True`，冻结键 0 缺失）。**重要发现：X8/X9 摘要里的 mcnemar_b/c 是联合 C 指标的 Discordance，组件命中指标的 b/c 需重组**（Bank X8：组件 7/3 vs 联合 3/2；X9：组件 10/32 vs 联合 5/15）。

## 关键结论（对论文的直接影响）

### 1. X9 LLM-selected 在组件命中上显著优于打分器 top-1（结论大幅强化）
组件指标：b=10, c=32, n=136，**精确 p = 0.00094**（Holm 同），d = **+16.2 pp**，95% CI **[+6.5, +23.4]**。
原摘要（联合 C：p=0.041）大幅低估。论文可明确写："将固定 top-5 候选交给 LLM 选择，组件命中相对打分器 top-1 提升 16.2 pp（95% CI 6.5–23.4，exact McNemar p<0.001），证明打分器的单点决策是流水线弱环"。

### 2. X7 Bank 因果维度贡献：显著性成立且更强
full vs wo_causal（Bank）：b=30, c=6，精确 p = 0.00007，Holm 校正后 **p = 0.00035**，d = −17.6 pp，CI [−23.1, −9.1]，判定 INFERIOR——移除因果维度显著伤害 Bank，这是全文最硬的一条消融结论。

### 3. X7 Market-2 wo_causal：渐近检验的显著性在校正后消失（必须修改表述）
原渐近 p = 0.0327 → 精确 p = 0.0654，Holm 后 **p = 0.327**，inconclusive。
论文不能再写"因果维度在 Market-2 上显著"，应改为"方向一致但未达显著（校正后 p=0.33）"。

### 4. X7 Telecom wo_causal：无差异（b=6, c=7, p=1.0）
与 heuristic-only > full 的现象一致——Telecom 上因果/启发式证据基本等价，论文须如实呈现。

### 5. X7 其余移除项：全部 non-inferior（δ=5pp）
wo_topo / wo_count / wo_time / causal_only 在四数据集上 CI 下界均 > −5 pp。即：移除任一时间/拓扑/频次维度不伤 hit@1 超过 5 pp；causal_only≈full 同样成立。

### 6. X8 CIRCA 组合基线：与 Full 无显著差异（组件指标四数据集 p ∈ [0.11, 0.48]）
- Bank：d = −2.9 pp，CI [−6.4, +2.2]，p = 0.34 → inconclusive（窄于 5pp 界值，可写"statistically indistinguishable, −2.9 pp [−6.4, 2.2]"）。
- Market-1：d = +8.6 pp，p = 0.11，**non-inferior（CIRCA 不差于 Full）**，与 X8 原始结论一致。
- Telecom：d = −5.9 pp，p = 0.375，inconclusive。
- Market-2：d = +5.1 pp，p = 0.48，inconclusive。
论文表述建议："在统一锚点与统一 LLM 条件下，CIRCA 组件替换与 Full 无显著差异（四数据集 exact McNemar p ≥ 0.11），融合打分器的作用是将组件选择稳定在 top-1 而非提升联合命中率"。

## 对 M7 的回应定位

- 非显著性误读：全部 31 个检验换成 exact McNemar + Holm，审稿人无法再质疑卡方近似或小样本。
- 统计增强（原 X11 计划中的 3×136 次重复运行项）仍属可选项：当前逐请求温度=0 缓存结果已给出去处；若评审坚持要重复运行方差，再跑 2 个额外批次即可（需 LLM）。
- X12（同证据分类基线 + 混淆矩阵）未做，维持遗留取舍。

## 表：X7 家族校正前后对照（每数据集 5 检验 Holm）

| dataset | comparison | b | c | 渐近 p（原） | 精确 p | Holm p | 判定 |
|---|---|---|---|---|---|---|---|
| Bank | wo_causal | 30 | 6 | 0.0000 | 0.00007 | **0.00035** | INFERIOR |
| Bank | causal_only | 3 | 0 | 0.125 | 0.25 | 1.0 | non-inferior |
| Bank | wo_topo | 2 | 0 | 0.25 | 0.50 | 1.0 | non-inferior |
| Bank | wo_count | 2 | 0 | 0.25 | 0.50 | 1.0 | non-inferior |
| Bank | wo_time | 1 | 0 | 0.5 | 1.0 | 1.0 | non-inferior |
| Market-2 | wo_causal | 9 | 2 | 0.0327 | 0.0654 | 0.327 | inconclusive |
| Telecom | wo_causal | 6 | 7 | 0.5 | 1.0 | 1.0 | inconclusive（方向相反） |
| 其余 13 项 | — | ≤1 | 0 | ≥0.25 | ≥0.5 | 1.0 | non-inferior |
