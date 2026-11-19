# X1 / E0 结果冻结与算术审计报告

## 1. 文件完整性（静默丢弃 / 重复 / 无效输出）

| 文件 | 行数 | 期望 | 缺失idx | 重复idx | 无效输出 |
|---|---|---|---|---|---|
| e2e_Bank_pcsd_w10.jsonl [full] | 136 | 136 | 0 | 0 | 0 |
| e2e_Bank_pcsd_gpt.jsonl [full] | 136 | 136 | 0 | 0 | 2 | ⚠
| e2e_Bank_pcsd_qwen3.jsonl [full] | 136 | 136 | 0 | 0 | 0 |
| e2e_Bank_pcsd_qwen3_8b.jsonl [full] | 136 | 136 | 0 | 0 | 0 |
| e2e_Market-1_pcsd_w10.jsonl [full] | 70 | 70 | 0 | 0 | 0 |
| e2e_Market-1_pcsd_gpt.jsonl [full] | 70 | 70 | 0 | 0 | 0 |
| e2e_Market-1_pcsd_qwen3.jsonl [full] | 70 | 70 | 0 | 0 | 0 |
| e2e_Market-1_pcsd_qwen3_8b.jsonl [full] | 70 | 70 | 0 | 0 | 0 |
| e2e_Market-2_pcsd_w10.jsonl [full] | 78 | 78 | 0 | 0 | 0 |
| e2e_Market-2_pcsd_gpt.jsonl [full] | 78 | 78 | 0 | 0 | 0 |
| e2e_Market-2_pcsd_qwen3.jsonl [full] | 78 | 78 | 0 | 0 | 0 |
| e2e_Market-2_pcsd_qwen3_8b.jsonl [full] | 78 | 78 | 0 | 0 | 0 |
| e2e_Telecom_pcsd_glm53_w10.jsonl [full] | 51 | 51 | 0 | 0 | 0 |
| e2e_Telecom_pcsd_gpt.jsonl [full] | 51 | 51 | 0 | 0 | 0 |
| e2e_Telecom_pcsd_qwen3.jsonl [full] | 51 | 51 | 0 | 0 | 0 |
| e2e_Telecom_pcsd_qwen3_8b.jsonl [full] | 51 | 51 | 0 | 0 | 0 |
| e2e_Market-1_rule_glm.jsonl [rule_detector] | 70 | 70 | 0 | 0 | 0 |
| e2e_Market-1_rule_20b.jsonl [rule_detector] | 70 | 70 | 0 | 0 | 2 | ⚠
| e2e_Market-1_rule_14b.jsonl [rule_detector] | 70 | 70 | 0 | 0 | 0 |
| e2e_Market-1_rule_8b.jsonl [rule_detector] | 70 | 70 | 0 | 0 | 0 |
| e2e_Market-2_rule_glm.jsonl [rule_detector] | 78 | 78 | 0 | 0 | 0 |
| e2e_Market-2_rule_20b.jsonl [rule_detector] | 78 | 78 | 0 | 0 | 1 | ⚠
| e2e_Market-2_rule_14b.jsonl [rule_detector] | 78 | 78 | 0 | 0 | 0 |
| e2e_Market-2_rule_8b.jsonl [rule_detector] | 78 | 78 | 0 | 0 | 0 |
| rq3v2_Bank_glm53.jsonl [full] | 136 | 136 | 0 | 0 | 0 |
| rq3v2_Bank_glm53.jsonl [wo_clu] | 135 | 136 | 1 | 0 | 0 | ⚠
| rq3v2_Bank_topo_glm53.jsonl [wo_topo] | 136 | 136 | 0 | 0 | 0 |
| rq3v2_Bank_oss.jsonl [full] | 135 | 136 | 1 | 0 | 0 | ⚠
| rq3v2_Bank_oss.jsonl [wo_clu] | 133 | 136 | 3 | 0 | 0 | ⚠
| rq3v2_Bank_topo_oss.jsonl [wo_topo] | 136 | 136 | 0 | 0 | 0 |
| rq3v2_Bank_qwen.jsonl [full] | 132 | 136 | 4 | 0 | 0 | ⚠
| rq3v2_Bank_qwen.jsonl [wo_clu] | 130 | 136 | 6 | 0 | 0 | ⚠
| rq3v2_Bank_topo_qwen.jsonl [wo_topo] | 136 | 136 | 0 | 0 | 0 |
| rq3v2_Bank_qwen8b.jsonl [full] | 135 | 136 | 1 | 0 | 0 | ⚠
| rq3v2_Bank_qwen8b.jsonl [wo_clu] | 135 | 136 | 1 | 0 | 0 | ⚠
| rq3v2_Bank_topo_qwen8b.jsonl [wo_topo] | 136 | 136 | 0 | 0 | 0 |

## 2. 表 3 主结果对账（冻结文件复算 vs 论文值）

| 数据集 | 模型 | 复算 C/P/T | 论文 C/P/T | 一致 |
|---|---|---|---|---|
| Bank | Qwen3-8B | 13.97/16.18/30.15 | 见Market合并行 | — |
| Bank | Qwen3-14B | 14.71/13.97/28.68 | 见Market合并行 | — |
| Bank | GPT-OSS-20B | 12.50/14.71/27.21 | 见Market合并行 | — |
| Bank | GLM-5.3-Flash | 13.24/14.71/27.94 | 见Market合并行 | — |
| Telecom | Qwen3-8B | 21.57/15.69/37.25 | 见Market合并行 | — |
| Telecom | Qwen3-14B | 13.73/19.61/33.33 | 见Market合并行 | — |
| Telecom | GPT-OSS-20B | 11.76/23.53/35.29 | 见Market合并行 | — |
| Telecom | GLM-5.3-Flash | 15.69/17.65/33.33 | 见Market合并行 | — |
| Market-1 | Qwen3-8B | 0.00/11.43/11.43 | 见Market合并行 | — |
| Market-1 | Qwen3-14B | 0.00/12.86/12.86 | 见Market合并行 | — |
| Market-1 | GPT-OSS-20B | 0.00/11.43/11.43 | 见Market合并行 | — |
| Market-1 | GLM-5.3-Flash | 0.00/11.43/11.43 | 见Market合并行 | — |
| Market-2 | Qwen3-8B | 1.28/10.26/11.54 | 见Market合并行 | — |
| Market-2 | Qwen3-14B | 5.13/7.69/12.82 | 见Market合并行 | — |
| Market-2 | GPT-OSS-20B | 2.56/7.69/10.26 | 见Market合并行 | — |
| Market-2 | GLM-5.3-Flash | 2.56/7.69/10.26 | 见Market合并行 | — |

Market 合并（cb-1+cb-2, n=148）:
- Qwen3-8B: 复算 0.68/10.81/11.49 vs 论文 (0.68, 10.81, 11.49) ✓
- Qwen3-14B: 复算 2.70/10.14/12.84 vs 论文 (2.7, 10.14, 12.84) ✓
- GPT-OSS-20B: 复算 1.35/9.46/10.81 vs 论文 (1.35, 9.46, 10.81) ✓
- GLM-5.3-Flash: 复算 1.35/9.46/10.81 vs 论文 (1.35, 9.46, 10.81) ✓

- Bank/Qwen3-8B: 复算 13.97/16.18/30.15 vs 论文 (13.97, 16.18, 30.15) ✓
- Bank/Qwen3-14B: 复算 14.71/13.97/28.68 vs 论文 (14.71, 13.97, 28.68) ✓
- Bank/GPT-OSS-20B: 复算 12.50/14.71/27.21 vs 论文 (12.5, 14.71, 27.21) ✓
- Bank/GLM-5.3-Flash: 复算 13.24/14.71/27.94 vs 论文 (13.24, 14.71, 27.94) ✓
- Telecom/Qwen3-8B: 复算 21.57/15.69/37.25 vs 论文 (21.57, 15.69, 37.25) ✓
- Telecom/Qwen3-14B: 复算 13.73/19.61/33.33 vs 论文 (13.73, 19.61, 33.33) ✓
- Telecom/GPT-OSS-20B: 复算 11.76/23.53/35.29 vs 论文 (11.76, 23.53, 35.29) ✓
- Telecom/GLM-5.3-Flash: 复算 15.69/17.65/33.33 vs 论文 (15.69, 17.65, 33.33) ✓

## 3. 组件定位与要素精度对账

- Bank 组件命中(全查询分母): 复算 27.21 vs 论文 27.21 ✓
  组件(要素限定 71): 0.296 vs 0.296 ✓；时刻(要素限定 78): 0.115 vs 0.115 ✓
- Telecom 组件命中(全查询分母): 复算 21.57 vs 论文 21.57 ✓
  组件(要素限定 23): 0.217 vs 0.217 ✓；时刻(要素限定 31): 0.097 vs 0.097 ✓
- Market-1 组件命中(全查询分母): 复算 2.86 vs 论文 2.86 ✓
  组件(要素限定 41): 0.024 vs 0.024 ✓；时刻(要素限定 40): 0.025 vs 0.025 ✓
- Market-2 组件命中(全查询分母): 复算 12.82 vs 论文 12.82 ✓
  组件(要素限定 45): 0.133 vs 0.133 ✓；时刻(要素限定 36): 0.028 vs 0.028 ✓

原因要素（要素限定分母）:
（仅列出不一致项；无输出即全部一致）

## 4. 表 5 消融对账（重点：28.89/29.55 等非整数值的来源）

| 变体 | 模型 | n | C/P/T(整数百) | 全分母T | 均值得分 | 论文T | 诊断 |
|---|---|---|---|---|---|---|---|
| full | Qwen3-8B | 135 | 15.56/13.33/28.89 | 28.68 | 22.10 | 28.89 | =整数C/P/T |
| full | Qwen3-14B | 132 | 15.15/14.39/29.55 | 28.68 | 22.22 | 29.55 | =整数C/P/T |
| full | GPT-OSS-20B | 135 | 13.33/14.81/28.15 | 27.94 | 20.62 | 28.15 | =整数C/P/T |
| full | GLM-5.3-Flash | 136 | 13.24/16.18/29.41 | 29.41 | 21.32 | 29.41 | =整数C/P/T;=全分母T |
| wo_clu | Qwen3-8B | 135 | 8.89/11.85/20.74 | 20.59 | 14.69 | 20.74 | =整数C/P/T |
| wo_clu | Qwen3-14B | 130 | 9.23/11.54/20.77 | 19.85 | 14.87 | 20.77 | =整数C/P/T |
| wo_clu | GPT-OSS-20B | 133 | 11.28/14.29/25.56 | 25.00 | 18.30 | 25.56 | =整数C/P/T |
| wo_clu | GLM-5.3-Flash | 135 | 8.89/14.07/22.96 | 22.79 | 15.93 | 22.96 | =整数C/P/T |
| wo_topo | Qwen3-8B | 136 | 4.41/7.35/11.76 | 11.76 | 7.84 | 11.76 | =整数C/P/T;=全分母T |
| wo_topo | Qwen3-14B | 136 | 3.68/6.62/10.29 | 10.29 | 6.86 | 10.29 | =整数C/P/T;=全分母T |
| wo_topo | GPT-OSS-20B | 136 | 9.56/7.35/16.91 | 16.91 | 13.24 | 16.91 | =整数C/P/T;=全分母T |
| wo_topo | GLM-5.3-Flash | 136 | 5.88/8.09/13.97 | 13.97 | 9.68 | 13.97 | =整数C/P/T;=全分母T |

- full 组件 hit@1 逐骨干: {'Qwen3-8B': 0.272, 'Qwen3-14B': 0.265, 'GPT-OSS-20B': 0.272, 'GLM-5.3-Flash': 0.272} (论文 0.272)
- wo_clu 组件 hit@1 逐骨干: {'Qwen3-8B': 0.191, 'Qwen3-14B': 0.176, 'GPT-OSS-20B': 0.191, 'GLM-5.3-Flash': 0.191} (论文 0.193)

## 5. 表 12 检测器路由对账

- Market-1/learned/GLM-5.3-Flash: 复算 0.00/11.43/11.43 vs 论文 (0.0, 11.43, 11.43) ✓
- Market-1/learned/GPT-OSS-20B: 复算 0.00/11.43/11.43 vs 论文 (0.0, 11.43, 11.43) ✓
- Market-1/learned/Qwen3-14B: 复算 0.00/12.86/12.86 vs 论文 (0.0, 12.86, 12.86) ✓
- Market-1/learned/Qwen3-8B: 复算 0.00/11.43/11.43 vs 论文 (0.0, 11.43, 11.43) ✓
- Market-1/rule/GLM-5.3-Flash: 复算 2.86/11.43/14.29 vs 论文 (2.86, 11.43, 14.29) ✓
- Market-1/rule/GPT-OSS-20B: 复算 2.86/12.86/15.71 vs 论文 (2.86, 12.86, 15.71) ✓
- Market-1/rule/Qwen3-14B: 复算 4.29/12.86/17.14 vs 论文 (4.29, 12.86, 17.14) ✓
- Market-1/rule/Qwen3-8B: 复算 4.29/12.86/17.14 vs 论文 (4.29, 12.86, 17.14) ✓
- Market-2/learned/GLM-5.3-Flash: 复算 2.56/7.69/10.26 vs 论文 (2.56, 7.69, 10.26) ✓
- Market-2/learned/GPT-OSS-20B: 复算 2.56/7.69/10.26 vs 论文 (2.56, 7.69, 10.26) ✓
- Market-2/learned/Qwen3-14B: 复算 5.13/7.69/12.82 vs 论文 (5.13, 7.69, 12.82) ✓
- Market-2/learned/Qwen3-8B: 复算 1.28/10.26/11.54 vs 论文 (1.28, 10.26, 11.54) ✓
- Market-2/rule/GLM-5.3-Flash: 复算 6.41/11.54/17.95 vs 论文 (6.41, 11.54, 17.95) ✓
- Market-2/rule/GPT-OSS-20B: 复算 7.69/10.26/17.95 vs 论文 (7.69, 10.26, 17.95) ✓
- Market-2/rule/Qwen3-14B: 复算 7.69/10.26/17.95 vs 论文 (7.69, 10.26, 17.95) ✓
- Market-2/rule/Qwen3-8B: 复算 6.41/11.54/17.95 vs 论文 (6.41, 11.54, 17.95) ✓

## 6. RCA-agent 行复现（experiments_original）

- Bank/GPT-4o: global_summary 汇总(136条) 6.62/11.76/18.38 vs 论文 (6.62, 11.76, 18.38) ✓
- Bank/Qwen3-235B: global_summary 汇总(136条) 8.82/19.12/27.94 vs 论文 (8.82, 19.12, 27.94) ✓
- Bank/GLM-4.7: global_summary 汇总(136条) 9.56/16.91/26.47 vs 论文 (9.56, 16.91, 26.47) ✓
- Telecom/GPT-4o: global_summary 汇总(51条) 7.84/3.92/11.76 vs 论文 (7.84, 3.92, 11.76) ✓
- Telecom/Qwen3-235B: global_summary 汇总(51条) 9.80/9.80/19.61 vs 论文 (9.8, 9.8, 19.61) ✓
- Telecom/GLM-4.7: global_summary 汇总(51条) 15.69/17.65/33.33 vs 论文 (15.69, 17.65, 33.33) ✓
- Market/GPT-4o: global_summary 汇总(148条) 4.05/16.22/20.27 vs 论文 (4.05, 16.22, 20.27) ✓
- Market/Qwen3-235B: global_summary 汇总(148条) 1.35/14.19/15.54 vs 论文 (1.35, 14.19, 15.54) ✓
- Market/GLM-4.7: global_summary 汇总(148条) 6.76/22.30/29.05 vs 论文 (6.76, 22.3, 29.05) ✓

## 7. 整数值检验（Total×N/100 是否为整数）

（无输出即主实验/路由全部可由整数成功数产生）

