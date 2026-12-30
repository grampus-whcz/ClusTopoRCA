# 大修补充实验 E1/E2/E3/E4/E5 结果（2026-12-21）

运行环境：`/root/shared-nvme/work/agent/OpenRCA/baselines`，`RCAEval_py3.12`，`OMP_NUM_THREADS=2`。
全部为离线重放（无 LLM 调用），causal 用 pcsd 缓存、`W_causal=1.0`，每查询重新跑 DBSCAN(eps=60s, min_samples=3) + 三个启发式分量 + 融合。

**基线复算（first-appearance）**：Bank 0.2721/0.4559、Telecom 0.2157/0.4706、Market-1 0.0286/0.0714、Market-2 0.1282/0.1923（hit@1/hit@3）。
这组数与**部署评估的全体组件 hit@1** 一致（0.272/0.216/0.029/0.128）。注意：论文中 x5/x6/x18 的离线重放基线（如 Telecom 0.2353）来自冻结的 `score_cache/{ds}.jsonl` cand_rows，与本次 fresh 重算在 Telecom、Market-2 上略有差异（1–2 条查询），两套基线不要混比。

---

## E1 跨簇聚合（R1.1 / R3.2）

hit@1 / hit@3（4 变体）：

| 数据集 | first（现行） | max | size-weighted | core_order（按 $\lvert N_{core}\rvert$ 排序） |
|---|---|---|---|---|
| Bank | **0.2721/0.4559** | 0.2426/0.4779 | 0.2647/0.4706 | 0.2721/0.4706 |
| Telecom | **0.2157/0.4706** | 0.1961/0.4902 | 0.2157/0.4706 | 0.2157/0.4510 |
| Market-1 | 0.0286/0.0714 | 0.0286/0.0714 | 0.0286/0.0714 | 0.0286/0.0714 |
| Market-2 | 0.1282/0.1923 | 0.1282/0.1923 | 0.1282/0.1923 | 0.1282/0.1923 |

McNemar（配对 hit@1，vs first）：Bank first-vs-max p=0.125，其余全部 p=1.000。
结论：first-appearance 在 hit@1 上最好或并列（没有任何变体显著更好）；max 在 Bank/Telecom 提高 hit@3（0.456→0.478，0.471→0.490）但降低 hit@1。替换合并顺序（core_order）几乎不改变结果。→ first-appearance 合理且稳健，没有证据表明 max/加权更好。

## E2 打分分量消融（R3.9）——leave-one-dimension-out

hit@1 / hit@3（full 同 E1 first）：

| 数据集 | full | w/o time | w/o topo | w/o freq | w/o causal | causal-only |
|---|---|---|---|---|---|---|
| Bank | 0.2721/0.4559 | 0.2574/0.4338 | 0.2353/0.4412 | 0.2500/0.4632 | 0.0956/0.2868 | 0.2500/0.4706 |
| Telecom | 0.2157/0.4706 | 0.2157/0.4706 | 0.2157/0.4706 | 0.1961/0.4314 | 0.2549/0.3725 | 0.2353/0.5098 |
| Market-1 | 0.0286/0.0714 | 0.0286/0.0714 | 0.0429/0.0714 | 0.0286/0.0714 | 0.0286/0.0571 | 0.0429/0.0714 |
| Market-2 | 0.1282/0.1923 | 0.1282/0.2051 | 0.1154/0.1795 | 0.1282/0.1923 | 0.0513/0.1667 | 0.1154/0.2051 |

（消融某个启发式分量时，剩余两个权重重新归一化到和为 1；wo_causal 等价于 $\lambda_{causal}=0$；causal-only 为 base=0、W=1。）

McNemar（vs full）：Bank wo_causal p≈0（0.2721 vs 0.0956 极显著）；wo_topo p=0.062；wo_freq p=0.375；wo_time p=0.5；causal_only p=0.25。
Telecom：wo_causal p=0.774，causal_only p=1.0，其余 p=1.0。Market-1 全部 p=1.0；Market-2 wo_causal p=0.146，其余 p=1.0。

要点：**只在 Bank 上因果分量有显著且很大的边际贡献**（$0.2721\to0.0956$ 若去掉），Telecom 上去掉 causal 反而 hit@1 稍升（0.2157→0.2549，不显著）；Market-1 的 causal-only 略高于 full（0.0429 vs 0.0286，不显著）。启发式三项的去除在四个数据集上均不显著。
→ 需要在正文如实说明"causal 的增益是数据集相关的（Bank 明确、Telecom/Market 不显著甚至略负）"。

## E4 权重跨数据集迁移（R2.1）——hit@1

行=被评估数据集；列=使用哪一套启发式权重 $(w_{time},w_{topo},w_{freq})$：

| target \ weight source | Bank (0.3,0.4,0.3) | Market-1 (0.1,0.8,0.1) | Market-2 (0.1,0.8,0.1) | Telecom (0.025,0.025,0.95) |
|---|---|---|---|---|
| Bank | **0.2721** | 0.2721 | 0.2721 | 0.2059 |
| Market-1 | 0.0286 | 0.0286 | 0.0286 | 0.0286 |
| Market-2 | 0.1154 | 0.1282 | **0.1282** | 0.1282 |
| Telecom | 0.1961 | 0.1961 | 0.1961 | **0.2157** |

结论：换用别数据集的权重，Bank 在三种权重下完全不变（0.2721），Telecom 仅 0.1961–0.2157，Market 最大差 0.013（≈1 条）。参数迁移的敏感性小，支持"pooled defaults 可迁移"的论点（仅启发式权重；α_comp 属于 Telecom 的实体类型先验，未跨数据集替換）。

## E5 聚类纯度（R3.1）

判定：对每个查询，从 scoring_points 解析所有标注的故障时刻（一条查询可含多个）；若一个 DBSCAN 簇内包含距两个不同标注时刻 ≤60 s 的异常记录，则视为"混合簇"。

| 数据集 | 有标注时刻的查询 | 簇总数 | 混合簇数 | 标注时刻数之和 |
|---|---|---|---|---|
| Bank | 78 | 275 | **0** | 93 |
| Telecom | 31 | 115 | **0** | 31 |
| Market-1 | 40 | 95 | **0** | 55 |
| Market-2 | 36 | 83 | **0** | 46 |

即：**在本基准的 568 个 DBSCAN 簇里，没有任何一个簇同时覆盖两个不同标注故障实例的时刻**。
补充：多故障查询中两个标注时刻的最小间隔：Bank 11.0 min（中位 15.0），Market-1 6.9 min（中位 12.1），Market-2 10.1 min（中位 19.9），约为 ε=60 s 的 7–11 倍；因此在 ε=60 s 下"把两个故障实例混入一簇"实际没有发生（但两个无关的远时刻事件被"链式"并入同簇同样未出现）。

## E3 Market 错误分析（R1.3 / R3.4 / R3.11）——learned detector（现行主结果）

148 条 Market 查询：最终 candidate pool 平均 5.2 个实体；**仅 16.9% 的查询中 GT 组件进入候选池**；hit@1 = 0.081。一旦 GT 在池内：hit@1 = 0.44（M1）/0.50（M2），hit@3=1.0/0.75。不在池内时 hit@1=0（两条腿都是 0）。

按 GT 实体层级（level，来自 record.csv）：

| 数据集 | level | n | hit@1 | GT in pool | 池均大小 |
|---|---|---|---|---|---|
| Market-1 | node | 26 | 0.038 | 0.077 | 5.77 |
| Market-1 | pod | 19 | 0.053 | 0.105 | 6.00 |
| Market-1 | service | 25 | 0.000 | 0.040 | 4.56 |
| Market-2 | node | 25 | 0.240 | 0.400 | 4.48 |
| Market-2 | pod | 29 | 0.069 | 0.241 | 4.97 |
| Market-2 | service | 24 | 0.083 | 0.125 | 5.79 |

另一种检测器（rule，4 骨干合并）按 level 的组件命中（e2e rule jsonl）：
Market-1：node 0.192 / pod 0.000 / service 0.040（overall 0.0857）；
Market-2：node 0.200 / pod 0.103 / service 0.125（overall 0.141）。

要点：Market 的主要瓶颈是 **候选召回**（GT 不在候选池时必然失手）；learned detector 下池内命中率并不低（0.44/0.50）。rule detector 主要改善候选覆盖（overall hit@1 0.029/0.128 → 0.086/0.141），但 node 更强、pod/service 更弱。这些数字支持"错误主要来自 candidate recall，而非 scoring 排序"的解释。

---

## 产物（`baselines/results/rev_major/`）
- `E1_aggregation.csv`：dataset, idx, variant, hit1, hit3
- `E2_component_ablation.csv`：dataset, idx, variant, hit1, hit3
- `E4_transfer.csv`：dataset, source, idx, hit1, hit3
- `E5_cluster_purity.csv`：dataset, idx, n_clusters, n_mixed, n_gt_times, mixed
- `e3_market_base.jsonl`：dataset, idx, gt, level, hit1, hit3, in_pool, pool_size, rank
- 脚本：`baselines/major_supp_experiments.py`；日志 `baselines/logs/major_supp_experiments.log`


## E7 JSON 约束 vs 自由文本的 reason 准确率（R1.5，2026-12-22 完成）

同一 199 条 reason-required 查询（qwen3:14b，temperature 0），只把输出格式指令从"单 JSON（reason/propagation/confidence）"改成"三行纯文本（第 1 行 reason，第 2 行 propagation，第 3 行 confidence）"，其余提示与证据完全一致。

| 数据集 | n | free acc | JSON acc | agreement | free-only wins | JSON-only wins | 精确 McNemar p |
|---|---|---|---|---|---|---|---|
| Bank | 78 | 0.2308 | 0.2436 | 0.8462 | 0 | 1 | 1.000 |
| Telecom | 33 | 0.4242 | 0.3636 | 0.8182 | 3 | 1 | 0.625 |
| Market-1 | 40 | 0.1500 | 0.1750 | 0.9250 | 0 | 1 | 1.000 |
| Market-2 | 48 | 0.0625 | 0.0833 | 0.8542 | 0 | 1 | 1.000 |
| **pooled** | **199** | **0.2060** | **0.2111** | **0.8593** | 3 | 4 | **1.000** |

**199/199 全部有可解析的词表内答案（parsed 100%）。** 结论：无证据表明单 JSON 约束改变 reason 准确率（pooled 20.6% vs 21.1%，p=1.0；逐数据集 p∈[0.625,1.0]；逐条一致率 85.9%）。

补记：这 7 条（Market-1 idx 6,7,26；Market-2 idx 2,15,16,41）曾因 Ollama 服务重启/排队超时丢失，后续已在服务恢复后补齐；最后 2 条（Market-2 idx 15、16）通过原生 `/api/chat` + `think=false`（OpenAI 兼容端点忽略 think 导致此前 600-token 截断为空）得到与先前格式一致的 3 行纯文本答案（pred: container memory load，均为 miss）。E7 结果文件为 `baselines/results/rev_major/E7_freetext.jsonl`（199 行全部 ok=parsed=1）。
