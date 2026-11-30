# ClusTopoRCA

![Python Version](https://img.shields.io/badge/Python-3776AB?&logo=python&logoColor=white-blue&label=3.10%20%7C%203.11)&ensp;
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)&ensp;
![Welcome](https://img.shields.io/badge/contributions-welcome-brightgreen.svg?style=flat)

ClusTopoRCA is a Clustering-Enhanced Topological Approach to LLM-Augmented microservice failure Root Cause Analysis. ClusTopoRCA follows a fixed four-stage workflow: (1) multivariate time-series anomaly detection over the fault window; (2) temporal density clustering (DBSCAN) that isolates fault events; (3) a quantitative scorer that fuses temporal, topological, anomaly-count and causal-consistency evidence to rank candidate root-cause components, with a deterministic first-anomaly time anchor; (4) exactly **one** LLM call per query that performs vocabulary-constrained fault typing and report synthesis. The component and the occurrence time are fixed before the model is invoked.

<img src="./.asset/framework.png"/>

## 1. Quick Start

> ⚠️ We use the **OpenRCA** dataset and the supplementary baseline **RCA-agent** (https://github.com/microsoft/OpenRCA) to evaluate ClusTopoRCA. Note: since the OpenRCA dataset includes a large amount of telemetry and RCA-agent requires extensive memory operations, we recommend using a device with at least 80GB of storage space and 32GB of memory.

## 2. Installation

ClusTopoRCA requires **Python >= 3.10**. It can be installed by running the following command:

```bash
# [optional to create conda environment]
# conda create -n clustoporca python=3.10
# conda activate clustoporca

# clone the repository
git clone https://github.com/grampus-whcz/ClusTopoRCA.git
cd ClusTopoRCA
# install the requirements
pip install -r requirements.txt
```

The telemetry data can be downloaded from [Google Drive](https://drive.google.com/drive/folders/1wGiEnu4OkWrjPxfx5ZTROnU37-5UDoPM?usp=drive_link). Once you have downloaded the telemetry dataset, please put them into the path `dataset/` (which is empty now).

The directory structure of the data is:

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

where the `{SYSTEM}` can be `Telecom`, `Bank`, or `Market`, and the `{DATE}` format is `{YYYY_MM_DD}`.

We employ **OmniTransfer** for Multivariate Time Series Anomaly Detection to derive anomaly information for multiple entities and features within the target time domain.
We made certain changes to enable it to handle OpenRCA data. A runnable version is available at https://github.com/grampus-whcz/OmniTransfer (follow its README to install; the anomaly-artifact paths used by ClusTopoRCA need to be configured accordingly).

## 3. Reproducing ClusTopoRCA (fixed pipeline)

All experiment code lives in `baselines/`. The end-to-end entry point of the paper's fixed pipeline is **`baselines/e2e_pipeline_test.py`** (stages 1–3 run offline; one LLM call per query; official seven-task C/P/T scoring). The complete experiment map — data adapters, score caches, ablations, baselines, and the command for every table — is documented in [`EXPERIMENTS.md`](./EXPERIMENTS.md).

**Inputs.** Two kinds of precomputed artifacts are needed per dataset, both reproducible from the scripts in `baselines/`:

- anomaly records from OmniTransfer (loaded by `offline_scorer.py`);
- the causal-dimension score cache: `python baselines/build_cache_pc_slidet.py --dataset {Bank|Telecom|Market-1|Market-2}` (PC + regression hypothesis testing anchored at the SLI-detected alert minute; no ground-truth leakage). Prebuilt caches ship under `baselines/results/score_cache/`.

**End-to-end runs (Table 3 of the paper).** Configure the API backbone in `rca/api_config.yaml` (used for GLM-5.3-Flash); local models are served through Ollama (`http://127.0.0.1:11434/v1`).

```bash
PY=python  # python >= 3.10
# one example per backbone; replace --dataset / --tag for the other datasets
$PY baselines/e2e_pipeline_test.py --dataset Bank --cache pcsd --w-causal 1.0 \
    --model qwen3-8b-8k --api-base http://127.0.0.1:11434/v1 --api-key ollama \
    --tag Bank_pcsd_qwen3_8b          # Qwen3-8B
# Qwen3-14B: --model qwen3-14b-8k, tag Bank_pcsd_qwen3
# GPT-OSS-20B: --model gpt-oss8k, tag Bank_pcsd_gpt
# GLM-5.3-Flash (API): drop --model/--api-base/--api-key, tag Bank_pcsd_w10
```

Outputs are written to `baselines/results/e2e_{tag}.jsonl`, one JSON record per query with ground truth, predicted component/time/reason, per-element hits and the query score.

**Ablations and analyses.** RQ3 ablation (Table 5): `python baselines/rq3_ablation.py --variants full,wo_clu,wo_topo`; detector routing (Table 12): `python baselines/e2e_routing.py --detector {learned,rule}`; hyperparameter sweeps, clustering-strategy variants and all other experiments are listed in `EXPERIMENTS.md` §6.

**Frozen results and per-query predictions.** Every number in the paper can be regenerated from the frozen prediction files by a single script:

```bash
python baselines/freeze_results_rev1.py
```

which recomputes all main/ablation/routing/element tables and audits them against the paper (`baselines/results/rev1_audit/`: `manifest.json`, `predictions.csv`, `per_query_scores.csv`, `table_data.csv`, `audit_report.md`). `predictions.csv` / `per_query_scores.csv` contain one row per query, per configuration — dataset, model, variant, query ID, task type, ground-truth and predicted elements, per-element hits and the query score — i.e., full per-query provenance for every table cell. The reproduction package description is in `baselines/results/rev1_audit/x17_reproduction_package.md`.

## 4. Reproducing the RCA-agent baseline

The script-generation baseline RCA-agent is the upstream code under `rca/`, `camel/`, `chatdev/` and `main/`. Setup your API configuration in `rca/api_config.yaml`, then run, e.g.:

```bash
python -m rca.run_agent_standard_multi_candidate --dataset Bank --controller_max_step 1 --start_idx 0 --end_idx 135
python -m rca.run_agent_standard_multi_candidate --dataset Telecom --controller_max_step 1 --start_idx 0 --end_idx 50
python -m rca.run_agent_standard_multi_candidate --dataset Market/cloudbed-1 --controller_max_step 1 --start_idx 0 --end_idx 69
python -m rca.run_agent_standard_multi_candidate --dataset Market/cloudbed-2 --controller_max_step 1 --start_idx 0 --end_idx 77
```

The paper's RCA-agent numbers come from the frozen `experiments_original/` summaries (`*_global_summary.csv`, column `total_correct_rate_percent`); the `test/result/*.csv` files from partial re-runs are a different batch and must not be mixed with the paper tables. See `EXPERIMENTS.md` §7–§8 for the exact file-to-table mapping.

## 5. Notes

- The framework figure above shows the final pipeline: the four-dimensional scorer fixes component and time before a single LLM call; the LLM performs constrained fault typing only.
- Method-contract details (cluster merge, evidence caps, exit policies) are given in Algorithm 1 of the paper and correspond line-by-line to `offline_scorer.py`, `run_route_ab.py` and `e2e_pipeline_test.py`.
- Qwen3 thinking mode: the Ollama OpenAI-compatible endpoint ignores the `think: false` field, so Qwen3 latency includes chain-of-thought overhead (stated in the paper).
