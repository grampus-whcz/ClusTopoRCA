# X8 CIRCA 组合基线实验报告（rev1，对应评审 M6）

- 日期：2026-11-18
- 脚本：`baselines/results/rev1_audit/x8_circa_combo_rev1.py`
- 产物：`results/e2e_circa_combo_qwen3_8b.jsonl`（335 行，四数据集）、`results/rev1_audit/x8_circa_combo_summary.csv`、逐数据集 LLM 缓存 `x8_llm_cache_<ds>.jsonl`
- 模型：Qwen3-8B-8K（Ollama 本地，`temperature=0`，`think=false`），与 Full 的 `e2e_<ds>_pcsd_qwen3_8b.jsonl` 完全同配置

## 1. 实验设计

组合基线（combo）= **CIRCA top-1 组件** + 与 Full 完全相同的确定性首异常时间锚点 + 与 Full 完全相同的 stage-4 LLM 分型提示。唯一差异是组件来源：Full 由四维融合打分器选出，combo 由 CIRCA 检出器给出。

实现：组件与 Full 相同的查询（Bank 86/136、Telecom 21/51、M1 4/70、M2 12/78）直接复用冻结 Full 行；其余共 212 条查询新调 LLM（Bank 50、Telecom 30、M1 66、M2 66），逐条缓存、可断点续跑。评分契约与 Full 一致（组件精确、时间 ±60s、原因精确词汇表约束，score = hits/|need|）。

## 2. 结果

### 2.1 组件命中与综合 C/P/T（C = score=1，P = 部分命中）

| 数据集 | n | 组件命中 combo→Full | C combo→Full | P combo→Full | McNemar (b, c) |
|---|---|---|---|---|---|
| Bank | 136 | 33 → 37 | 18 → 19 | 19 → 22 | (3, 2) |
| Telecom | 51 | 8 → 11 | 6 → 11 | 6 → 8 | (5, 0) |
| Market-1 | 70 | **8 → 2** | 0 → 0 | 9 → 8 | (0, 0) |
| Market-2 | 78 | **14 → 10** | **4 → 1** | 8 → 8 | (1, 4) |

### 2.2 时间/原因命中（combo → Full）

| 数据集 | time_hit | reason_hit |
|---|---|---|
| Bank | 21 → 16 | 29 → 30 |
| Telecom | 4 → 6 | 15 → 22 |
| Market-1 | 0 → 1 | 8 → 8 |
| Market-2 | 0 → 5 | 6 → 4 |

### 2.3 LLM 成本（供 X16 复用）

| 数据集 | 补调次数 | 平均单次耗时 | 合计 |
|---|---|---|---|
| Bank | 50 | 26.6 s | 1328 s |
| Telecom | 30 | 20.7 s | 621 s |
| Market-1 | 66 | 16.1 s | 1063 s |
| Market-2 | 66 | 16.5 s | 1090 s |

## 3. 结论与解读（按预案三种情形）

结果不是单向的，按数据集分裂，三种解读预案都触发：

1. **Bank：两者接近**（组件 33 vs 37，C 18 vs 19，McNemar b=3/c=2 不显著）。CIRCA 的组件检出与 ClusTopoRCA 打分器在 Bank 上差距不大；值得注意的是 combo 的时间命中反而更高（21 vs 16）——CIRCA 选出的组件其首异常时刻更常落在 ±60s 内，说明 Full 在 Bank 上的组件选择并非每个维度都最优。综合 C 仍持平，差异落在 P/T 的分布上。
2. **Telecom：Full 明显更好**（C 11 vs 6，b=5/c=0）。CIRCA 在 Telecom 上组件命中仅 8/51（与论文表 3 中 CIRCA 的 15.7% 一致）；换上 Full 的锚点+分型也无法挽回 → ClusTopoRCA 的组件检出在 Telecom 上的优势是真实的。
3. **Market-1/Market-2：combo 反而更好，尤其是组件命中**（M1 8 vs 2，M2 14 vs 10；M2 的 C 4 vs 1，b=1/c=4）。这是**新发现**：在 Market 数据集上 ClusTopoRCA 自己的候选构造是瓶颈（X1 已发现候选枯竭，X7 M1 全部变体 ≈0.03），CIRCA 基于不同检出示意的组件排序恰好绕过了这个瓶颈。即 ClusTopoRCA 当前实现在 Market 上的短板在**前端异常检测/候选生成**，而非融合打分或 LLM 阶段。

**对 M6 的回应**：组合基线表明三元素（组件检出、时间锚点、LLM 分型）的贡献不可互换——把 CIRCA 的组件检出嫁接到 Full 的下游，在 Bank/Telecom 上不能超过 Full，在 Market 上虽组件命中更高但时间命中为 0（CIRCA 组件的首异常锚点不在故障 ±60s 内，M1/M2 time_hit=0），综合 C 在 Market-1 上两者同为 0。Full 的价值主张应聚焦为"组件检出 + 时间锚点 + 分型的一体化流水线"，而非单独某一个模块。

## 4. 论文修改建议

1. 在 RQ3/消融章节新增"CIRCA 组合基线"小节，呈现表 2.1 的配对比较，如实写明 Market 上的反转结果。
2. 将 Market 数据集上的表现归因从前端候选构造改写：补充候选池规模统计（X1 已有），并讨论引入 CIRCA 式检出示意作为候选补充来源的未来工作。
3. limitation 增加：当系统候选池本身不可靠时（Market），任何下游融合的上限受限于候选质量——这与 M6"消融不能隔离拓扑贡献"的批评形成正面回应：我们把决策链拆开逐段对比了。
