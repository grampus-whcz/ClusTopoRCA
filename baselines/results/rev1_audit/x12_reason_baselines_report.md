# X12 同证据分类基线报告（rev1, M8/E6）

日期：2026-11-18
问题：在**完全相同的结构化证据块**上，轻量分类器能否达到 LLM 的故障类型判定水平？——分离"换生成者"与"加输入信息"两个因素。

## 设置

- **证据块与 LLM 提示词逐项对齐**：实体（scorer top-1 或 GT）、top-4 异常属性×计数、KPI 画像（z 值 top-3 + KPI 个数）、上游邻居（one-hot + 领先分钟数）、确定性锚定时刻。
- **基线（仅用开发集训练/标定）**：majority（开发集多数类）、rules（可审查朴素贝叶斯属性→词表规则，全量导出 `x12_rules_dump.csv`）、logistic（多项 LR）、gbdt（HGBT）。开发集：Bank 30 / Telecom 5 / Market-1 22 条；**Market-2 无开发集**（X2 已查明），用分层 5 折 CV 并标注。
- **三条件**：pred = scorer top-1 实体（部署口径）；correct_pred = top-1 正确的子集；oracle = 喂 GT 组件（oracle 分析，不参与部署排名）。
- **LLM 参照**：冻结 Qwen3-8B 端到端运行在同一批查询上的 reason 准确率。oracle 条件下的 LLM 行为需新增调用，本实验未测（遗留）。
- 产物：`results/reason_baselines.csv`、`rev1_audit/x12_predictions.csv`（逐查询预测，含 LLM 命中）、`x12_confusion_long.csv`、`x12_perclass_recall.csv`、`x12_rules_dump.csv`、证据缓存 `x12_evidence_cache_*.pkl`。

## 主结果（pred 条件，部署口径；accuracy = reason 命中率）

| dataset | majority | rules | logistic | gbdt | LLM(Qwen3-8B) | 最优基线 − LLM |
|---|---|---|---|---|---|---|
| Bank (n=106) | 25.5 | 31.1 | **36.8** | 25.5 | 19.8 | **+17.0 pp** |
| Telecom (n=46) | 13.0 | **41.3** | 26.1 | 39.1 | 43.5 | −2.2 pp |
| Market-1 (n=48) | 12.5 | 10.4 | 4.2 | 10.4 | **12.5** | −2.1 pp |
| Market-2 (n=78, CV) | 11.5 | 12.8 | 16.7 | **18.0** | 5.1 | **+12.8 pp** |

## 逐查询配对 exact McNemar（基线 vs LLM，pred 条件；Holm 按数据集 4 检验校正）

| dataset | 对比 | b (LLM 对基线错) | c (基线 对 LLM 错) | exact p | Holm p | 结论 |
|---|---|---|---|---|---|---|
| Bank | logistic vs LLM | 13 | 31 | 0.0096 | **0.0384** | **logistic 显著优于 LLM** |
| Bank | rules vs LLM | 8 | 20 | 0.0357 | 0.1428 | 名义显著，校正后不显著 |
| Bank | majority/gbdt vs LLM | 6 | 12 | 0.2379 | 0.4758 | 无差异 |
| Telecom | LLM vs majority | 19 | 5 | 0.0066 | **0.0264** | **LLM 显著优于 majority** |
| Telecom | rules vs LLM | 2 | 1 | 1.0 | 1.0 | 无差异 |
| Telecom | LLM vs logistic | 11 | 3 | 0.0574 | 0.1148 | LLM 名义占优 |
| Market-2 | gbdt vs LLM | 4 | 14 | 0.0309 | 0.1236 | 名义显著，校正后不显著 |
| Market-2 | logistic vs LLM | 3 | 12 | 0.0352 | 0.1236 | 同上 |
| Market-1 | 全部 | ≤6 | ≤6 | ≥0.22 | — | 无差异（全体近零性能） |

## oracle 条件（喂 GT 组件的上限分析）

| dataset | rules | logistic | gbdt |
|---|---|---|---|
| Bank | 52.8 | **52.8** | 25.5 |
| Telecom | 39.1 | **45.7** | 39.1 |
| Market-1 | 10.4 | **16.7** | 10.4 |
| Market-2 (CV) | 24.4 | 20.5 | **26.9** |

oracle vs pred 提升（Bank logistic +16.0 pp、Telecom LR +19.6 pp、Market-2 gbdt +9.0 pp）量化了**组件错误对原因判定的拖累**：原因判定的瓶颈首先是组件召回（与 X3 污染实验、X8 结论互相印证）。

## 混淆矩阵要点（pred 条件）

- Bank：LLM 误判分散且偏向少数类；logistic 对 majority 类 recall 更高，macro-F1 0.255 vs rules 0.157（LLM 按同类口径约 0.20）。
- Market-2：LLM 几乎全错（5.1%），gbdt 达 18%。
- Telecom：LLM 与 rules 旗鼓相当（43.5 vs 41.3，p=1.0）——Telecom 是 LLM 有真实优势迹象的唯一数据集。
- 每类召回见 `x12_perclass_recall.csv`；可审查规则见 `x12_rules_dump.csv`。

## 对 M8 的回应（论文写法建议）

1. **"语义距离决定 LLM 收益"必须改写为机制未分离的降级表述**，且现在有更硬的证据：在完全相同的证据块上，Bank 的线性分类器**显著优于**本地 8B 模型（+17.0 pp，Holm p=0.038）；Market-2 上 gbdt +12.8 pp（名义 p=0.031，Holm 后不显著，需如实写"方向一致但未达校正后显著"）。
2. 建议替换表述："在固定组件与相同结构化证据的故障类型分类上，轻量分类器可达到或超过本地 8B 模型的水平（Bank：LR 36.8% vs LLM 19.8%，Holm p=0.038）；LLM 的可测量贡献集中于候选组件的判别选择（X9：+16.2 pp，p<0.001）而非故障类型判定；Telecom 上观察到 LLM 的潜在收益（43.5% vs rules 41.3%）但未达显著。"
3. 该实验同时回应"规则基线与 LLM 输入信息不对等"的评审意见：所有基线现在拿到与 LLM 完全相同的结构化证据。
4. oracle 分析显示组件正确性才是原因判定的首要瓶颈（+9~+20 pp），与 X3/X8 的组件召回证据链闭环。

## 局限

- LLM-oracle 条件未测（需新增调用，属可选项）。
- Market-2 为 5 折 CV（无开发集），基线数字偏乐观，已标注。
- GBDT 在极小训练集（Telecom 5 条）上退化为 majority，属预期行为。
- correct_pred 子集样本小（M1 n=3、M2 n=17、Telecom n=13），仅作参考。
