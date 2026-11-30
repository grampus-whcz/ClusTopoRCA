# ClusTopoRCA

![Python Version](https://img.shields.io/badge/Python-3776AB?&logo=python&logoColor=white-blue&label=3.10%20%7C%203.11)&ensp;
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)&ensp;
![Welcome](https://img.shields.io/badge/contributions-welcome-brightgreen.svg?style=flat)

**ClusTopoRCA: Temporal Density Clustering and Topology-Aware Causal Scoring for Microservice Root Cause Analysis with Constrained LLM-Based Semantic Synthesis**

ClusTopoRCA answers a root-cause query with a single triple $(e^*, t^*, r^*)$ and follows a fixed four-stage workflow: (1) multimodal anomaly normalization over the alert window; (2) density-based temporal clustering (DBSCAN) that isolates fault events and discards low-density noise; (3) a quantitative scorer that fuses temporal-priority, topological-impact, anomaly-frequency and causal-consistency (PC graph + regression hypothesis testing) evidence to rank candidate root-cause components, with a deterministic first-anomaly time anchor; (4) exactly **one** LLM call per query, which performs vocabulary-constrained fault typing and report synthesis. Component and occurrence time are fixed **before** the model is invoked, so the four LLM backbones in the paper differ only in the reason element.

<img src="./.asset/framework.png"/>

## 1. Quick Start

> ⚠️ We use the **OpenRCA** dataset and the supplementary baseline **RCA-agent** (https://github.com/microsoft/OpenRCA) to evaluate ClusTopoRCA. Since OpenRCA contains a large amount of telemetry and RCA-agent requires extensive memory operations, we recommend a machine with at least 80 GB of storage and 32 GB of memory.

## 2. Installation

ClusTopoRCA requires **Python >= 3.10**:

```bash
# [optional] conda create -n clustoporca python=3.10 && conda activate clustoporca
git clone https://github.com/grampus-whcz/ClusTopoRCA.git
cd ClusTopoRCA
pip install -r requirements.txt
```

The telemetry data can be downloaded from [Google Drive](https://drive.google.com/drive/folders/1wGiEnu4OkWrjPxfx5ZTROnU37-5UDoPM?usp=drive_link). Put it under `dataset/` (empty in the repository):

```
.
├── {SYSTEM}
│   ├── query.csv
│   ├── record.csv
│   └── telemetry
│       ├── {DATE}
│       │   ├── log
│       │   ├── metric
│       │   └── trace
│       └── ...
└── ...
```

`{SYSTEM}` is `Bank`, `Telecom`, or `Market`; `{DATE}` uses `{YYYY_MM_DD}`.

We employ **OmniTransfer** for multivariate time-series anomaly detection to obtain per-entity, per-feature anomalies inside the alert window. A runnable version adapted to OpenRCA is available at https://github.com/grampus-whcz/OmniTransfer (follow its README; the anomaly-artifact root read by `baselines/offline_scorer.py` must be configured, see `OMNITRANSFER_ROOT`).

## 3. Datasets and Evaluation Protocol

| Dataset               | #Queries | Entity scale / level           | #Failure reasons | Task complexity (Easy/Mid/Hard) | Modalities            | Collection days (failure-free) |
| --------------------- | -------- | ------------------------------ | ---------------- | ------------------------------- | --------------------- | ------------------------------ |
| _Bank_                | 136      | 14 pods, 6 services            | 8                | 62/57/17                        | Metrics, traces, logs | 10 (1)                         |
| _Market-1 / Market-2_ | 70 / 78  | 40 pods, 10 services, 6 nodes  | 15               | 63/68/17                        | Metrics, traces, logs | 2 (0)                          |
| _Telecom_             | 51       | 22 OS, 8 pods, 13 DB, 12 Redis | 5                | 24/18/9                         | Metrics, traces       | 15 (4)                         |

**Scoring.** Each query requires one, two or three root-cause elements. With $s(q)=\frac{1}{|N(q)|}\sum_{j\in N(q)}h_j(q)$, where $h_j\in\{0,1\}$ uses exact matching for component/reason and $|t_{\text{pred}}-t_{\text{gt}}|\le 60$ s for time: **C** = share of queries with $s=1$, **P** = share with $0<s<1$, **T = C + P**. Both methods submit exactly one answer per query and are scored by the official OpenRCA evaluator (`main/evaluate.py`); component-localization methods are additionally scored with hit@1/hit@3 on the official candidate list.

## 4. End-to-End Results (one answer per query, top-1 component)

| Model                 | Bank (C/P/T)              | Telecom (C/P/T)           | Market (All) (C/P/T)      |
| --------------------- | ------------------------- | ------------------------- | ------------------------- |
| Qwen3-8B (local)      | 13.97 / 16.18 / **30.15** | 21.57 / 15.69 / **37.25** | 0.68 / 10.81 / 11.49      |
| Qwen3-14B (local)     | 14.71 / 13.97 / 28.68     | 13.73 / 19.61 / 33.33     | 2.70 / 10.14 / **12.84**  |
| GPT-OSS-20B (local)   | 12.50 / 14.71 / 27.21     | 11.76 / 23.53 / 35.29     | 1.35 / 9.46 / 10.81       |
| GLM-5.3-Flash (API)   | 13.24 / 14.71 / 27.94     | 15.69 / 17.65 / 33.33     | 1.35 / 9.46 / 10.81       |
| RCA-agent, GPT-4o     | 7.35 / 9.56 / 16.91       | 7.84 / 3.92 / 11.76       | 7.43 / 6.76 / 14.19       |
| RCA-agent, Qwen3-235B | 10.29 / 14.71 / 25.00     | 9.80 / 9.80 / 19.61       | 6.08 / 6.76 / 12.84       |
| RCA-agent, GLM-4.7    | 11.03 / 11.76 / 22.79     | 15.69 / 17.65 / 33.33     | 10.14 / 10.81 / **20.95** |

**Cost.** One LLM call per query: mean input tokens 235--319, mean output tokens 56--60, per-dataset combined means 291--379, pooled mean ≈0.36 K tokens — i.e. 0.11%--0.21% of the 179--268 K tokens a script-generating agent consumes per query.

All backbones use default weights (no fine-tuning, adapters or few-shot examples), temperature 0, and a single-JSON output. Local inference: Ubuntu 22.04, AMD EPYC 7402 (96 vCPUs), 503 GB RAM, one NVIDIA RTX 4090; local backbones are served through Ollama, GLM-5.3-Flash through an OpenAI-compatible API configured in `rca/api_config.yaml`.

## 5. Reproducing ClusTopoRCA

All experiment code lives in `baselines/`. The end-to-end entry point is **`baselines/e2e_pipeline_test.py`** (stages 1–3 offline, one LLM call per query, official seven-task C/P/T scoring). The complete mapping from paper tables/figures to result files and commands is documented in [`EXPERIMENTS.md`](./EXPERIMENTS.md); data-authenticity checks are in [`EXPERIMENT_DATA_AUDIT.md`](./EXPERIMENT_DATA_AUDIT.md).

**Precomputed inputs** (both reproducible from `baselines/`):

- anomaly records from OmniTransfer (loaded by `offline_scorer.py`);
- the causal score cache: `python baselines/build_cache_pc_slidet.py --dataset {Bank|Telecom|Market-1|Market-2}` (PC + regression hypothesis testing anchored at the SLI-detected alert minute; no ground-truth leakage). Prebuilt caches ship in `baselines/results/score_cache/`.

**End-to-end runs (main table).** Configure the API backbone in `rca/api_config.yaml`; local models are served at `http://127.0.0.1:11434/v1`.

```bash
PY=python  # >= 3.10
$PY baselines/e2e_pipeline_test.py --dataset Bank --cache pcsd --w-causal 1.0 \
    --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama \
    --tag Bank_pcsd_qwen3_8b
# Qwen3-14B:     --model qwen3-14b-8k, tag Bank_pcsd_qwen3
# GPT-OSS-20B:   --model gpt-oss8k,   tag Bank_pcsd_gpt
# GLM-5.3-Flash: drop --model/--api-base/--api-key, tag Bank_pcsd_w10
```

Outputs: `baselines/results/e2e_{tag}.jsonl`, one record per query (ground truth, predicted component/time/reason, per-element hits, query score).

**Ablations, routing and sweeps.**

```bash
$PY baselines/rq3_ablation.py --dataset Bank --variants full,wo_clu,wo_topo   # ablation
$PY baselines/e2e_routing.py --dataset Market-1 --detector rule --cache pcsd --w-causal 1.0
$PY baselines/sweep_scorer_params.py --datasets Bank Telecom Market-1 Market-2  # eps / window / min_samples
```

**Frozen results and per-query provenance.**

```bash
$PY baselines/freeze_results_rev1.py
```

This recomputes all main/ablation/routing/element tables and audits them against the paper, writing `baselines/results/rev1_audit/` (`manifest.json`, `predictions.csv`, `per_query_scores.csv`, `table_data.csv`, `audit_report.md`). `predictions.csv` and `per_query_scores.csv` contain one row per query and configuration, i.e. full provenance for every table cell; the package description is `baselines/results/rev1_audit/x17_reproduction_package.md`.

## 6. Figures

All figures in the manuscript are vector PDFs under `tex/MDPI_template_ACS/`:

| Figure (label)                    | File                                | Generated by                                                                                                  |
| --------------------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Framework                         | `0.framework.pdf`                   | drawing (no data)                                                                                             |
| Prompt template                   | `0.prompt.pdf`                      | typeset template (no data)                                                                                    |
| Anomaly statistics (Bank)         | `0.bank_fault_anomaly_analysis.pdf` | OmniTransfer artifacts                                                                                        |
| Topology graph construction       | `0.graph.pdf`                       | drawing (no data)                                                                                             |
| Component localization comparison | `0.baseline_comparison.pdf`         | `results/FINAL_baselines_component_accuracy.csv`                                                              |
| Ablation                          | `0.ablation.pdf`                    | `tex/make_result_figs.py`                                                                                     |
| Clustering strategies             | `0.clustering_variants.pdf`         | `results/rev1_audit/x18_clustering_variants.csv`, `x19_*`                                                     |
| Hyperparameter sensitivity        | `0.hyperparameter.pdf`              | `results/rev1_audit/x15_min_samples_sweep_and_fig_rev1.py` (from `eps_sweep/num_sweep/min_samples_sweep.csv`) |
| PC pre-window history             | `0.pcrht_history.pdf`               | `tex/make_result_figs.py` (values from `pcrht_sweep.csv`, see `x6_pcrht_rev1.py`)                             |
| Detector routing                  | `0.detector_routing.pdf`            | `results/e2e_Market-*_rule_*.jsonl`                                                                           |
| Token consumption                 | `0.token_volume.pdf`                | `tex/make_token_fig_rev1.py` (data: `results/token_stats*.csv`)                                               |

## 7. Reproducing the RCA-agent Baseline

The script-generation baseline is the upstream code under `rca/`, `camel/`, `chatdev/` and `main/`. Set the API configuration in `rca/api_config.yaml`, then run:

```bash
python -m rca.run_agent_standard_multi_candidate --dataset Bank --controller_max_step 1 --start_idx 0 --end_idx 135
python -m rca.run_agent_standard_multi_candidate --dataset Telecom --controller_max_step 1 --start_idx 0 --end_idx 50
python -m rca.run_agent_standard_multi_candidate --dataset Market/cloudbed-1 --controller_max_step 1 --start_idx 0 --end_idx 69
python -m rca.run_agent_standard_multi_candidate --dataset Market/cloudbed-2 --controller_max_step 1 --start_idx 0 --end_idx 77
```

The paper's RCA-agent numbers come from the frozen `experiments_original/` summaries (`*_global_summary.csv`, column `total_correct_rate_percent`); `test/result/*.csv` belongs to a different partial re-run and must not be mixed with the paper tables. Classical and multi-agent baselines (CIRCA, MicroCause, mABC, Flow-of-Action) are reproduced under `baselines/` (`run_baseline.py`, `mabc/`, `foa/`); see `EXPERIMENTS.md` §7–§8.

## 8. Notes

- The four-dimensional scorer fixes component and time before the single LLM call; the LLM performs constrained fault typing only.
- Method-contract details (cluster merge, evidence caps, exit policies) correspond line-by-line to `offline_scorer.py`, `run_route_ab.py` and `e2e_pipeline_test.py`.
- Qwen3 thinking mode: the Ollama OpenAI-compatible endpoint ignores the `think:false` field, so Qwen3 latency includes chain-of-thought overhead; the logged per-query outputs correspond to the configuration actually used in the frozen runs.

## 9. Citation

```bibtex
@article{clustoporca2026,
  title   = {ClusTopoRCA: Temporal Density Clustering and Topology-Aware Causal Scoring for
             Microservice Root Cause Analysis with Constrained LLM-Based Semantic Synthesis},
  author  = {Wang, Dianlin and Li, Tun and Wang, Shangwen and Zhang, Zhuo and Lin, Bo and Lei, Yan and Mao, Xiaoguang},
  journal = {Manuscript},
  year    = {2026}
}
```

## 10. License

MIT License — see [LICENSE](./LICENSE).
