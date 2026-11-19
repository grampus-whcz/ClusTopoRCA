#!/usr/bin/env python
"""M12 (rev1) closure: rewrite response-letter M12 section + append changelog entry."""
import io

REV = "/root/shared-nvme/work/agent/OpenRCA/reviews/review_2026-11-17"

with io.open(REV + "/response_letter_rev1.md", encoding="utf-8") as f:
    letter = f.read()

OLD = "A frozen reproduction package with configurations, predictions, and plotting scripts was archived (X17). The public README entry-point update is listed as a pending to-do for the camera-ready."
NEW = "A frozen reproduction package with configurations, predictions, and plotting scripts was archived (X17). The public README has been rewritten (11-19): its reproduction section now leads with the fixed-pipeline entry point (\\texttt{baselines/e2e\_pipeline\_test.py}) with exact commands for all four backbones, states the two input artifacts (OmniTransfer anomaly records and the PC+RHT causal cache built by \\texttt{build\_cache\_pc\_slidet.py}), lists the ablation/routing entry scripts, and points to \\texttt{EXPERIMENTS.md} as the authoritative experiment map; the RCA-agent commands are kept in a clearly separated baseline section with the warning that the paper's numbers come from the frozen \\texttt{experiments\_original/} summaries. Per-query predictions are public under \\texttt{baselines/results/rev1\_audit/}: \\texttt{predictions.csv} and \\texttt{per\_query\_scores.csv} give one row per query and configuration (dataset, model, variant, query ID, task type, ground-truth and predicted elements, per-element hits, query score), and \\texttt{freeze\\_results\\_rev1.py} regenerates every table cell from the frozen prediction files with full provenance."
assert letter.count(OLD) == 1
letter = letter.replace(OLD, NEW)

OLD_ZH = '''**中文导读：** X17 已重绘框架图（四维特征、时间锚定移出 LLM 模块、标出单次调用、删除 Troubleshooting Steps）；"calibrated confidence"改为 self-reported confidence；"词表约束"改为三层正确性论述（enum/JSON schema/语义验证）；复现包已归档（X17）。README 入口更新未最终核实——列为待办。'''
NEW_ZH = '''**中文导读：** X17 已重绘框架图（四维特征、时间锚定移出 LLM 模块、标出单次调用、删除 Troubleshooting Steps）；"calibrated confidence"改为 self-reported confidence；"词表约束"改为三层正确性论述（enum/JSON schema/语义验证）；复现包已归档（X17）。README 已重写（11-19）：复现入口改为 fixed pipeline（`baselines/e2e_pipeline_test.py`，四骨干完整命令）、写明两类输入产物（OmniTransfer 异常记录 + `build_cache_pc_slidet.py` 因果缓存）、给出消融/路由入口脚本并指向 EXPERIMENTS.md；RCA-agent 命令单列基线节并注明论文数字来自冻结的 `experiments_original/` 汇总。逐查询预测已公开：`baselines/results/rev1_audit/predictions.csv` 与 `per_query_scores.csv`（每行=查询×配置，含真值/预测三要素、逐要素命中、查询得分），`freeze_results_rev1.py` 可从冻结预测文件再生成全部表格局部溯源。'''
assert letter.count(OLD_ZH) == 1
letter = letter.replace(OLD_ZH, NEW_ZH)

with io.open(REV + "/response_letter_rev1.md", "w", encoding="utf-8", newline="\n") as f:
    f.write(letter)
print("letter OK")

ENTRY = """
## M12 收尾：README 重写 + 逐查询预测公开（2026-11-19）

- README（仓库根）重写：复现节以 fixed pipeline 入口 `baselines/e2e_pipeline_test.py` 领衔（四骨干 × 四数据集的完整命令模板，`--cache pcsd --w-causal 1.0`），写明两类输入产物（OmniTransfer 异常记录；`build_cache_pc_slidet.py` 生成的 PC+RHT 因果缓存，预构建缓存随仓库提供），列出消融（`rq3_ablation.py`）与路由（`e2e_routing.py`）入口，指向 EXPERIMENTS.md 作为权威实验地图；RCA-agent 命令移入独立"基线"节并注明论文数字来自冻结 `experiments_original/`（`total_correct_rate_percent`），`test/result` 部分重跑不可混用。删除过期内容（pkl/faiss 技巧、旧 camel agent 的 min_samples 提示、copy framework 节）。
- 逐查询预测公开位置：`baselines/results/rev1_audit/predictions.csv`、`per_query_scores.csv`（每行 = 查询 × 配置：数据集/模型/变体/查询 ID/任务类型/真值与预测三要素/逐要素命中/查询得分），加上 `table_data.csv`、`audit_report.md`、`manifest.json` 与 `x17_reproduction_package.md`；`freeze_results_rev1.py` 一键从冻结预测文件复算全部表格局部。
- 待用户确认：git commit + push 到 github.com/grampus-whcz/ClusTopoRCA（使公开 README 与逐查询预测真正上线）。
"""
with io.open(REV + "/rev1_tex_changelog.md", "a", encoding="utf-8", newline="\n") as f:
    f.write(ENTRY)
print("changelog OK")
