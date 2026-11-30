# -*- coding: utf-8 -*-
"""2026-11-22 论文整体压缩：逐段重写冗余表述，保留全部引用/标签/数值。
用法: python3 compress_20261122.py  (在服务器上编辑 tex/sn-article.tex)
"""
import io, shutil

PATH = "/root/shared-nvme/work/agent/OpenRCA/tex/sn-article.tex"

def span(s, start, end, new, tag, keep_end=True):
    i = s.find(start)
    assert i >= 0, f"[{tag}] start not found"
    j = s.find(end, i)
    assert j >= 0, f"[{tag}] end not found"
    if keep_end:
        j += len(end)
    return s[:i] + new + s[j:]

def once(s, old, new, tag):
    n = s.count(old)
    assert n == 1, f"[{tag}] count={n}"
    return s.replace(old, new)

EDITS = []  # (start, end, new, keep_end, tag)

# ============ 1. Introduction ============
EDITS.append((r"The ongoing growth of business operations",
 r"manual RCA struggles to keep pace with the volume, velocity, and heterogeneity of operational data \citep{8580420}.",
 r"Microservice architecture has become the \textit{de facto} standard for large enterprise software systems owing to its scalability, heterogeneous integration support, and load-balancing advantages \citep{wang2024comprehensivesurveyrootcause}, and the services built on it must provide non-stop 24/7 operation under stringent availability and reliability requirements \citep{10.1145/3510003.3510085, 10.1145/3746635}. At the heart of the debugging process is root cause analysis (RCA), which aims to identify the underlying cause of a failure \citep{10.13328/j.cnki.jos.007473}; yet in large-scale, dynamic microservice environments, manual RCA struggles to keep pace with the volume, velocity, and heterogeneity of operational data \citep{8580420}.",
 True, "intro-p1"))

EDITS.append((r"Researchers have conducted extensive work on developing automatic RCA methods.",
 r"which impairs operators' decision-making and erodes trust in the diagnostic outcomes.",
 r"Automatic RCA methods use runtime monitoring data (logs, metrics, traces) to identify the root causes of failures. Traditional methods compare monitoring data from faulty states against normal-operation baselines \citep{10.5555/2228298.2228334, 10.1145/3135974.3135977, 10.1145/3459637.3481903}; recent graph-based methods exploit the RPC dependency graph \citep{10.1145/3368089.3417066, 10.1145/3623278.3624758, 8411065}, the service causality graph \citep{10.1007/978-3-030-03596-9_1, 7820614, 7563819, 10.1145/3580305.3599392}, or knowledge/event graphs \citep{9678708, app10062166, 10740010, 10179162, 10.1007/978-3-031-14923-8_15}. Two limitations persist, however: (1)~\emph{rigid semantic interpretation and poor cross-modal adaptability}---statistical and graph-based methods rely on hardcoded thresholds or static rules and cannot bridge low-level telemetry observations (metric anomalies, trace errors, unstructured logs) with high-level failure semantics without heavy human intervention \citep{10.1145/3746635, 10.1145/3715005}; and (2)~\emph{poor interpretability}---most deep learning and graph-based methods output opaque similarity rankings or black-box embeddings, whereas SREs need interpretable, actionable diagnostic narratives to plan mitigation, and opaque outputs erode trust in the diagnosis \citep{10.1145/3695999}.",
 True, "intro-p2"))

EDITS.append((r"Large Language Models (LLMs)",
 r"generalize across complex diagnostic tasks \citep{10.5555/3600270.3602070}.",
 r"Large Language Models (LLMs) \citep{zhao2026surveylargelanguagemodels} offer a promising way past these limitations \citep{ahmed2023recommending,10.1145/3627703.3629553,10.1145/3663529.3663846}: they process unstructured textual data directly, mitigating labor-intensive manual feature engineering \citep{10.1145/3649506}, and they generalize across complex diagnostic tasks through prompted reasoning \citep{10.5555/3600270.3602070}.",
 True, "intro-p3"))

EDITS.append((r"The difficulty is that an RCA answer is not free-form text.",
 r"structural consequences of delegating quantitative graph traversal and numerical time estimation to an unconstrained exploratory language model.",
 r"The difficulty is that an RCA answer is not free-form text but a triple of a component, an occurrence time, and a fault type, and the three elements call for different kinds of reasoning. Localizing the root-cause component and estimating the occurrence time are quantitative problems over dependency graphs and anomaly streams, where misidentifying a single entity invalidates the entire diagnostic outcome; classifying the fault type is a high-level semantic task whose difficulty stems from the gap between raw telemetry metrics and domain-specific failure taxonomies. Contemporary LLM-centric architectures delegate all three elements to the model, with structural consequences: a single 21-minute fault query from the 2025 CCF AIOps Challenge \citep{2025_International_AIOPS_Challenge} spans over 24.7 million tokens across logs, metrics, and traces, far beyond any practical context window\footnote{https://www.elvex.com/blog/context-length-comparison-ai-models-2026. \textit{Gemini 3 Pro} and \textit{Llama 4 Scout} hold the crown for the largest advertised context window, at 10 million tokens each.}; and even agentic frameworks that generate code to avoid stuffing raw telemetry into prompts (e.g., RCA-agent) still spend hundreds of thousands of tokens per incident on iterative ReAct exploration, suffer trial-and-error drift, and attend to salient but non-causal anomalies \citep{xiao2024efficient, liu2023lostmiddlelanguagemodels}. The bottlenecks commonly reported for LLM-based RCA are therefore not inherent limitations of RCA itself; they are structural consequences of delegating quantitative graph traversal and numerical time estimation to an unconstrained exploratory language model.",
 True, "intro-p4"))

EDITS.append((r"The viable alternative lies not in more elaborate prompt engineering",
 r"systematically evaluates this hypothesis and validates the expected pattern.",
 r"The viable alternative is not more elaborate prompt engineering but an architecturally sound division of labor. ClusTopoRCA moves data reduction and quantitative reasoning outside the model: temporal clustering isolates the active fault event, a topology-aware scorer ranks candidate entities to identify the root-cause component, a deterministic first-anomaly anchor infers the occurrence time, and the model receives a bounded evidence block of a few hundred tokens with a focused query: given this component, this timestamp, and these anomalous symptoms, which predefined system fault type matches the observations? This decomposition yields a clear, testable hypothesis, evaluated systematically in Section~\ref{sec:rq_llm_contribution}: the LLM's diagnostic utility is proportional to the semantic distance between raw telemetry observations and the fault taxonomy---substantial when the taxonomy embodies rich domain semantics, negligible when fault names merely mirror metric attribute names.",
 True, "intro-p5"))

EDITS.append((r"A decomposition of this kind has to answer three design questions",
 r"must not let salience stand in for causation.",
 r"A decomposition of this kind must answer three design questions, stated as problems the architecture must solve rather than defects of the model. (1)~\textbf{Temporal uncertainty:} propagation delay makes the onset ambiguous---the root cause frequently precedes the first observable symptom \citep{10.1609/aaai.v38i1.27772}---so the architecture must locate the start of a fault event without an annotated timestamp. (2)~\textbf{Context budget:} whatever is handed to the model must fit in a prompt, so a multimodal window must be reduced to a bounded evidence block without relying on the model to read raw telemetry. (3)~\textbf{Signal-to-noise in the evidence:} the attributes mentioned most often during an incident usually belong to victims rather than causes, so entities must be ranked before any text is generated and salience must not stand in for causation.",
 True, "intro-p6"))

EDITS.append((r"To answer these questions, we propose \textbf{ClusTopoRCA}",
 r"synthesizing a structured, interpretable diagnostic report.",
 r"To answer these questions, we propose \textbf{ClusTopoRCA}, a \textbf{\underline{Clus}}tering-Enhanced \textbf{\underline{Topo}}logical approach to microservice failure \textbf{\underline{R}}oot \textbf{\underline{C}}ause \textbf{\underline{A}}nalysis, in which the language model is given a scoped role: its input is a bounded evidence block and its output is one element of the answer, while the model itself is used off the shelf (as shown in Fig.~\ref{fig:framework}). A preprocessing stage applies multivariate anomaly detection to the multimodal data of the fault window; temporal clustering partitions the window into candidate fault events, addressing onset uncertainty; a topology-aware stage builds a global dependency graph per event that encodes architectural dependencies with runtime anomaly awareness, and ranks entities by temporal, topological, anomaly-frequency, and causal-consistency evidence; and a structured prompt---the scorer-selected component, its deterministically anchored occurrence time, and the topological evidence---restricts the LLM to what it does best: classifying the fault type within the system's predefined vocabulary and synthesizing a structured, interpretable diagnostic report.",
 True, "intro-p7"))

EDITS.append((r"We evaluated ClusTopoRCA using three benchmark datasets from OpenRCA",
 r"an ablation that measures what the LLM stage does and does not contribute.",
 r"We evaluated ClusTopoRCA on the three OpenRCA benchmark datasets against RCA-agent, a script-generation and LLM-inference baseline, as well as two classical graph-based methods (MicroCause, CIRCA) and two recent LLM-based multi-agent systems (mABC, Flow-of-Action). Under a fair single-answer protocol with three locally served open-weight backbones and one API-served backbone, reported per backbone rather than as a per-method average, ClusTopoRCA attains the highest Total of either method on \textit{Bank} (30.15\%) and \textit{Telecom} (37.25\%) while consuming 0.4--0.7\% of RCA-agent's per-query tokens, and trails on the \textit{Market} cloud testbeds, a deficit against the GPT-4o baseline that shrinks by more than half (and narrows substantially overall) once the anomaly detector is routed by the availability of fault-free telemetry.",
 True, "intro-p8"))

EDITS.append((r"    \item \textbf{Clustering-Enhanced Topological Framework for Microservice RCA.} We propose",
 r"accurately localize root-cause components and anchor failure onsets.",
 r"    \item \textbf{Clustering-Enhanced Topological Framework for Microservice RCA.} We propose ClusTopoRCA, an end-to-end framework that decouples quantitative localization from semantic interpretation: density-based temporal clustering adaptively partitions coarse monitoring windows to isolate active fault events from background noise; a global dependency graph fuses static architecture with dynamic anomalies; and a multidimensional scorer ranks candidates by temporal, topological, frequency, and causal-consistency signals to accurately localize root-cause components and anchor failure onsets.",
 True, "contrib-1"))

EDITS.append((r"    \item \textbf{Task-Scoped LLM Synthesis and Empirical Boundary Characterization.} We establish",
 r"diminishing for literal metric violations.",
 r"    \item \textbf{Task-Scoped LLM Synthesis and Empirical Boundary Characterization.} We establish a division of labor between topological reduction and LLM reasoning: structured diagnostic evidence is packaged into a compact prompt ($\approx$1.1K tokens), reserving an off-the-shelf LLM exclusively for vocabulary-constrained fault typing and report synthesis. Element-wise ablations empirically characterize the LLM's utility boundary in RCA: its diagnostic value scales with the semantic distance between low-level telemetry observations and failure taxonomies, offering significant gains for domain-rich failures while diminishing for literal metric violations.",
 True, "contrib-2"))

EDITS.append((r"    \item \textbf{Comprehensive Empirical Evaluation Across Diverse Backbones.} We conduct",
 r"effectively overcomes model capacity bottlenecks.",
 r"    \item \textbf{Comprehensive Empirical Evaluation Across Diverse Backbones.} We evaluate on three benchmark datasets and four backbones (three local open-source models of 8.2B--20.9B parameters and one commercial API backbone) against script-generation, classical graph-based, and multi-agent baselines. ClusTopoRCA achieves the highest total scores on \textit{Bank} (30.15\%) and \textit{Telecom} (37.25\%), is the only method that resolves three-element Hard queries where all baselines fail, and reduces token consumption to below 1\% of agentic counterparts, demonstrating that architectural division of labor effectively overcomes model capacity bottlenecks.",
 True, "contrib-3"))

EDITS.append((r"The remainder of the paper is structured as follows: Section~\ref{background} introduces",
 r"concludes the paper and highlights directions for future work.",
 r"The remainder of the paper is organized as follows. Section~\ref{background} reviews the background, motivation, and design questions; Section~\ref{sec:methodology} details the four-stage framework and its algorithms; Section~\ref{sec:empirical_evaluation} presents the evaluation (RQ1--RQ6) and a case study; Section~\ref{Discussion} discusses costs, design implications, and threats to validity; Section~\ref{related_work} reviews related work; and Section~\ref{Conclusion} concludes.",
 True, "structure"))

# ============ 2. Background ============
EDITS.append((r"Root Cause Analysis (RCA) is a systematic method",
 r"automate RCA reasoning via interactive tool calls or prompt orchestration.",
 r"Root Cause Analysis (RCA) systematically identifies and classifies the underlying causes of incidents that degrade reliability and availability \citep{Heuvel2004RootCA,ong2015manufacturing}. In microservice systems---large scale, deep dependency chains, heterogeneous telemetry, frequent deployments---runtime failures and degradations are inevitable \citep{10.5555/3006357_3}, and a complete RCA answer typically comprises a \textbf{root-cause entity} (node, service, container pod, database) with an occurrence timestamp, and a specific \textbf{fault type} (e.g., CPU saturation, network packet loss, connection pool exhaustion) \citep{10.1145/3691620.3695065}. Unimodal methods rely on a single telemetry source among traces, logs, and metrics \citep{10.1145/3534678.3539041, 10179162, 10.1145/3442381.3449905} and fall short when failures propagate across modalities, so multimodal methods integrate heterogeneous signals to capture cascading failure dynamics \citep{10.1145/3459637.3481903, 10.1145/3589334.3645442, 10.1145/3695999}; recently, LLM- and agent-based approaches automate RCA reasoning via interactive tool calls or prompt orchestration \citep{10.1145/3746635, 10.1145/3627673.3680016, xu2025openrca, 10.1145/3701716.3715225, zhang2024flash}.",
 True, "bg-rca"))

EDITS.append((r"\caption{Statistical analysis of fault anomalies in \textit{Bank} system",
 r"corresponding to the network packet loss event.}",
 r"\caption{Statistical analysis of multi-dimensional anomalies (trace, metric-container, metric-application, log) in the \textit{Bank} system (18:30--19:00, March 6, 2021), detected by a multivariate anomaly detection algorithm \citep{xu2025openrca}: \textcircled{\fontsize{7}{8}\selectfont 1} anomaly-type distribution of the top-10 entities, showing how network packet loss propagated across services and components; \textcircled{\fontsize{7}{8}\selectfont 2} overall anomaly-type distribution across monitoring dimensions; \textcircled{\fontsize{7}{8}\selectfont 3} per-minute anomaly time distribution, with a concentration around 18:52 corresponding to the injected packet-loss event.}",
 True, "bg-figcap"))

EDITS.append((r"Most existing RCA solutions pay insufficient attention",
 r"interferes with accurate RCA.",
 r"Most existing RCA solutions pay insufficient attention to the selection of the failure occurrence time and the corresponding analysis window \citep{10.1145/3715005}, even though this choice directly affects RCA performance. In practice, an RCA task arrives as a natural-language query over a fixed-width window---e.g., \textit{``Within the specified time range of April 11, 2020, from 05:30 to 06:00, a failure was detected in the system. Please determine the exact root cause...''}---and the SRE does not know the exact failure timestamp, which is itself one of the core targets of the analysis. Meanwhile, the window contains a large volume of telemetry, and the resulting anomalies are numerous and spread across the entire window, interfering with accurate RCA.",
 True, "bg-mot1"))

EDITS.append((r"Fig.~\ref{fig: Statistical_Analysis} presents a comprehensive statistical analysis",
 r"a shortlist of plausible candidates to assist SREs.",
 r"Fig.~\ref{fig: Statistical_Analysis} analyzes the multi-dimensional anomalies observed in a 30-minute window of the \textit{Bank} system during a controlled fault-injection experiment in which pod \texttt{apache02} was subjected to network packet loss starting at 18:52:00 \citep{xu2025openrca}. Although \texttt{apache02} is the ground-truth root cause, its anomalous attributes are not markedly more severe than those of other entities and it ranks only within the top-10 candidates: the true root cause need not stand out in multivariate anomaly rankings, so windowed detection results must be reduced to a shortlist of plausible candidates.",
 True, "bg-mot2"))

EDITS.append((r"However, existing RCA solutions face a critical limitation",
 r"without clear guidance.",
 r"Existing RCA solutions, however, process all anomalous data across the coarse window indiscriminately. The whole-window view induces information overload: irrelevant anomalies scattered throughout the window obscure the root cause, leaving SREs to sift through a long list of suspicious entities without clear guidance.",
 True, "bg-mot3"))

EDITS.append((r"Splitting the query window and scoping the language model's responsibility is conceptually intuitive",
 r"prior to generating explanations.",
 r"Splitting the query window and scoping the language model's responsibility is intuitive, but any effective division-of-labor architecture must address three fundamental operational challenges: (1)~\emph{adaptive event segmentation without explicit onset labels}---propagation delays make root causes precede observable symptoms \citep{10.1609/aaai.v38i1.27772}, so compact fault bursts must be isolated from pre-fault background fluctuations; (2)~\emph{deterministic context reduction outside the model}---incident telemetry spans millions of tokens and processing raw streams causes context explosion or cross-batch forgetting \citep{liu2023lostmiddlelanguagemodels}, so reduction must happen deterministically before model invocation, guaranteeing a bounded evidence block regardless of telemetry volume; (3)~\emph{causal topology-driven entity ranking}---LLM attention naturally favors high-frequency symptoms \citep{xiao2024efficient}, risking misidentification of downstream victims as root causes, so candidates must be ranked by structural dependency and causal orientation before generating explanations.",
 True, "bg-req"))

EDITS.append((r"These three requirements directly motivate the four sequential stages",
 r"fully satisfied before the scoped LLM synthesis stage.",
 r"These requirements directly motivate the four sequential stages of ClusTopoRCA (Section~\ref{sec:methodology}): temporal clustering fulfills (1), topological scoring fulfills (3), and their combined reduction ensures (2) is fully satisfied before the scoped LLM synthesis stage.",
 True, "bg-req2"))

# ============ 3. Methodology ============
EDITS.append((r"To answer the three design questions raised above, we propose ClusTopoRCA, an RCA framework",
 r"We first formalize the problem (Section~\ref{sec:formulation}) and then describe each stage in detail.",
 r"To answer the three design questions, we propose ClusTopoRCA, an RCA framework for microservice failures that integrates temporal clustering, topology-aware scoring, and LLM-based reasoning, with four stages. \textbf{Data preprocessing} standardizes raw anomaly observations from metrics, logs, and traces after anomaly detection; \textbf{temporal clustering} groups temporally correlated anomalies into candidate fault events while suppressing isolated noise; \textbf{topological RCA} ranks entities by combining temporal evidence, topological influence, anomaly intensity, and causal-consistency evidence learned by regression-based hypothesis testing; and \textbf{LLM-enhanced RCA synthesis} converts the quantitative results into a structured report with fault semantics, confidence, and propagation context. We first formalize the problem (Section~\ref{sec:formulation}) and then describe each stage in detail.",
 True, "meth-overview"))

EDITS.append((r"\caption{The architecture of ClusTopoRCA. ClusTopoRCA follows a four-stage workflow",
 r"structured and actionable diagnostic reports.}",
 r"\caption{The architecture of ClusTopoRCA: a four-stage workflow that preprocesses multimodal anomaly data, isolates fault events by temporal clustering, ranks candidates with a topology-aware scorer, and synthesizes a structured diagnostic report with an LLM.}",
 True, "meth-figcap"))

EDITS.append((r"where $f_{\mathrm{pre}}$ unifies raw anomaly records into the sequence",
 r"as formalized in Eqs.~\ref{eq:answer}--\ref{eq:anchor}.",
 r"where $f_{\mathrm{pre}}$ unifies raw anomaly records into the sequence $\mathcal{N}$ (Section~\ref{sec:preprocessing}); $f_{\mathrm{clus}}$ partitions $\mathcal{N}_q$ into candidate fault events $\{\mathcal{C}_1, \dots, \mathcal{C}_K\}$ plus discarded noise (Section~\ref{sec:clustering}); $f_{\mathrm{topo}}$ scores and ranks the entities implicated by each event to decide the component $e^{*}$ and the anchored occurrence time $t^{*}$ (Section~\ref{sec:topo_rca}); and $f_{\mathrm{syn}}$ infers the fault reason $r^{*}$ and synthesizes an interpretable diagnostic report (Section~\ref{sec:synthesis}), as formalized in Eqs.~\ref{eq:answer}--\ref{eq:anchor}.",
 True, "meth-formal"))

EDITS.append((r"Data preprocessing prepares the inputs for the subsequent stages of ClusTopoRCA.",
 r"suitable for analysis.",
 r"Data preprocessing transforms heterogeneous anomaly records into a unified, temporally ordered representation suitable for analysis; without it, format inconsistencies, duplicates, and transient noise would distort downstream clustering and scoring.",
 True, "meth-pre1"))

EDITS.append((r"ClusTopoRCA first collects anomaly records from metrics, logs, and traces",
 r"preserving persistent abnormal behavior relevant to system faults.",
 r"ClusTopoRCA first collects anomaly records from the three modalities using existing multivariate time-series anomaly detection methods \citep{10.1145/3292500.3330672, 10.1145/3447548.3467075, 10.14778/3514061.3514067}, and reduces spurious observations by filtering low-frequency metric anomalies: only $(entity, attribute)$ pairs whose anomaly occurrences exceed a configurable threshold are retained, removing transient fluctuations caused by environmental disturbance or collection noise while preserving persistent abnormal behavior relevant to system faults.",
 True, "meth-pre2"))

EDITS.append((r"Because trace anomalies are naturally represented as invocation edges",
 r"consistent semantics across modalities.",
 r"Because trace anomalies are naturally represented as invocation edges rather than entity-level observations, each anomalous trace edge is converted into two entity-level records (source and target), so traces can be analyzed jointly with metric and log anomalies. Global deduplication on the tuple $(modal~type, entity, attribute, timestamp)$ removes records captured repeatedly by multiple monitoring channels, and the retained records are sorted in ascending timestamp order so downstream modules can exploit the temporal ordering of fault propagation.",
 True, "meth-pre3"))

EDITS.append((r"After anomaly detection and data preprocessing, the resulting records are sparsely distributed",
 r"rather than on all detected anomalies.",
 r"After preprocessing, anomaly records are sparsely distributed over time: some form short bursts belonging to a common underlying failure, others are isolated fluctuations unrelated to a true fault event. To answer \textbf{Question 1}, ClusTopoRCA applies temporal clustering over anomaly timestamps before RCA, so that subsequent stages operate on candidate fault events rather than on all detected anomalies.",
 True, "meth-clus1"))

EDITS.append((r"Accordingly, ClusTopoRCA employs \textbf{DBSCAN}",
 r"naturally filtered out by the clustering process.",
 r"ClusTopoRCA employs \textbf{DBSCAN} (Density-Based Spatial Clustering of Applications with Noise) \citep{10.5555/3001460.3001507} over anomaly timestamps: it identifies clusters from local density without requiring the number of fault events in advance and explicitly labels sparse observations as noise. Anomalies triggered by the same fault form dense temporal neighborhoods because propagation induces correlated abnormal signals across dependent services within a short span, whereas random or spurious anomalies remain temporally isolated and are filtered out.",
 True, "meth-clus2"))

EDITS.append((r"Formally, each anomaly record is represented by its occurrence timestamp",
 r"focusing inference on temporally coherent fault events.",
 r"Formally, each anomaly record is represented by its occurrence timestamp $\mathrm{ts}(a)$ (Section~\ref{sec:formulation}), and DBSCAN partitions the anomaly set into dense temporal groups and outliers. Each non-noise cluster is interpreted as a candidate fault event and forwarded together to the topological RCA stage, while noise records are discarded. This narrows the search space, reduces computation on irrelevant anomalies, and improves precision by focusing inference on temporally coherent fault events.",
 True, "meth-clus3"))

EDITS.append((r"The clustering process is governed by two parameters",
 r"the radius peaks at 60 seconds (Section~\ref{sec:hyperparameter_analysis}).",
 r"Two parameters govern clustering: \texttt{eps\_seconds}, the temporal neighborhood radius, and \texttt{min\_samples}, the minimum number of records required to form a cluster, encoding the assumption that one fault produces multiple correlated records within a bounded time span. We set \texttt{eps\_seconds} to 60 seconds and \texttt{min\_samples} to 3 (sensitivity in Section~\ref{sec:hyperparameter_analysis}); one minute is the \textit{de facto} standard for metric aggregation in microservice operations \citep{li2020microservice}, smoothing second-level fluctuations while still detecting anomalies promptly, and we validate the choice empirically: at least 98\% of consecutive anomaly gaps fall within 60\,s on all three systems (Section~\ref{sec:hyperparameter_analysis}).",
 True, "meth-clus4"))

EDITS.append((r"To answer \textbf{Question 2} on the model's input budget",
 r"feature-based suspicious scoring.",
 r"To answer \textbf{Question 2} on the model's input budget, ClusTopoRCA ranks candidate entities first, so that only the attributes of top-ranked anomalies are submitted to the LLM. The intuition is that a root cause is not only anomalous but also occupies a topological position from which the fault affects a broad portion of the system: in microservice environments, faults propagate along dependency relations among servers, virtual machines, services, containers, networks, operating systems, and databases, producing cascading anomalies. Topological RCA therefore combines topology-aware dependency modeling with feature-based suspicious scoring.",
 True, "meth-topo1"))

EDITS.append((r"The topological RCA module consists of two components.",
 r"temporally consistent with the observed fault propagation pattern.",
 r"The module consists of two components: a \textbf{Global Topology Graph} encoding dependency relations among entities from both architectural knowledge and runtime anomaly evidence, and a \textbf{Root Cause Scoring Model} assigning each entity a suspicious score by integrating temporal, topological, anomaly-frequency, and causal-consistency signals. Together they prioritize entities that are both structurally influential and temporally consistent with the observed fault propagation pattern.",
 True, "meth-topo2"))

EDITS.append((r"\caption{Workflow of global topology graph construction. The five-stage construction process",
 r"initialized entity and edge attributes for topological RCA.}",
 r"\caption{Workflow of global topology graph construction: \textcircled{\fontsize{7}{8}\selectfont 1} base edge definition from service-level dependencies; \textcircled{\fontsize{7}{8}\selectfont 2} bidirectional edge augmentation for reverse propagation paths (return errors, backpressure); \textcircled{\fontsize{7}{8}\selectfont 3} entity-name standardization across monitoring sources; \textcircled{\fontsize{7}{8}\selectfont 4} dynamic anomaly-edge extension from trace anomalies; \textcircled{\fontsize{7}{8}\selectfont 5} initialization of the NetworkX directed graph used for topological RCA.}",
 True, "meth-topo-figcap"))

EDITS.append((r"The \textbf{Global Topology Graph} serves as the structural basis of RCA.",
 r"instantiated with initialized node and edge attributes for subsequent scoring.",
 r"The \textbf{Global Topology Graph} captures fault-propagation paths, supports topology-derived features, and distinguishes core entities from peripheral ones. To generalize across heterogeneous deployments, ClusTopoRCA constructs it by combining static dependency modeling with dynamic augmentation from runtime anomalies (Fig.~\ref{fig:topo_graph}): base edges come from service-level dependencies; bidirectional augmentation adds reverse edges to model return-error and backpressure propagation while preserving directed semantics; entity identifiers from heterogeneous monitoring sources are standardized; anomaly-induced edges extracted from traces are incorporated; and the resulting directed graph is instantiated with initialized node and edge attributes for subsequent scoring.",
 True, "meth-topo3"))

EDITS.append((r"Three graphs with distinct edge semantics are involved and must not be conflated.",
 r"we keep the symbols separate throughout.",
 r"Three graphs with distinct edge semantics must not be conflated. The \textbf{dependency graph} $\mathcal{G}_{\text{dep}}$ is the global topology graph above, on which in/out-degrees are computed. \textbf{Fault propagation} cascades in the reverse direction along dependency edges: if a database $v$ fails, the service $u$ that depends on it and the callers above $u$ fail in succession along the reverse call path, so the reachability feature---computed on $\mathcal{G}_{\text{dep}}$---measures an entity's actual impact scope in the current event. The \textbf{causal graph} $\mathcal{G}_{\text{PC}}$ is learned from minute-level KPI series by the PC algorithm and serves only the causal-consistency dimension; its edge orientations are statistical and may disagree with both the dependency and the propagation directions. On the chain gateway$\to$service$\to$database, for instance, the dependency semantics is service$\to$database; a database fault propagates gateway$\leftarrow$service$\leftarrow$database; and the PC graph may learn database$\to$service. The three directions differ, and we keep the symbols separate throughout.",
 True, "meth-topo4"))

EDITS.append((r"The bidirectional augmentation materializes to different extents across systems",
 r"examined in the systematic graph variants of Section~\ref{sec:hyperparameter_analysis}.",
 r"The bidirectional augmentation materializes to different extents across systems, which determines how much signal the topological features carry: per query, the fraction of candidate entities whose in-degree equals their out-degree is 100\% on \textit{Telecom} (its dependency description registers every edge as bidirectional, so the graph is fully symmetric), 83\%--84\% on the two \textit{Market} cloud testbeds, and 44\% on \textit{Bank}. On \textit{Telecom} the in-degree and out-degree terms therefore sum to a constant and the topology dimension degenerates into a connectivity count; it is close to degenerate on \textit{Market}, so the non-degenerate structural signal of this dimension comes mainly from \textit{Bank}. The reading in Table~\ref{tab:topo_features} that a lower in-degree means a more upstream position is consequently a dataset-specific heuristic rather than a general property; its effect is examined in the systematic graph variants of Section~\ref{sec:hyperparameter_analysis}.",
 True, "meth-topo5"))

EDITS.append((r"\textbf{Root Cause Scoring Model} follows a common principle in graph-based RCA",
 r"into a unified weighted score.",
 r"\textbf{Root Cause Scoring Model} follows the graph-based RCA principle of fusing complementary signals rather than trusting any single indicator: dependency topology constrains propagation paths \citep{10.1016/j.jss.2019.110432, 9110353}, temporal precedence distinguishes likely origins from downstream effects \citep{8411065, LIU2021106527, ZHU2024112145}, anomaly severity ranks candidates \citep{CHEN2023107083, 10.1145/3442381.3449905, 10137078}, and an anomaly explainable away by upstream neighbors is unlikely to be the origin \citep{10.1145/3534678.3539041}. ClusTopoRCA therefore combines temporal precedence, topological influence, anomaly intensity, and causal consistency into a unified weighted score.",
 True, "meth-score1"))

EDITS.append((r"Given the constructed topology graph, ClusTopoRCA estimates the root-cause likelihood",
 r"peaks at five minutes on \textit{Telecom} and \textit{Market-2}.",
 r"Given the topology graph, ClusTopoRCA scores each entity in a multi-stage procedure. The first step is time-window filtering: for each valid cluster, anomalies are sorted by timestamp and an early anomalous minute serves as the analysis start $T_{start}$---the third distinct anomalous minute on \textit{Bank} and \textit{Telecom}, the first on the two sparser \textit{Market} testbeds---reducing sensitivity to occasional leading anomalies that precede the actual onset. The analysis window $T_{window} = T_{start} + num \times 60$ ($num$ follows the frozen configuration: 4 on \textit{Bank}, 5 on \textit{Telecom} and \textit{Market}) retains the main propagation interval while suppressing late cascades; Section~\ref{sec:hyperparameter_analysis} shows the window length is flat on \textit{Bank} within $num\in[3,10]$ and peaks at five minutes on \textit{Telecom} and \textit{Market-2}.",
 True, "meth-score2"))

EDITS.append((r"Within the filtered window, entity-level statistics are extracted",
 r"functional role of the entity within the system.",
 r"Within the filtered window, ClusTopoRCA extracts per-entity statistics: total anomaly count (abnormal intensity), earliest anomaly timestamp (temporal precedence), the dominant observed anomaly pattern (the most frequent anomalous attribute in the telemetry, not the injected fault label, supporting subsequent semantic interpretation), and entity type (functional role in the system).",
 True, "meth-score3"))

EDITS.append((r"Topological features are then computed from the global topology graph",
 r"summarized in Table~\ref{tab:topo_features}.",
 r"Three topological features then quantify each entity's structural position and impact scope (Table~\ref{tab:topo_features}): \textbf{in-degree}, the number of entities that depend on it (connectivity position in the dependency graph; the choice of direction is examined in Section~\ref{sec:hyperparameter_analysis}); \textbf{out-degree}, the extent to which it depends on downstream entities; and \textbf{reachable-node count}, the downstream abnormal entities reachable from it in the current event---its actual fault impact scope.",
 True, "meth-score4"))

# Table 1 cells
EDITS.append((r"In-degree & The number of incoming edges to the entity",
 r"depended on by 5 microservices). \\",
 r"In-degree & The number of incoming edges, i.e., upstream entities that depend on it. On \textit{Bank} and \textit{Market}, a lower in-degree indicates a more upstream position (a dataset-specific heuristic); a higher in-degree indicates a heavily depended-on sink. & A gateway with in-degree 1 (invoked only by the entry service) sits more upstream than a database with in-degree 5 (depended on by five microservices). \\",
 True, "tab-topo-row1"))
EDITS.append((r"Out-degree & The number of outgoing edges from the entity",
 r"only dependent on a database). \\",
 r"Out-degree & The number of outgoing edges, i.e., downstream entities it depends on; a higher out-degree indicates a wider dependency span where cascading failures manifest. & A service with out-degree 4 (database, cache, message queue, third-party service) has a wider span than one with out-degree 1 (database only). \\",
 True, "tab-topo-row2"))
EDITS.append((r"Reachable Node Count & The number of downstream abnormal entities reachable",
 r"entity that can reach only 2 downstream abnormal entities. \\",
 r"Reachable Node Count & The number of downstream abnormal entities reachable within the window, directly quantifying the entity's impact scope in the current event. & An entity reaching 6 abnormal downstream entities is more suspicious than one reaching 2. \\",
 True, "tab-topo-row3"))

EDITS.append((r"Because the temporal, topological, anomaly-count, and causal-consistency features lie on different scales",
 r"KPI series of the same entities.",
 r"The four dimensions lie on different scales and are normalized to $[0,1]$ before fusion: the temporal, topological, and anomaly-count dimensions over the analysis-window anomaly records, the causal-consistency dimension over the minute-level KPI series of the same entities.",
 True, "meth-norm"))

EDITS.append((r"where $t_{\min}$ and $t_{\max}$ denote the earliest and latest",
 r"assigns higher scores to entities that become anomalous earlier.",
 r"where $t_{\min}$ and $t_{\max}$ are the earliest and latest anomaly timestamps across all entities in the analysis window and $t_{\text{earliest}}$ is the entity's earliest anomaly; earlier anomalies receive higher scores.",
 True, "meth-timescore"))

EDITS.append((r"where $max_{in}$, $max_{out}$, and $max_{reach}$ are the corresponding maxima",
 r"reported in Table~\ref{tab:topo_variants} of Section~\ref{sec:hyperparameter_analysis}.",
 r"where $max_{in}$, $max_{out}$, and $max_{reach}$ are the corresponding maxima across candidates (any ratio set to zero if its denominator is zero). The in-degree term encodes the connectivity position; the frequent assumption that more-upstream entities are more suspicious does not hold uniformly---true root causes on infrastructure-heavy \textit{Telecom} sit at high-in-degree (most-depended-upon) positions, whereas service-level faults on \textit{Bank} and \textit{Market} favor upstream callers (Section~\ref{sec:hyperparameter_analysis}). Entities absent from the graph receive zero-valued topological features rather than being excluded; systematic graph variants (randomized edge directions, forced bidirectionality, zeroed topology weight, and random addition or deletion of 10\%--30\% of edges) are reported in Table~\ref{tab:topo_variants} of Section~\ref{sec:hyperparameter_analysis}.",
 True, "meth-toposcore"))

EDITS.append((r"where $max_{count}$ is the maximum anomaly count",
 r"from fusion with the causal-consistency dimension rather than from itself.",
 r"where $max_{count}$ is the maximum anomaly count in the analysis window (zero if $max_{count}=0$). The count score is a non-causal, dataset-dependent heuristic: frequent anomalies can mark either the fault source or a downstream victim, so its discriminative power comes from fusion with the causal-consistency dimension rather than from itself.",
 True, "meth-countscore"))

EDITS.append((r"\textbf{Causal-consistency Score} quantifies whether the anomaly of an entity",
 r"No ground-truth timestamp enters the causal score.",
 r"\textbf{Causal-consistency Score} quantifies whether an entity's anomaly can be \emph{explained away} by its upstream neighbors, following regression-based hypothesis testing~\citep{10.1145/3534678.3539041}; the implementation is RCAEval's PC+RHT adaptation---the regression-based hypothesis-testing framework follows CIRCA~\citep{10.1145/3534678.3539041}, while the graph itself is learned by causal-learn's PC algorithm. The input is a wide KPI frame spanning 30 minutes before to 10 minutes after the query window (71 minute-level samples, multiple KPI columns per entity), so the dimension is by definition retrospective (a strictly online variant loses at most 2.6 points, Section~\ref{sec:hyperparameter_analysis}). PC runs on the prefiltered entity columns---the top-20 entities by anomaly degree, with the SLI column always included---with the default fisher-z conditional-independence test ($\alpha{=}0.05$) and no cap on parents; CPDAG edges left undirected (32.8\%--42.9\% of all edges, varying by dataset) are oriented by a fixed rule of the implementation. The normal/fault boundary is not read from the annotation: it is the first minute at which the robust $z$-score of the system's service-level indicator (SLI) crosses the detection threshold---the same protocol as the CIRCA baseline of Section~\ref{sec:rq_baselines}---which keeps the dimension deployable from telemetry alone and the baseline comparison fair. For each entity $e$ with parent set $Pa(e)$, a linear regression of $e$'s KPI on its parents' KPIs is fitted over the 30-minute pre-anchor window (30 samples), and z-scores of the regression residuals are computed over the 5-minute residual window after the anchor (5 samples). No ground-truth timestamp enters the causal score.",
 True, "meth-causal1"))

EDITS.append((r"where $z_{e}^{(t)}$ is the residual z-score of entity $e$ at minute $t$",
 r"the entity at which the anomaly originates retains a high score.",
 r"where $z_{e}^{(t)}$ is the residual z-score of entity $e$ at minute $t$ of the fault window and $max_{z}$ is the maximum over candidates (zero if $max_z{=}0$). Parentless entities (19\%--22\% of all fits) are scored by their own KPI z-score; 3.0\%--3.6\% of fitted design matrices are rank-deficient, for which the least-squares solution remains stable, and no query raised an exception. Queries whose SLI anchor detection fails fall back to the window midpoint (2\% on \textit{Bank}, 16\% on \textit{Telecom}, 41\% on \textit{Market-1}, 27\% on \textit{Market-2}). We stress that the score is a \textbf{residual anomaly score}: with $p\approx n$ (61--71 samples $\times$ 40--70 columns), graph estimation and regression deliver limited-stability evidence, so the score captures the heuristic signal of whether an anomaly is explained by its neighbors, not a calibrated causal-test conclusion. Unlike the hand-set heuristic dimensions, it is learned from runtime data and encodes fault-propagation semantics: an entity anomalous merely because its upstream dependency failed is discounted, while the entity at which the anomaly originates retains a high score.",
 True, "meth-causal2"))

EDITS.append((r"where $W_{\text{time}}$, $W_{\text{topo}}$, $W_{\text{count}}$, and $W_{\text{causal}}$ denote the weights",
 r"contributes independently to database-type failures.",
 r"where $W_{\text{time}}$, $W_{\text{topo}}$, $W_{\text{count}}$, and $W_{\text{causal}}$ are the dimension weights and $component_{weight}$ a type-dependent weight. The causal dimension provides the dominant localization evidence at the adopted fusion weight, while the other three act as structural priors; the sensitivity of $W_{\text{causal}}$ is analyzed in Section~\ref{sec:hyperparameter_analysis}, which also shows that the topological prior contributes independently to database-type failures.",
 True, "meth-fusion"))

EDITS.append((r"\textbf{Implementation details.} In the base configuration without the causal dimension",
 r"act as a structural prior once the causal block is fused in.",
 r"\textbf{Implementation details.} Without the causal dimension, the heuristic weights $(W_{\text{time}}, W_{\text{topo}}, W_{\text{count}})$ are $(0.3, 0.4, 0.3)$ on \textit{Bank}, $(0.1, 0.8, 0.1)$ on \textit{Market}, and $(0.025, 0.025, 0.95)$ on \textit{Telecom}---where they are further multiplied by a component weight of 1.0 for database services, 0.9 for operating systems, and 0.85 for containers---calibrated on tuning queries to reflect distinct architectural profiles such as the strong concentration of anomaly bursts on database services in \textit{Telecom}. The in-degree term is reversed on \textit{Bank}/\textit{Market} (upstream preferred) but not on \textit{Telecom} (connectivity preferred), with only marginal impact (Section~\ref{sec:hyperparameter_analysis}). In the fused configuration a single global $W_{\text{causal}}{=}1.0$ gives the causal block the same total weight as the three heuristic dimensions; leave-one-system cross-validation selects $W_{\text{causal}}{=}1.0$ on every fold and held-out results are consistent with 1.0, so no per-dataset calibration of the fusion weight is needed.",
 True, "meth-impl"))

EDITS.append((r"Entities are ranked in descending order of $final_{score}$",
 r"sources of broad system impact.",
 r"Entities are ranked by $final_{score}$, and the highest-ranked entity becomes the root-cause \textbf{component}; the LLM stage that follows does not re-rank it (Section~\ref{sec:rq_llm_contribution}). Selection is a pure argmax with no near-tie margin rule; exact ties (zero float difference) are broken by a deterministic entity order, so two runs of one configuration produce byte-identical results. The topological RCA module thus combines structural dependency information with multidimensional evidence to prioritize entities that are both likely fault origins and sources of broad system impact.",
 True, "meth-rank"))

EDITS.append((r"Algorithm~\ref{alg:pipeline} corresponds line-by-line to the public implementation",
 r"shipped with the repository.",
 r"Algorithm~\ref{alg:pipeline} corresponds line-by-line to the public implementation (\texttt{offline\_scorer.py}, \texttt{run\_route\_ab.py}, \texttt{e2e\_pipeline\_test.py}); every boundary behavior---no valid cluster, no SLI alert, out-of-graph node, invalid JSON, exact ties---has a minimal reproducible contract example shipped with the repository.",
 True, "meth-algmap"))

EDITS.append((r"While the topological RCA module ranks anomalous entities",
 r"suitable for downstream reasoning and report generation.",
 r"The topological stage's output remains quantitative, which raises the third design question: how to organize these intermediate results so that the model reasons over evidence rather than over everything it was given. ClusTopoRCA therefore introduces an LLM-enhanced synthesis stage that converts the structured outputs of topological RCA into a prompt representation suitable for downstream reasoning and report generation.",
 True, "meth-syn1"))

EDITS.append((r"The purpose of the LLM-Enhanced RCA synthesis module is not to replace topological RCA",
 r"foundational principle of this collaborative architecture.",
 r"The synthesis stage augments topological RCA rather than replacing it, by assigning the three root-cause elements according to the empirical strengths of each technique: the topology-based scorer determines the root-cause \emph{component} (Section~\ref{sec:topo_rca}); the fault \emph{occurrence time} is anchored deterministically to the selected component's earliest anomaly within the isolated fault event, with the normal/fault boundary likewise detected from the service-level indicator series; and the LLM provides the qualitative interpretation---the \emph{reason} (semantic fault typing), the propagation narrative, and a confidence estimate. This assignment is validated by the element-wise analysis and controlled comparisons of Section~\ref{sec:rq_llm_contribution}: the schema requests no timestamp by design (the time is fixed by the deterministic anchor before the model is called), a constrained LLM time selection only matches the free first-anomaly anchor at the $\pm$60-second criterion (Table~\ref{tab:time_estimators}) and loses on determinism, zero token cost, and model independence, while the LLM's semantic fault typing clearly surpasses rule-based mappings from raw anomaly labels.",
 True, "meth-syn2"))

EDITS.append((r"where $\mathcal{N}_{e^{*}}$ is the set of anomaly records attributed to $e^{*}$",
 r"what Section~\ref{sec:rq_llm_contribution} measures.",
 r"where $\mathcal{N}_{e^{*}}$ is the set of anomaly records attributed to $e^{*}$ within the isolated fault event, $\mathrm{ts}(a)$ is the timestamp of anomaly $a$, $\mathcal{E}(e^{*})$ the evidence fields emitted by the topological stage, and $\mathcal{P}$ the structured prompt of Fig.~\ref{fig:prompt_template}. Neither deterministic element consults the annotation: $t^{*}$ is the first anomaly of $e^{*}$ inside the isolated event, and the normal/fault boundary of the causal dimension is detected from the SLI series. The reason $r^{*}$ is restricted to the dataset's fault-type vocabulary $\mathcal{R}$ (e.g., eight types on \textit{Bank}), turning fault typing from free-form generation into vocabulary-constrained selection: the output is directly evaluable, and hallucinated failure types outside the system vocabulary are architecturally eliminated by design. The enumerated vocabulary makes the output lexically valid, the fixed JSON schema makes it structurally machine-checkable, and whether the selected type is semantically correct is the empirical question that Section~\ref{sec:rq_llm_contribution} measures.",
 True, "meth-syn3"))

EDITS.append((r"For each valid fault cluster, ClusTopoRCA constructs a structured prompt",
 r"Fig.~\ref{fig:prompt_template} shows the instantiated template.",
 r"For each valid fault cluster, the structured prompt contains two parts: (i)~the task specification---the required output fields (fault type and a concise propagation description), anchored to the scorer-selected component and its estimated occurrence time; and (ii)~the topological evidence: the selected entity's feature values, anomaly statistics, dominant anomaly patterns, and earliest anomaly timestamps. The prompt constrains the model's reasoning to the fault event under analysis and exposes the most decision-relevant signals in compact, machine-readable form (Fig.~\ref{fig:prompt_template}).",
 True, "meth-syn4"))

EDITS.append((r"Conditioned on the prompt, an LLM performs fault-oriented reasoning",
 r"prioritized incident remediation by SREs.",
 r"Conditioned on the prompt, the LLM performs three operations: it refines the fault semantics by combining entity type with the dominant anomaly pattern, producing a more precise fault type than raw anomaly labels alone (quantified in Section~\ref{sec:rq_llm_contribution}); it summarizes the likely propagation path across dependent entities from the temporal evidence and its learned knowledge of microservice fault patterns; and it reports a calibrated confidence level to support operational risk assessment and prioritized remediation.",
 True, "meth-syn5"))

EDITS.append((r"The final output of the LLM-Enhanced RCA synthesis stage",
 r"from anomaly observation to fault understanding and remediation.",
 r"The stage's final output is a structured RCA report that is both human-readable and directly actionable: the scorer-determined component, the deterministically anchored occurrence time, the LLM-inferred fault type, the confidence level, and a concise propagation narrative. By turning quantitative results into interpretable diagnostic narratives, the synthesis stage enables operators to move directly from anomaly observation to fault understanding and remediation.",
 True, "meth-syn6"))

# ============ 4. Empirical Evaluation: Setup ============
EDITS.append((r"$\textbf{\textit{Bank}}$: The \textit{Bank} dataset presents a fault-tolerant system.",
 r"one day of the data corresponds to a fault-free scenario.",
 r"$\textbf{\textit{Bank}}$: a fault-tolerant system with 14 pods, 6 services (five across two pods each, one across four), and multiple nodes; the 14 pods are the potential root-cause components, covering eight failures across five types (CPU, memory, disk, network, JVM). It provides metrics, traces, and logs, 136 failure records, and ten days of data, one of them fault-free.",
 True, "data-bank"))

EDITS.append((r"$\textbf{\textit{Market}}$: The fault-tolerant \textit{Market} system consists",
 r"148 failure records and two days of collected data.",
 r"$\textbf{\textit{Market}}$: a fault-tolerant system with 6 server nodes, 40 pods, and 10 services (four pods each); potential root causes cover all nodes, pods, and services (a service-level failure means all its pods fail), with 15 possible failure causes (CPU, memory, disk, network, process termination, etc.). It provides metrics, traces, and logs, 148 failure records, and two days of data.",
 True, "data-market"))

EDITS.append((r"$\textbf{\textit{Telecom}}$: The \textit{Telecom} system is composed",
 r"with 4 days dedicated to fault-free observations.",
 r"$\textbf{\textit{Telecom}}$: 22 virtual-machine operating systems, 8 pods, 13 database services, 12 Redis middleware services, and business services; potential root causes cover the OSes, pods, and database services, with five failure causes in three categories (CPU, network, database). Telemetry covers traces and metrics (no logs); 51 failure records over 15 days, four of them fault-free.",
 True, "data-telecom"))

EDITS.append((r"For performance comparison, we use RCA-agent (also from OpenRCA) as our baseline method",
 r"limited primarily by the error-handling capabilities of the model.",
 r"Our primary baseline is RCA-agent (also from OpenRCA) \citep{xu2025openrca}, a multi-agent system that bypasses LLM context limits by executing code rather than processing raw telemetry: a Controller orchestrates the standard RCA workflow (anomaly detection $\rightarrow$ fault identification $\rightarrow$ root cause localization) while an Executor dynamically synthesizes and runs Python scripts against the multimodal data, the two collaborating in an iterative ReAct loop \citep{DBLP:conf/iclr/YaoZYDSN023}.",
 True, "base-rcaagent"))

EDITS.append((r"Since the classical and agentic baselines only produce a ranked list",
 r"publicly available in our repository.",
 r"Since these baselines produce only a ranked list of root-cause \emph{components}, we evaluate them on component localization with top-$k$ accuracy ($k\in\{1,3\}$) against the ground-truth component in record.csv, over each dataset's official candidate inventory. CIRCA requires an alert time to anchor its analysis window and MicroCause by design does not consume one; where a method requires it, we derive it from the SLI series with the same detector that anchors ClusTopoRCA (first minute with robust $z\geq3$ against a 30-minute baseline), so every method receives the same temporal information and none is handed the annotated fault time it is asked to predict. mABC and Flow-of-Action are re-implemented on the OpenRCA telemetry following their published designs with GLM-4.5 as the backbone and only the query window as input. All baseline implementations, adaptation details, and per-query outputs are publicly available in our repository.",
 True, "base-protocol"))

EDITS.append((r"The revised pipeline is evaluated with four backbones.",
 r"the prompt never carries raw telemetry.",
 r"The pipeline is evaluated with four backbones. Three are open-weight models served locally on a single NVIDIA RTX 4090 through Ollama (8K-token context): Qwen3-8B (\texttt{qwen3:8b}, Q4\_K\_M, 8.2B parameters, 5.2\,GB), Qwen3-14B (\texttt{qwen3:14b}, Q4\_K\_M, 14.8B, 9.3\,GB), and GPT-OSS-20B (\texttt{gpt-oss:20b}, MXFP4, 20.9B, 13\,GB); the fourth, GLM-5.3-Flash (\texttt{GLM-5.3-Flash}), is API-served with a 128K context. All four are used as released---no fine-tuning, adapter, distillation, or in-context demonstration---so every reported number comes from a model whose weights we did not touch. Local deployment is the primary setting: it makes the pipeline reproducible offline, turns the token comparison of Section~\ref{discussion_cost_analysis} into a wall-clock argument rather than an API bill, and the 2.5$\times$ size span of the local models lets RQ1 report how much the backbone matters. The synthesis prompt carries one component, one timestamp, and a handful of evidence fields, so 8K tokens suffice and raw telemetry never enters the context.",
 True, "base-llm"))

EDITS.append((r"In OpenRCA, each failure record across all datasets is standardized",
 r"\textbf{Hard} (triple-element root cause).",
 r"OpenRCA standardizes each failure record into a natural-language query specifying dataset and time range, with a root cause of one to three elements (occurrence time, fault reason, fault type... component), giving seven task categories (3 single-, 3 dual-, and 1 triple-element). We adopt the benchmark's structural difficulty labels---\textbf{Easy} (one element), \textbf{Mid} (two), \textbf{Hard} (three)---which classify task structure, not effectiveness.",
 True, "metric-tasks"))

EDITS.append((r"\textbf{Absolutely Correct} denotes the percentage of queries that are fully resolved.",
 r"reported separately as component hit@k.",
 r"\textbf{Absolutely Correct} is the percentage of queries fully resolved; \textbf{Partial Correct} is the percentage with at least one but not all required elements correct (for Easy time tasks, partial credit requires the identified moment to fall near the ground truth); \textbf{Total} is their sum. Component localization is reported separately as component hit@$k$.",
 True, "metric-defs"))

EDITS.append((r"\textbf{Pinned scoring protocol and result reconciliation.} Our per-query score",
 r"under which all conclusions are unchanged.",
 r"\textbf{Pinned scoring protocol and reconciliation.} Our per-query score coincides with the official OpenRCA scorer (\texttt{main/evaluate.py}), pinned at commit \texttt{04552d3d5693} (2025-02-24): regex extraction of predicted triples, best-permutation alignment, a $\leq$60-second time criterion, and zero score on root-cause-count mismatch (never triggered under our single-answer protocol). Upstream has since modified only the aggregation layer (redefining ``Partial Accuracy'' as the mean per-query score; per-query core unchanged); we report the mutually exclusive Absolutely/Partially Correct counts rather than the mean-score aggregate. Every cell of the main, ablation, routing, and element tables is regenerated from a single frozen set of prediction files by \texttt{baselines/freeze\_results\_rev1.py} and is traceable to query IDs and denominators (artifacts in \texttt{results/rev1\_audit/}); all recomputed values match the paper. Two accounting details are disclosed: (i)~no query was silently dropped in the end-to-end main experiments (all 16 configuration files have full row counts; only 1--2 invalid model outputs per backbone, counted as zero); (ii)~in the ablation batch, 8 configurations each missed 1--6 queries whose pipeline produced no answer, and we report denominators of actually produced queries (the artifacts also provide full-denominator values, differing by $\leq$0.71 points, under which all conclusions are unchanged).",
 True, "metric-pinned"))

EDITS.append((r"We employ OmniTransfer \citep{10.1145/3702984} for multivariate time series anomaly detection",
 r"an NVIDIA GeForce RTX 4090 GPU.",
 r"We employ OmniTransfer \citep{10.1145/3702984} for multivariate anomaly detection and implement ClusTopoRCA as a fixed four-stage Python pipeline with no agent framework---exactly one model call per query, issued after the reduction is complete. The implementation is public\footnote{https://github.com/grampus-whcz/ClusTopoRCA}. The synthesis call uses temperature 0 and a fixed JSON schema. Experiments ran on an Ubuntu 22.04 server with an AMD EPYC 7402 (96 vCPUs), 503\,GB of RAM, and an NVIDIA RTX 4090 GPU.",
 True, "base-impl"))

# ============ 5. RQ1 ============
EDITS.append((r"\caption{Top-1 accuracy under the fair single-answer protocol (\%).",
 r"this mechanism does not apply to the three lower RCA-agent rows.}",
 r"\caption{Top-1 accuracy (\%) under the fair single-answer protocol; both methods return exactly one answer per query and cannot benefit from a larger candidate set. Rows are reported per backbone and never averaged, because the two systems were not run with the same set of models. The four upper rows are ClusTopoRCA; the three lower rows are RCA-agent recomputed from its released per-query outputs under the identical protocol. ClusTopoRCA's component is decided by the scorer (component hit@1: Bank 27.21, Telecom 21.57, Market-1 2.86, Market-2 12.82) and its time is anchored to that component's first anomaly, so its four rows differ only in the fault-reason element; this mechanism does not hold for the RCA-agent rows. Natural pairings within a model family: Qwen3-14B vs.\ Qwen3-235B and GLM-5.3-Flash vs.\ GLM-4.7; GPT-4o has no local counterpart and is listed for completeness.}",
 True, "rq1-caption"))

EDITS.append((r"Table~\ref{tab:dataset_accuracy_comparison_separated} reports the comparison per backbone",
 r"let the reader match families.",
 r"",
 True, "rq1-duppara"))

EDITS.append((r"Read this way, the verdict changes on two of the three datasets.",
 r"an eighteen-point loss on the third.",
 r"Read per backbone, the verdict changes on two of the three datasets. On \textit{Bank} the best run of either method is ours (Qwen3-8B, 30.15\% Total) against 27.94\% for RCA-agent's strongest backbone (Qwen3-235B); on \textit{Telecom} the margin is wider (37.25\% against 33.33\%) and comes from the smallest model we run; on \textit{Market} the direction reverses (12.84\% for Qwen3-14B against 29.05\% for GLM-4.7), and no backbone of ours closes the gap. The family pairings sharpen the reading: Qwen3-14B---a 14.8B model on one GPU---is within one point of Qwen3-235B on \textit{Bank} (28.68 against 27.94), fourteen points ahead on \textit{Telecom} (33.33 against 19.61), and three points behind on \textit{Market} (12.84 against 15.54); the GLM pairing is a near-tie on the first two datasets (27.94 against 26.47, and 33.33 against 33.33) and an eighteen-point loss on the third.",
 True, "rq1-verdict"))

EDITS.append((r"Three properties of our own rows carry the argument.",
 r"under the identical substitution.",
 r"Three properties of our own rows carry the argument. First, the component and the occurrence time are model-independent: all four backbones localize the same 27.21\% of \textit{Bank} queries and 21.57\% of \textit{Telecom} queries and anchor the same times (0.115 and 0.097 against the 60-second criterion), so the spread across the four rows (27.21--30.15 on \textit{Bank}) comes entirely from the fault-reason element (0.205--0.244). Second, that spread is narrower than RCA-agent's own (18.38--27.94 on \textit{Bank}, 11.76--33.33 on \textit{Telecom}, 15.54--29.05 on \textit{Market}): fixing the component and the time converts backbone choice from a first-order factor into a second-order one. Third, the four backbones are statistically indistinguishable (no pairwise McNemar test reaches significance, $p\geq0.12$ in all six pairs): only the reason element can move, and the apparent lead of Qwen3-8B comes from a single task type---reason-only queries, where it answers 7 of 22 correctly on \textit{Bank} against 4 of 22 for GPT-OSS-20B, and 7 of 10 on \textit{Telecom} against 3 of 10. The defensible reading is therefore not that the smallest model is superior but that, once the component and time are anchored upstream, scaling beyond eight billion parameters yields diminishing returns, because the primary bottleneck lies in component localization rather than fault typing; the three larger backbones serve as an architectural control, since drastically altered scores would mean the model was compensating for upstream localization rather than performing vocabulary-constrained typing. RCA-agent makes the point quantitative: across its three backbones its Total shifts by 9.6 points on \textit{Bank} and 21.6 on \textit{Telecom}, because in an exploratory agent the model \emph{is} the localization engine, whereas ours shifts by only 2.9 and 3.9 points under the identical substitution.",
 True, "rq1-properties"))

EDITS.append((r"\textit{Market} remains the exception, and its cause lies upstream of the scorer.",
 r"trained on normal data.",
 r"\textit{Market} remains the exception, and its cause lies upstream of the scorer. The testbeds lack fault-free telemetry, so the detector is trained on neighbouring days that already contain faults; the resulting anomaly rate forces the candidate prefilter to keep only a small pool in which the ground-truth entity is often missing. Once the component is missing from the candidate set, no downstream stage can recover it: the component hit@1 stays at 2.86\% and 12.82\% and all four rows land between 10.81\% and 12.84\% regardless of model size. RCA-agent is less exposed to this failure because it reads raw telemetry directly instead of relying on a detector trained on normal data.",
 True, "rq1-market"))

EDITS.append((r"\textbf{Answer to RQ1:} Under the fair single-answer protocol, with three locally served open-weight models",
 r"no statistically significant benefit under our scoped division of labor.",
 r"\textbf{Answer to RQ1:} ClusTopoRCA attains the highest Total of either method on \textit{Bank} (30.15\% with Qwen3-8B against 27.94\% for RCA-agent's strongest backbone) and on \textit{Telecom} (37.25\% against 33.33\%), and trails on \textit{Market} (12.84\% against 29.05\%), where the missing fault-free telemetry starves the candidate pool. Across our four backbones the Total spans 2.9--3.9 points per dataset---far narrower than RCA-agent's own three-backbone range---and the four backbones are statistically indistinguishable from one another ($p\geq0.12$ for every pair): once the component and occurrence time are fixed upstream, scaling model parameters beyond 8B provides no statistically significant benefit under our scoped division of labor.",
 True, "rq1-answer"))

# ============ 6. RQ2 ============
EDITS.append((r"\caption{Top-1 accuracy by task difficulty (Easy = 1 element, Mid = 2, Hard = 3) on the \textit{Bank} dataset",
 r"this does not hold for the three RCA-agent rows.}",
 r"\caption{Top-1 accuracy by task difficulty (Easy = 1 element, Mid = 2, Hard = 3) on \textit{Bank}, per backbone, under the fair single-answer protocol (Correct/Partial, \%). The four upper rows are ClusTopoRCA and the three lower rows are RCA-agent. ClusTopoRCA's backbones localize the same components and anchor the same times, so its rows differ only in the fault-reason element; this does not hold for the RCA-agent rows.}",
 True, "rq2-caption"))

EDITS.append((r"Table~\ref{tab:handle_complex_RCA} separates the \textit{Bank} results",
 r"measure only the fault-reason element.",
 r"Table~\ref{tab:handle_complex_RCA} separates the \textit{Bank} results by the number of elements a query asks for, per backbone. Because the component and the time are fixed before the LLM is called, differences between difficulty levels measure how much of an answer the pipeline completes once it has located the fault, and differences among our four rows measure only the fault-reason element.",
 True, "rq2-read"))

EDITS.append((r"On single-element Easy queries the pipeline solves",
 r"come from its occasional time-proximity credit.",
 r"On Easy queries the pipeline solves 19.35\% to 24.19\% outright against 9.68\% to 16.13\% for RCA-agent's three backbones. Easy queries on \textit{Bank} are dominated by component requests, so the margin is essentially the scorer's localization accuracy: once the component is ranked first, the answer is complete, whereas RCA-agent must locate it by writing code over raw telemetry and its search admits more false positives on the fourteen pods. Partial credit is near zero for both methods, as expected for a single target element (RCA-agent's small nonzero partials come from occasional time-proximity credit).",
 True, "rq2-easy"))

EDITS.append((r"Two-element Mid queries remove that advantage",
 r"more often than the generated search does.",
 r"On Mid queries the Correct column converges and the Partial column separates the designs. Ours solve 1.75\% to 5.26\% outright (RCA-agent 5.26\% on every backbone) but reach 28.07\% to 33.33\% partial against 19.30\% to 29.82\%. A Mid answer is complete only when both members of the requested pair are right, so the intersection is small for everyone; the Partial column is where the designs separate, because a correct component with a wrong reason still earns credit, and the scorer supplies the correct component more often than the generated search does.",
 True, "rq2-mid"))

EDITS.append((r"Three-element Hard queries separate the designs in kind rather than in degree.",
 r"decides the element that was missing.",
 r"On Hard queries the designs separate in kind rather than in degree. Three of our four backbones solve 17.65\% outright and the fourth 11.76\%, while RCA-agent solves none on any backbone (partial 23.53\% to 35.29\%). The mechanism is the deterministic anchor: a Hard answer is complete only if component, reason, and minute agree, and queries for which the pipeline already had the first two become complete once the anchor places the third inside the 60-second window. The identical Hard Correct rate across three backbones is expected, because the anchor, not the model, decides the element that was missing.",
 True, "rq2-hard"))

EDITS.append((r"The movement between the two accuracy notions follows from the same mechanism.",
 r"rather than of a loss of diagnostic capability.",
 r"The movement between the two accuracy notions follows from the same mechanism: from Easy to Mid the Correct rate falls and the Partial rate rises because a second element must now agree, and from Mid to Hard the Partial rate falls (28.07--33.33 to 17.65--23.53) as the anchor converts would-be partial answers into complete ones---the signature of the anchor at work, not of a loss of diagnostic capability.",
 True, "rq2-move"))

EDITS.append((r"\textbf{Answer to RQ2:} Under the fair top-1 protocol, ClusTopoRCA outperforms RCA-agent",
 r"converts partially correct candidate answers into fully correct diagnostic triples.",
 r"\textbf{Answer to RQ2:} ClusTopoRCA outperforms RCA-agent on Easy (19.35--24.19\% against 9.68--16.13\% fully correct, on every backbone) and on Hard (11.76--17.65\% against 0.00\% on every backbone), and is competitive on Mid (Correct comparable at 1.75--5.26\% against 5.26\%; Partial higher at 28.07--33.33\% against 19.30--29.82\%). On three-element queries only the deterministic time anchor reliably converts partially correct candidates into fully correct diagnostic triples.",
 True, "rq2-answer"))

# ============ 7. RQ3 ============
EDITS.append((r"\caption{Ablation on \textit{Bank} in the deployable configuration, over four backbones.",
 r"re-sampled independently across batch runs.}",
 r"\caption{Ablation on \textit{Bank} in the deployable configuration, over four backbones. \emph{Full}: complete pipeline; \emph{w/o clustering}: the scorer sees the whole window; \emph{w/o scorer}: the LLM chooses the component from the same candidate evidence (isolating scorer-vs.-model selection; the topology-only ablation is the \emph{drop\_topo} row of Table~\ref{tab:topo_variants}). The hit@1 column is model-independent and shared across backbones for the first two variants; the w/o-scorer row gives the range over backbones. Values are the official seven-task Total (\%); \emph{Full} is measured in this batch and differs from Table~\ref{tab:dataset_accuracy_comparison_separated} by $-1.26$ to $+1.47$ points across backbones because the fault-reason element is re-sampled independently across batch runs.}",
 True, "rq3-caption"))

EDITS.append((r"Table~\ref{tab:ablation} removes one stage at a time and reruns the full evaluation",
 r"but the choice of component is delegated to the LLM.",
 r"Table~\ref{tab:ablation} removes one stage at a time and reruns the full evaluation on all four backbones, so that each stage is credited with its own contribution: without clustering the scorer still ranks entities, but over a window containing early unrelated anomalies; without the scorer the pipeline still clusters, but the component choice is delegated to the LLM.",
 True, "rq3-read"))

EDITS.append((r"Removing the scorer (so that the model chooses the component directly)",
 r"not its candidate construction.",
 r"Removing the scorer is the more damaging change on every backbone. Localization falls from 0.272 to 0.059--0.081 (a loss of 19 to 21 points) and Total to 10.29--16.91\%, between 11 and 19 points below the full pipeline. The damage is structural: with candidate evidence but no ranking, the model tends to select the entity carrying the most anomalies, which in a propagating fault is usually a downstream victim that receives the traffic of every failing call; the scorer avoids this error because the count dimension is only one of four and the causal dimension discounts anomalies explained by upstream neighbours. A direct selection experiment quantifies the weak link: handing the scorer's fixed top-5 candidates to the LLM for selection raises component hit from 0.272 to 0.427 (exact McNemar $p<0.001$, denominator 136)---candidate construction is sound, and the scorer's single-point decision, not the candidate pool, is the pipeline's weak link.",
 True, "rq3-scorer"))

EDITS.append((r"Removing the temporal clustering stage is milder but still decisive",
 r"load-bearing rather than cosmetic: without it the method falls behind the baseline.",
 r"Removing temporal clustering is milder but still decisive. Localization falls from 0.272 to 0.193---a uniform loss of 7.9 points, identical across backbones because the scorer, not the model, produces it---and Total to 20.74--25.56, below RCA-agent's three-backbone mean (24.26) for three of the four backbones. The mechanism is temporal: without clustering, the analysis window and candidate statistics are computed over the whole query window, so anomalies preceding the fault by tens of minutes enter the temporal and count dimensions, and early noisy entities outrank the one that actually failed. Clustering is load-bearing rather than cosmetic.",
 True, "rq3-cluster"))

EDITS.append((r"\caption{Clustering-strategy ablation: alternative event-isolation strategies",
 r"(exact McNemar, all $p\geq0.31$).}",
 r"\caption{Clustering-strategy ablation: alternative event-isolation strategies with the downstream scorer, causal fusion, and evaluation protocol held fixed. \emph{full}: DBSCAN over anomaly timestamps (deployed); \emph{fixed}: a single trailing 5-minute window; \emph{equal}: the query window split into six equal 5-minute segments; \emph{topo}: temporal DBSCAN (120\,s) followed by splitting into weakly-connected components of the anomalous entities on the global topology graph. Component hit@1 (identical inputs, identical RHT fusion); no alternative differs significantly from \emph{full} (exact McNemar, all $p\geq0.31$).}",
 True, "rq3-cluscap"))

EDITS.append((r"A natural question is whether the density-based clustering itself matters",
 r"the detector-starved candidate pool rather than event isolation.",
 r"Table~\ref{tab:clustering_variants} replaces the clustering stage with three alternatives, holding the downstream scorer, causal fusion, and protocol fixed. No alternative improves on the deployed configuration (all paired differences within noise, $p\geq0.31$): on the seven-task Total the fixed window loses 1.5 points on \textit{Bank} and 13.7 on \textit{Telecom}, where faults are injected away from the window end, and equal-width segmentation loses 5.2 points on \textit{Bank} by fragmenting events across segment boundaries. The topology-aware variant is statistically indistinguishable from deployed temporal clustering on every dataset (identical Total on \textit{Telecom}): the clustering stage is necessary but insensitive to the precise algorithm, and density-based temporal clustering is its simplest adequate instantiation. On \textit{Market-1} all four strategies coincide, because the bottleneck is the detector-starved candidate pool rather than event isolation.",
 True, "rq3-clusvar"))

EDITS.append((r"\textbf{Mechanism decomposition: noise removal or window re-selection.} The reviewers observed",
 r"not through the scorer's ranking.",
 r"\textbf{Mechanism decomposition: noise removal or window re-selection.} The reviewers observed that a 60-second radius labels only 0.1\%--1.0\% of records as noise, so the localization gain cannot plausibly come from noise filtering; a controlled decomposition confirms the objection and identifies the actual mechanism (Table~\ref{tab:clustering_decomp}). Deleting only the DBSCAN noise records while scoring the whole window as a single cluster changes not a single top-1 across all 335 queries (zero discordant pairs), whereas re-selecting the analysis window to the selected event's time span (keeping every record inside it, noise included) reproduces the deployed benefit---on \textit{Bank} the seven-task Total matches the deployed configuration exactly, and on \textit{Telecom} window re-selection (0.2353) beats per-cluster separation (0.1765) 3--0 ($p{=}0.125$); separating clusters on top of window re-selection adds no measurable increment (all $p\geq0.13$). The clustering stage's entire scorer-level value therefore lies in \textbf{aligning the analysis window with the fault event}; correspondingly, the gap statistics of Table~\ref{tab:gap_stats} support 60\,s as the radius that keeps one event together, not as evidence about the amount of noise removed. At the scorer level alone, the whole-window single cluster is statistically indistinguishable from the deployed configuration (all $p\geq0.31$): the end-to-end loss from removing clustering operates through the downstream evidence (the time anchor and the evidence span entering the prompt), not through the scorer's ranking.",
 True, "rq3-mech"))

EDITS.append((r"The spread across backbones is itself informative.",
 r"that element is worth at most a few points.",
 r"The spread across backbones is itself informative: the full pipeline moves by 1.40 points across backbones (28.15--29.55), the scorer-retaining de-clustering variant by 4.82 (20.74--25.56), and the scorer-removed variant by 6.62 (10.29--16.91). Once the scorer is removed, the model's identity starts to matter for the component as well; while it is present, the model can only move the reason element, worth at most a few points.",
 True, "rq3-spread"))

EDITS.append((r"\textbf{Answer to RQ3:} Both stages are necessary, and the two are not interchangeable.",
 r"reproduces the full benefit.",
 r"\textbf{Answer to RQ3:} Both stages are necessary, and the two are not interchangeable. Removing temporal clustering costs 2.6 to 8.8 points of Total and 7.9 points of localization on every backbone, dropping three of four backbones below RCA-agent, because the scorer then ranks over a window polluted by early irrelevant anomalies. Removing the scorer costs 11 to 19 points of Total and 19 to 21 points of localization, delegating the component choice to the LLM---the behavior the pipeline is designed to avoid. Backbone spread grows from 1.40 points (full) to 4.82 (without clustering) to 6.62 (without scorer), quantitatively showing that upstream topological localization isolates the pipeline from backbone-dependent variance. Neither fixed windows nor equal-width segmentation improves on the deployed clustering ($p\geq0.31$), and a topology-aware variant is indistinguishable from it (Table~\ref{tab:clustering_variants}); the mechanism decomposition (Table~\ref{tab:clustering_decomp}) shows the gain comes from aligning the analysis window with the fault event rather than from noise filtering.",
 True, "rq3-answer"))

# ============ 8. RQ4 ============
EDITS.append((r"\textbf{Temporal clustering parameters.} Both clustering parameters are calibrated",
 r"the high-value region is not a plateau.",
 r"\textbf{Temporal clustering parameters.} Both parameters are calibrated against the structure of the anomaly stream rather than by search, sweeping the heuristic-only scorer with the causal dimension fixed at its validated value. The neighborhood radius peaks at 60 seconds (Fig.~\ref{fig:hyperparameter}(a)): at 15--30 seconds under-clustering drives the \textit{Telecom} component hit@1 as low as 0.059 (0.216 at 60 s, a 15.7-point spread over about 8 of 51 queries), and beyond two minutes over-clustering degrades monotonically (\textit{Telecom} drops to 0.137 at 300 s). The two ends fail for opposite reasons: a radius below fifteen seconds splits one fault burst into several clusters whose fragment rankings the scorer must then reconcile, while a radius above two minutes merges anomalies from different faults and contaminates one event's ranking with another's. Table~\ref{tab:gap_stats} shows why one minute is the natural lower bound of the plateau: 98.1\% to 99.5\% of consecutive anomaly gaps are shorter than 60 seconds, so a one-minute radius keeps a burst together while discarding almost no telemetry (0.1\%--1.0\% of records labelled noise). Fig.~\ref{fig:hyperparameter}(b) sweeps the minimum cluster size: between 2 and 5 it moves localization by at most 2.0 points on \textit{Bank}, \textit{Telecom}, and \textit{Market-1} (about 2, 1, and 0 queries), while 8 degrades \textit{Market-2} significantly (0.128 to 0.039, 7 of 78 queries).",
 True, "rq4-clus"))

EDITS.append((r"Fig.~\ref{fig:hyperparameter}(c) sweeps the analysis-window length.",
 r"while the one-minute window leaves too few records inside for the anomaly-count dimension to discriminate.",
 r"Fig.~\ref{fig:hyperparameter}(c) sweeps the analysis-window length: on \textit{Bank} the curve is flat across 3 to 10 minutes (0.0882); \textit{Telecom} rises from 0.137 at one minute to 0.216 at five and saturates; \textit{Market-2} peaks at five minutes (0.128) and falls back to 0.064 at ten. We keep the frozen configuration (four minutes on \textit{Bank}, five elsewhere) because it already lies at or near each dataset's peak, rather than searching the window per dataset.",
 True, "rq4-window"))

EDITS.append((r"\textbf{Fusion weight and in-degree direction.} The weight of the causal block",
 r"a loss of 4.0 points on one dataset instead of selecting the weight per dataset on the evaluation queries.",
 r"\textbf{Fusion weight and in-degree direction.} The causal block uses a single global value, $W_{\text{causal}}{=}1.0$, for every dataset. A sweep over $\{0,0.1,0.3,0.5,0.7,1.0,1.5,2.0\}$ shows why this is a compromise: on \textit{Bank} the causal dimension is the dominant localization signal (hit@1 rises from 0.096 heuristic-only to 0.272); \textit{Market-2} saturates from 0.7 onwards; and \textit{Telecom} prefers a smaller causal weight (0.275 at $W_{\text{causal}}\in\{0.1,0.3\}$ against 0.235 at 1.0---this sweep ran in a separate batch from Table~\ref{tab:baseline_comparison}'s 0.216, the difference stemming from batch non-determinism under temperature-zero sampling with identical candidate inventories). The reason is \textit{Telecom}'s weight structure: the count dimension carries 0.95 of the heuristic block, and its dense database bursts are already separated by the count dimension, so a larger causal block only adds a noisier signal. We accept a loss of 4.0 points on one dataset instead of selecting the weight per dataset on the evaluation queries.",
 True, "rq4-fusion"))

EDITS.append((r"\textbf{Graph direction and structure variants.} Under identical candidate sets",
 r"highly robust to missing and spurious edges.",
 r"\textbf{Graph direction and structure variants.} Under identical candidate sets, causal fusion, and input windows, five classes of graph variants leave the outcome essentially unchanged (Table~\ref{tab:topo_variants}). Randomizing every edge direction (10 seeds) does not change the component hit@1 on any dataset (0.2654 vs.\ 0.2721 on \textit{Bank}) and is the identity operation on fully symmetric \textit{Telecom}; forcing every edge to be bidirectional costs \textit{Bank} only 0.2647; zeroing the topology weight costs 1.5 points on \textit{Bank} and 1.3 on \textit{Market-2} (nothing on \textit{Telecom}, where the features are degenerate, or \textit{Market-1}, where the candidate pool is the bottleneck); and randomly adding or deleting 10\%--30\% of edges moves \textit{Bank} between 0.2596 and 0.2691 (at most 1.3 points) and leaves the others unchanged. Three conclusions follow: edge directions alone carry no localizable signal; the topology dimension's independent contribution is small and concentrated on \textit{Bank} and \textit{Market-2}; and the pipeline is highly robust to missing and spurious edges.",
 True, "rq4-graph"))

EDITS.append((r"\textbf{Detector dependence.} The pipeline inherits its candidate pool",
 r"the property the ablation was designed to test.",
 r"\textbf{Detector dependence.} The pipeline inherits its candidate pool from the upstream detector, and a swap experiment quantifies what that inheritance costs. Replacing the learned metric-side detector with a rule-based one that thresholds each attribute against a thirty-minute baseline reduces the component hit@1 on \textit{Bank} (0.272 to 0.213) and \textit{Telecom} (0.216 to 0.098) but raises it on \textit{Market-1} (0.029 to 0.086) and \textit{Market-2} (0.128 to 0.141). The sign follows the availability of fault-free training data: where such data exists the learned detector earns six to twelve points, and where it does not, as on both \textit{Market} testbeds, the simple detector is the better of the two. The downstream stages degrade rather than fail in both cases, which is the property the ablation was designed to test.",
 True, "rq4-detector"))

EDITS.append((r"Because the sign is predictable from a property of the dataset",
 r"and the rule-based detector when it is not.",
 r"Because the sign is predictable from a dataset property rather than from the query, the choice can be routed rather than tuned. Table~\ref{tab:routing} repeats the end-to-end evaluation on the two testbeds with the rule-based detector: routing recovers 4.7 to 6.1 points of Total on \textit{Market} (moving the four backbones from 10.81--12.84 to 16.22--17.57) and lifts the time element, because the anchor follows the anomaly stream the detector produces (0.025 to 0.050 on \textit{Market-1}, 0.028 to 0.083 on \textit{Market-2}). The gap to RCA-agent's GPT-4o backbone shrinks by more than half (7.4--9.5 points down to 2.7--4.1), and the overall gap to its strongest GLM-4.7 backbone narrows from 16.21 to 11.48. Paired per-query checks show the rule detector's exact-accuracy rate rising from 0/70 to 3/70 on \textit{Market-1} ($p=0.25$) and from 1/78 to 5/78 on \textit{Market-2} ($p=0.22$)---consistent in direction but not significant at these sample sizes (overlapping 95\% Wilson intervals). The routing rule we would deploy is therefore straightforward: use the learned detector when fault-free telemetry is available for training, and the rule-based detector when it is not.",
 True, "rq4-routing"))

EDITS.append((r"\textbf{Input and structure sensitivity of the causal dimension.} Two further questions",
 r"does not depend on future data.",
 r"\textbf{Input and structure sensitivity of the causal dimension.} Two further questions: how much history the PC learning window needs, and whether the learned causal structure is necessary at all. The history-length sweep (upper panel of Table~\ref{tab:pcrht_sensitivity}) shows that 30 minutes is not a plateau midpoint: \textit{Bank} peaks at 60 minutes (+2.9 points), \textit{Market-2} degrades monotonically with longer history ($-$5.1 points), and \textit{Telecom} and \textit{Market-1} are essentially flat. We do not adopt 60 minutes, because re-selecting the history on held-out data would add a new selection freedom and the single global configuration already sits at or near each dataset's peak. The structure variants (lower panel) give a symmetric picture: the PC graph provides a genuine net gain on \textit{Bank} (+4.4 points over parent-free z-scores) and \textit{Market-2} (+6.4), but is actively harmful on \textit{Telecom} ($-$3.9; both PC-free controls reach 0.2745)---consistent with the total degeneracy of that system's topological features and with its preference for a smaller causal weight in the fusion sweep. Finally, the deployed configuration uses telemetry up to 10 minutes after the query window (retrospective); a strictly online control without post-window data loses at most 2.6 points (\textit{Bank} and \textit{Market-1} unchanged).",
 True, "rq4-causal"))

EDITS.append((r"\textbf{Answer to RQ4:} Both clustering parameters are robust in the deployable configuration",
 r"the simpler rule-based detector is better where it cannot.",
 r"\textbf{Answer to RQ4:} Both clustering parameters are robust in the deployable configuration: \texttt{min\_samples} moves localization by at most 2.0 points between 2 and 5 on three of the four datasets (8 degrades \textit{Market-2}); the radius peaks at 60\,s and degrades on both sides, which the anomaly-gap distribution supports (98\%+ of same-fault gaps fall within one minute); and the frozen window (4 minutes on \textit{Bank}, 5 elsewhere) sits at or near each dataset's peak. A single global fusion weight $W_{\text{causal}}{=}1.0$ needs no per-dataset tuning, and graph direction/structure variants do not change the outcome (Table~\ref{tab:topo_variants}). The causal dimension is insensitive to post-window data (online variant loses at most 2.6 points), though its contribution is system-dependent---on \textit{Telecom} the PC structure is a negative contributor, which we disclose (Table~\ref{tab:pcrht_sensitivity}). Detector quality is the one parameter that matters asymmetrically: the learned detector earns 6 to 12 points where it can be trained, and the simpler rule-based detector is better where it cannot.",
 True, "rq4-answer"))

# ============ 9. RQ5 ============
EDITS.append((r"A central question for an LLM-augmented pipeline is whether the LLM stage improves diagnostic accuracy",
 r"and the full pipeline that reserves each element for the stronger stage.",
 r"A central question for an LLM-augmented pipeline is whether the LLM stage improves accuracy or merely reformats the quantitative results. We answer it with two analyses: (1)~a \textbf{w/o-LLM variant} that maps the scorer's output directly to an answer (top-1 entity as component, its first anomaly as time, a rule-mapped fault type from the dominant anomalous attributes) without any LLM call; and (2)~an \textbf{element-wise decomposition} of every prediction into the three RCA elements (time within 60\,s; component and reason exact match), comparing the rule mapping, the LLM synthesis over the four backbones, and the full pipeline that reserves each element for the stronger stage.",
 True, "rq5-intro"))

EDITS.append((r"\caption{Element-wise accuracy over the queries whose task requires each element, for the four backbones.",
 r"which is why the component hits (0.296/0.217/0.024/0.133) exceed the full-denominator figures (0.272/0.216/0.029/0.128).}",
 r"\caption{Element-wise accuracy on the queries whose task requires each element, for the four backbones. \emph{rule}: deterministic mapping (component = scorer top-1, time = its first anomaly, reason = dominant anomalous attribute); the \emph{reason} rows let the synthesis stage type the fault. Component and time are produced before the model call, so their rows are shared across backbones; only reason varies. Denominators: component = queries requiring a component (Bank 71, Telecom 23, Market-1 41, Market-2 45); time and reason = queries requiring each element (78/31/40/36 and 78/33/40/48). These differ from the full denominators of Table~\ref{tab:dataset_accuracy_comparison_separated} (136/51/70/78), which is why the component hits (0.296/0.217/0.024/0.133) exceed its full-denominator figures (0.272/0.216/0.029/0.128).}",
 True, "rq5-caption"))

EDITS.append((r"Table~\ref{tab:element_decomp} separates the three root-cause elements and measures each producer",
 r"rather than restating one aggregate score.",
 r"Table~\ref{tab:element_decomp} separates the three elements and measures each producer on the queries that require it. Because the component is fixed before the model call and the time anchor is deterministic, the three columns answer different questions rather than restating one aggregate score.",
 True, "rq5-read"))

EDITS.append((r"The component column is model-independent by design: it strictly reflects",
 r"when its first symptom was collected.",
 r"The component column is model-independent by design---it reflects only the scorer's top-1---so the w/o-LLM variant and the full pipeline localize identically on every query. The time column demonstrates the value of the deterministic anchor: it succeeds on 0.115 of \textit{Bank} queries, 0.097 of \textit{Telecom}, and 0.025/0.028 of the two \textit{Market} testbeds, identically across backbones; the controlled comparison (Table~\ref{tab:time_estimators}) shows a constrained LLM time selection only matches it at the $\pm$60-second criterion (11 vs.\ 9 of 78), with the SLI first alert the strongest single signal (15 of 78)---the anchor's advantage is determinism, zero token cost, and model independence rather than any inability of the model to reason about time. The low absolute values are themselves informative: even a correct component rarely has its first anomaly at the annotated injection minute, because the annotation records when the fault was injected, not when its first symptom was collected.",
 True, "rq5-comp"))

EDITS.append((r"\textbf{Controlled comparison of time estimators.} To locate the precision of the anchor itself",
 r"which we leave to future work.",
 r"\textbf{Controlled comparison of time estimators.} To locate the precision of the anchor itself, we held the scorer-selected component and the anomaly evidence fixed on the 78 time-element queries of \textit{Bank} and swapped only the occurrence-time estimator (Table~\ref{tab:time_estimators}): the deployed first-anomaly anchor, the SLI first alert (first minute whose robust $z$-score crosses the threshold), a simple change point (argmax of the entity's robust $z$-score), and a constrained LLM selection from a candidate-time list (all 78 calls valid, every choice inside the candidate set). The constrained LLM matches the first-anomaly anchor at $\pm$60 seconds (11 vs.\ 9) with a lower median error (510\,s vs.\ 659\,s); the SLI first alert is the strongest single signal overall ($\pm$60\,s: 15/78; $\pm$120\,s: 19/78); and on the 22-query component-correct subset the first-anomaly anchor leads (8 vs.\ 6). Three implications follow: the current schema requests no timestamp by design, so the earlier ``fails completely (0.000)'' statement is retracted---the variant it described does not exist in the current pipeline; the anchor's justification is determinism, zero token cost, and model independence rather than model incapacity; and a composite rule over the SLI alert and the first anomaly may exceed either signal alone, which we leave to future work.",
 True, "rq5-time"))

EDITS.append((r"The reason column reverses the pattern. On \textit{Telecom} the model's fault typing",
 r"with no significant difference.",
 r"The reason column reverses the pattern. On \textit{Telecom} the model's fault typing reaches 0.364--0.485 against 0.242 for the rule, and on the two \textit{Market} testbeds 0.150--0.175 against 0.050 and 0.042--0.083 against 0.000. The gap has a domain explanation: \textit{Telecom}'s database and connection faults have raw anomaly labels that name the affected resource but not the failure mode (connection-limit breach, slow query, replication delay), whereas \textit{Bank}'s resource faults are named by their own attributes---high CPU, high memory, high disk I/O are both the observation and the label---so a deterministic mapping is close to the ceiling there (rule 0.205 vs.\ models 0.205--0.244). A controlled comparison supports this reading: given exactly the same structured evidence block as the LLM, a lightweight logistic regression classifier reaches 0.368 reason accuracy on \textit{Bank}, significantly above the LLM's 0.198 (exact McNemar, Holm-corrected $p=0.038$); on \textit{Market-2} a gradient-boosted tree scores 0.180 against 0.051 (same direction, not significant after correction); on \textit{Telecom} auditable rules reach 0.413 against the LLM's 0.435, with no significant difference.",
 True, "rq5-reason"))

EDITS.append((r"Converting this element-level decomposition into the official seven-task Total score",
 r"compatible evidence rather than a causal conclusion.",
 r"Converting this element-level decomposition into the official seven-task Total, replacing only the rule-mapped reason with the model's typing never lowers the score: it raises Total by 3.92--7.84 points on \textit{Telecom} (29.41\% to 33.33--37.25\%), 5.72--7.15 on \textit{Market-1} (5.71\% to 11.43--12.86\%), 1.29--3.85 on \textit{Market-2} (8.97\% to 10.26--12.82\%), and 0.00--2.94 on \textit{Bank} (27.21\% to 27.21--30.15\%). The stage thus contributes exactly one element, and the size of its contribution tracks how much semantic ambiguity the fault types contain. This pattern is consistent with the interpretation that semantic ambiguity drives the LLM's gains, but the experiments do not isolate semantic ambiguity from other dataset characteristics; we therefore present it as compatible evidence rather than a causal conclusion.",
 True, "rq5-total"))

EDITS.append((r"\textbf{Answer to RQ5:} The LLM stage contributes exactly one of the three elements, and it never comes at a cost.",
 r"raises the official seven-task Total by 0.00 to 7.84 points per dataset and never lowers it.",
 r"\textbf{Answer to RQ5:} The LLM stage contributes exactly one of the three elements, and never comes at a cost. It neither improves nor degrades the scorer's component accuracy (it does not re-rank); the time element is delegated to the deterministic anchor, which a constrained LLM selection only matches at the $\pm$60-second criterion (11 vs.\ 9 of 78, Table~\ref{tab:time_estimators}); and on the fault-reason element the LLM matches or surpasses rule-based typing on every dataset---clearly on \textit{Telecom} (0.364--0.485 against 0.242) and the two \textit{Market} testbeds, and level on \textit{Bank} (0.205 against 0.205--0.244), where resource faults are already named by their anomalous attributes. The fault-reason element raises the official seven-task Total by 0.00--7.84 points per dataset and never lowers it.",
 True, "rq5-answer"))

# ============ 10. RQ6 ============
EDITS.append((r"\caption{Component localization (hit@1 / hit@3) on the official candidate inventory.",
 r"rather than two unrelated localizers.}",
 r"\caption{Component localization (hit@1/hit@3) on the official candidate inventory. Every row is a deployable configuration: onset-dependent methods derive the alert time from the SLI series with one shared protocol (robust $z\geq3$ against a 30-minute baseline), and no method is given the annotated fault time it is asked to predict. All rows share the same offline replay and fusion weight $W_{\text{causal}}{=}1.0$; ClusTopoRCA's rows are model-independent. mABC and Flow-of-Action are re-implementations run with a common public backbone (GLM-4.5) under their own published protocol. ClusTopoRCA's causal dimension uses the same PC+RHT construction as CIRCA, so the CIRCA rows measure what the other three dimensions add to that signal.}",
 True, "rq6-caption"))

EDITS.append((r"Table~\ref{tab:baseline_comparison} reports only deployable configurations.",
 r"rather than a stronger competitor.",
 r"Table~\ref{tab:baseline_comparison} reports only deployable configurations: the onset-dependent methods (CIRCA and ClusTopoRCA) detect the onset from the SLI series with the same detector, while the remaining baselines receive no alert time, as their published designs do not consume one. We deliberately do not report a variant handed the annotated fault time---the query asks for that time, so such a comparison would measure a different task rather than a stronger competitor.",
 True, "rq6-read"))

EDITS.append((r"Under the shared detected onset our scorer and CIRCA are close on every dataset",
 r"the gain does not come from ``swapping the generator''.",
 r"Under the shared detected onset, our scorer and CIRCA are close on every dataset: 0.272 against 0.243 on \textit{Bank}, 0.216 against 0.157 on \textit{Telecom}, 0.029 against 0.114 on \textit{Market-1}, 0.128 against 0.179 on \textit{Market-2}; the two are statistically indistinguishable on both datasets where ClusTopoRCA leads (McNemar $p=0.34$ and $p=0.38$). Because the two systems share the same causal signal, the consistent reading is that the causal block localizes comparably in both, and what ClusTopoRCA adds is the fusion with temporal, topological, and anomaly-frequency evidence. The ablation gives a symmetric picture: removing the causal dimension drops \textit{Bank} from 0.272 to 0.096 (Holm-corrected $p=0.00035$), while the causal-only configuration reaches 0.250, not significantly different from the full pipeline ($p=1.0$)---the causal block dominates localization on \textit{Bank}, with the heuristic block acting as a structural prior, and the same-input CIRCA comparison confirms that the gain does not come from ``swapping the generator''.",
 True, "rq6-circa"))

EDITS.append((r"Both \textit{Market} cloud testbeds resist that reading",
 r"an entity that was never considered.",
 r"Both \textit{Market} testbeds resist that reading for reasons outside the scorer: even with the relaxed candidate pool, our scorer trails CIRCA by 5 to 9 points (0.029 vs.\ 0.114, 0.128 vs.\ 0.179); when the detector retains only a handful of candidates, the ground-truth entity is frequently absent, and no ranking rule can recover an entity that was never considered.",
 True, "rq6-market"))

EDITS.append((r"The remaining baselines are weak for a reason that is worth stating",
 r"a difference in scope rather than in accuracy.",
 r"The remaining baselines are weak for the same reason the agentic design fails elsewhere in this paper: they spend their budget on navigation rather than reduction. MicroCause, mABC, and Flow-of-Action reach 0.037, 0.088, and 0.265 hit@1 on \textit{Bank} and 0.000--0.179 elsewhere; per-endpoint request statistics (mABC) cannot express a fault at a pod or a node, and SOP-guided telemetry navigation (Flow-of-Action) operates at a granularity coarser than the fault window. None of the four external baselines produces the occurrence time or the fault reason, so none can be scored on the seven OpenRCA task types (RCA-agent covers all three elements; its Total comparison is Table~\ref{tab:dataset_accuracy_comparison_separated})---a difference in scope rather than in accuracy.",
 True, "rq6-baselines"))

EDITS.append((r"\textbf{Answer to RQ6:} When both methods must detect the onset from telemetry",
 r"at 0.4--0.7\% of RCA-agent's token cost.",
 r"\textbf{Answer to RQ6:} With the onset detected from telemetry, our scorer and CIRCA are statistically on par where ClusTopoRCA leads ($p=0.34$ on \textit{Bank}, $p=0.38$ on \textit{Telecom}) and behind on the two detector-limited \textit{Market} testbeds; what separates the methods is scope. CIRCA and the other classical and agentic baselines emit a component ranking only, whereas ClusTopoRCA also infers the occurrence time and types the fault reason, at 0.4--0.7\% of RCA-agent's token cost.",
 True, "rq6-answer"))

# ============ 11. Case Study ============
EDITS.append((r"We examine a representative injected-fault query (the eleventh failure query",
 r"a confidence estimate.",
 r"We illustrate the workflow on a representative injected-fault query---the eleventh failure query of the \textit{Telecom} dataset, covering 00:30--01:00 on May 23, 2020, with neither the affected component nor the cause known. The pipeline detects anomalies across traces and metrics in the window and groups them into temporal clusters; it then builds the global topology graph for each cluster, scores the implicated entities on the four dimensions, and anchors the occurrence time to the top-ranked entity's first anomaly. The LLM receives only that entity, that timestamp, and the evidence fields, and returns the fault type, a propagation narrative, and a confidence estimate.",
 True, "case-1"))

EDITS.append((r"For query eleven the scorer's top-1 is db\_003",
 r"the single-answer protocol requires.",
 r"For this query the scorer's top-1 is db\_003, whose first anomaly falls at 00:40:00, and the LLM types a database connection limit with high confidence, describing connection refusals that cascade into higher session connect attempts, increased dbtime, and elevated CPU usage. All three elements match the annotation, and the candidates ranked below db\_003 are retained as corroborating context rather than as alternative answers, as the single-answer protocol requires.",
 True, "case-2"))

# ============ 12. Discussion ============
EDITS.append((r"Token consumption is a metric of widespread concern in practical LLM-based RCA.",
 r"under that same setting.",
 r"Token consumption is a metric of widespread concern in practical LLM-based RCA (Table~\ref{tab:token_volume_stats}). The pipeline issues exactly one synthesis call per query; measured over the four datasets with the local backbones, the prompt mean carries 385--450 tokens and the completion mean 487--860, for a per-dataset input-plus-output mean of 886--1310 tokens (pooled mean 1058, about 1.1K). Two design properties produce this figure. First, the prompt never contains raw telemetry---the scorer has reduced the window to one component, one timestamp, and a handful of evidence fields---so the input is bounded regardless of the telemetry volume the query spans. Second, two of the three local models spend most of their call time on the default reasoning trace rather than the answer: the Qwen3 checkpoints emit a hidden reasoning block before the JSON, and disabling it halves the call latency on a fixed prompt (10.7\,s vs.\ 23.2\,s for Qwen3-8B) at the cost of a shorter rationale; we leave it enabled because every backbone is reported as deployed by default and the accuracy comparison runs under the same setting.",
 True, "disc-token1"))

EDITS.append((r"Against RCA-agent, whose free navigation consumes 179K to 268K tokens",
 r"reduced to the neighborhood of the answer.",
 r"Against RCA-agent's 179K--268K tokens per query on the same benchmark, the pipeline uses 0.4\%--0.7\%; against mABC and Flow-of-Action (26K--44K and 40K--44K published measurements) it uses 2.5\%--4.2\%, 24--40$\times$ fewer. The baseline figures were not measured under identical conditions and serve as reference context only; but the gap is structural rather than a matter of prompt tuning---RCA-agent and the navigation agents spend their budget on iterative thought-action-observation loops over raw data, whereas ClusTopoRCA spends it once, on a context already reduced to the neighborhood of the answer.",
 True, "disc-token2"))

EDITS.append((r"Table~\ref{tab:stage_cost} breaks the per-query cost down by stage.",
 r"discarded as not comparable.",
 r"Table~\ref{tab:stage_cost} breaks the per-query cost down by stage. The CPU side is dominated by two operations: prompt assembly (rebuilding the per-query KPI profile of the selected entity) and causal-graph learning (PC followed by the residual regression); loading precomputed anomaly artifacts, DBSCAN, and topology scoring together take about 12--39\,ms. Mean per-request total latency is 2.7--6.8\,s across datasets (3.81 on \textit{Bank}, 2.65 on \textit{Telecom}, 6.22 on \textit{Market-1}, 6.29 on \textit{Market-2}), consistent with the independent throughput measurement (0.182 queries/s single-stream). Single-call benchmarks in the same batch are 6.1\,s for GPT-OSS-8B and 28.5\,s for Qwen3-14B ($n=6$ each); the previously reported 46.2\,s for Qwen3-14B was a cold-start single-shot measurement and is discarded as not comparable.",
 True, "disc-latency"))

EDITS.append((r"The pipeline issues exactly one LLM call per incident, against up to 25 reasoning steps",
 r"once per reasoning step.",
 r"The pipeline issues one LLM call per incident, against up to 25 reasoning steps for RCA-agent, seven specialised agents for mABC, and 11.2--12.1 measured steps for Flow-of-Action. For the three local backbones the API cost of an incident is zero; for GLM-5.3-Flash the same 1.1K tokens are billed at the vendor's per-token rate, so a reader can price that deployment directly. The gap in total cost, not just tokens, follows from two properties: the prompt is structurally bounded---one component, one timestamp, and a few curated evidence fields instead of raw telemetry---and the model is invoked once per incident rather than once per reasoning step.",
 True, "disc-calls"))

EDITS.append((r"Peak resources are modest and static.",
 r"1.9 Wh with Qwen3-14B.",
 r"Peak resources are modest and static. The resident model occupies 5.2\,GB (Qwen3-8B), 10\,GB (Qwen3-14B), or 12--13\,GB (GPT-OSS-20B) of GPU memory; a single query drives the GPU to 42--59\% utilization at 147--205\,W; the CPU-side process peaks at 603\,MB of RAM. Aggregate throughput is 0.182 queries/s on a single stream and 0.219/0.217 with four/eight requests in flight, so the GPU rather than the batching layer is the limiting resource. As a rough point-power$\times$time estimate, one query costs about 0.5\,Wh with GPT-OSS-20B and 1.9\,Wh with Qwen3-14B.",
 True, "disc-peak"))

EDITS.append((r"Two caveats delimit these numbers. First, anomaly detection is not part",
 r"we have not measured under identical conditions.",
 r"Two caveats delimit these numbers. First, anomaly detection is excluded from the per-query cost: OmniTransfer runs once over a collected data day and its outputs are loaded per query, so its cost amortizes over every query of that day (an online deployment would add one forward pass per query). Second, ClusTopoRCA has no retrieval stage---no vector index or document store---so retrieval time is structurally absent rather than merely small. We also do not report an end-to-end wall-clock for RCA-agent, whose latency depends on its reasoning loop and code-execution sandbox; we compare with it on call count and token budget only.",
 True, "disc-caveats"))

EDITS.append((r"RCA is a context learning task: the model must reason over previously unseen",
 r"exceed that of a free deterministic rule.",
 r"RCA is a context-learning task: the model must reason over previously unseen, system-specific telemetry rather than pre-trained knowledge alone \citep{dou2026clbenchbenchmarkcontextlearning}, and reported benchmarks show this capability remains limited even in frontier models---consistent with our finding that letting an LLM navigate raw telemetry directly (as in RCA-agent and the ablated variants) performs poorly. ClusTopoRCA responds by having the clustering and topological stages reduce the context to the few anomaly records that matter, so the LLM operates on a small, relevant context where its semantic fault typing is reliable (Section~\ref{sec:rq_llm_contribution}); the occurrence-time element, where a model selection yields no advantage over a free deterministic rule (Table~\ref{tab:time_estimators}), is assigned to the first-anomaly anchor instead. The framework's gains thus stem not from parameter scaling but from providing a structured, highly relevant context from which current models can extract diagnostic patterns---and from no longer spending token budget on numerical time-estimation tasks whose measured benefit does not exceed that of a free deterministic rule.",
 True, "disc-ctx"))

EDITS.append((r"Read against the division of labour, the results imply three deployment rules",
 r"supported by measurements already in the paper.",
 r"Read against the division of labor, the results imply three deployment rules that we did not adopt in the reported numbers (the paper keeps one configuration across datasets and reports every backbone as released) but that are supported by measurements already presented.",
 True, "disc-imp0"))

EDITS.append((r"\textbf{The LLM can be bypassed when the taxonomy directly mirrors telemetry attributes.}",
 r"the same check would route the query to the model instead.",
 r"\textbf{The LLM can be bypassed when the taxonomy directly mirrors telemetry attributes.} On \textit{Bank} the rule-mapped reason reaches 0.205 against 0.205--0.244 for the backbones, and the full pipeline gains only 0.00--2.94 Total points over the w/o-LLM variant. A deployment can therefore check whether the dominant anomalous attribute is itself a member of the fault vocabulary and answer without any model call on datasets of this kind; the check is cheap, and its failure mode is visible---on \textit{Telecom}, where the rule falls to 0.242 against 0.364--0.485, the same check routes the query to the model.",
 True, "disc-imp1"))

EDITS.append((r"\textbf{The detector, not the model, is where the remaining accuracy sits.}",
 r"from 7.4--9.5 points to 2.7--4.1.",
 r"\textbf{The detector, not the model, is where the remaining accuracy sits.} Component hit is a direct upper bound on full-triple accuracy: 0.272 on \textit{Bank}, 0.216 on \textit{Telecom}, and 0.024--0.133 on the two testbeds, with zero backbone variance. The only lever with measurable headroom is upstream: a rule-based detector that does not require fault-free training data raises the component hit@1 from 0.029 to 0.086 on \textit{Market-1} and from 0.128 to 0.141 on \textit{Market-2}, at a cost of six to twelve points where fault-free telemetry exists. End to end, routing by data availability recovers 4.7--6.1 Total points on \textit{Market} (Table~\ref{tab:routing}) and narrows the deficit against RCA-agent's GPT-4o backbone from 7.4--9.5 points to 2.7--4.1.",
 True, "disc-imp2"))

EDITS.append((r"\textbf{Model capacity is not the deployment bottleneck.}",
 r"lower end-to-end latency (Table~\ref{tab:stage_cost}).",
 r"\textbf{Model capacity is not the deployment bottleneck.} The four backbones span a factor of 2.5 in size and are statistically indistinguishable, whereas the causal dimension of the scorer and the detector choice each move accuracy by an order of magnitude more. For production deployment, the 8B model is the low-VRAM option: minimal resources, a 5.2\,GB footprint, and no statistically significant performance disadvantage; model choice should also weigh latency---GPT-OSS-20B in fact has lower end-to-end latency (Table~\ref{tab:stage_cost}).",
 True, "disc-imp3"))

EDITS.append((r"\paragraph{Threats to Internal Validity:} Internal validity threats are related",
 r"kept only for the record.",
 r"\paragraph{Threats to Internal Validity.} First, implementation defects: ClusTopoRCA is built with established components (multivariate time-series anomaly detection, topological RCA algorithms), its arithmetic partially derives from the original OpenRCA implementations, and the code has been verified and tested thoroughly, though undetected bugs cannot be excluded. Second, data leakage: the \textit{Bank}, \textit{Market}, and \textit{Telecom} datasets may be present in the training corpora of recent models. We mitigate this structurally: the LLM's output is constrained to a fixed fault-type vocabulary, and the component and occurrence time are produced by deterministic, model-independent stages, so memorization alone cannot yield a correct answer. Third, the heuristic scoring weights $(W_{\text{time}}, W_{\text{topo}}, W_{\text{count}})$ and component weights were calibrated on tuning queries; although the causal fusion weight is globally unified ($W_{\text{causal}}=1.0$), manual calibration of the heuristic prior remains an internal threat---future work could set these priors adaptively via meta-learning or self-supervised tuning. Fourth, baseline adaptations may introduce bias: we re-implemented mABC and Flow-of-Action from their official codebases and papers and adapted MicroCause and CIRCA from their RCAEval reference implementations; all adaptations, candidate inventories, and the alert-time protocol (uniformly detect mode: the alert time is derived from telemetry) are documented in our repository. The ground-truth alert-time mode was used for no reported result because it is unfair, and is kept only for the record.",
 True, "threat-int"))

EDITS.append((r"\paragraph{Threats to External Validity:} External validity threats pertain",
 r"quantify the impact of the assumption.",
 r"\paragraph{Threats to External Validity.} We evaluated on three large datasets from the widely recognized AIOps Challenge series---faults injected into deployed systems rather than open industrial incidents---but four aspects may limit generalization. First, several design parameters (e.g., the DBSCAN radius and the heuristic scoring weights) were calibrated on a small set of tuning queries excluded from the evaluation; Section~\ref{sec:hyperparameter_analysis} quantifies their robustness (the analysis window and \texttt{min\_samples} are robust over wide ranges, while the radius peaks at 60\,s and should be recalibrated against a new system's anomaly-gap distribution). Second, anomaly prefiltering caps the candidate pool and hence the achievable recall on data-scarce datasets such as \textit{Market}; the causal dimension partially compensates by re-admitting structurally implicated entities, but SLI anchor detection fails on 41\% and 27\% of queries on the two testbeds (falling back to the window midpoint), weakening the causal dimension there. Third, our benchmarks reach 40 pods and 22 OS nodes; ultra-large-scale enterprise systems with hundreds or thousands of interdependent services may hit computational bottlenecks in PC-based causal discovery and multi-hop graph scoring, requiring hierarchical clustering or localized graph pruning. Fourth, the classical baselines assume a precise alert timestamp that is not always available in practice; our detect-mode results quantify the impact of the assumption.",
 True, "threat-ext"))

EDITS.append((r"\paragraph{Threats to Construct Validity:} Construct validity pertains",
 r"a surrogate effectiveness measure.",
 r"\paragraph{Threats to Construct Validity.} Easy, Mid, and Hard are structural classifications of query tasks by the number of answer elements (1/2/3), not effectiveness measures; effectiveness is measured by the official OpenRCA metrics---Absolutely Correct, Partially Correct, and Total---which we use as defined by the benchmark.",
 True, "threat-con"))

# ============ 13. Related Work ============
EDITS.append((r"Graph-based modeling has become an important paradigm for failure diagnosis",
 r"preserving useful causal paths for large distributed systems.",
 r"Graph-based modeling is an important paradigm for failure diagnosis and RCA in distributed and microservice systems, because graphs explicitly represent service dependencies, fault propagation paths, and relationships across heterogeneous observability signals. Early studies mined causal or dependency graphs from monitoring data, showing that causality graphs support black-box diagnosis without source-code instrumentation and that hierarchical graph abstractions improve scalability while preserving useful causal paths for large distributed systems \citep{7820614,7563819}.",
 True, "rw-graph1"))

EDITS.append((r"Subsequent work enriched these graph representations with stronger semantics.",
 r"can complement causal discovery and improve diagnosis effectiveness.",
 r"Subsequent work enriched these graphs with stronger semantics: Groot \citep{9678708} constructed an event graph from metrics, logs, and operational activities, incorporating domain knowledge through engineer-defined rules, and Qiu et al. \citep{app10062166} used a knowledge graph to encode service relations and causal dependencies in cloud-native applications, showing that knowledge representation can complement causal discovery and improve diagnosis effectiveness.",
 True, "rw-graph2"))

EDITS.append((r"Recent studies have also explored graph-based fusion of multimodal observability data.",
 r"structural and temporal dependencies across modalities.",
 r"Recent studies fuse multimodal observability in graph form: LogKG \citep{10179162} showed that knowledge graphs preserve richer semantic relationships across multiple log fields than conventional template- or sequence-based analysis, and UniDiag \citep{10740010} introduced a temporal knowledge graph jointly modeling logs, metrics, and traces, highlighting the importance of capturing both structural and temporal dependencies across modalities.",
 True, "rw-graph3"))

EDITS.append((r"Another emerging direction is to combine graph modeling with representation learning.",
 r"rapidly evolving production microservice environments.",
 r"Another direction combines graph modeling with representation learning: DeepHunt \citep{10.1145/3695999} adopted a graph autoencoder for self-supervised root cause localization with propagation-aware scoring under limited labels, and MicroCBR \citep{10.1007/978-3-031-14923-8_15} integrated spatio-temporal fault knowledge graphs with case-based reasoning to reuse historical troubleshooting experience. Overall, the literature has evolved from causal graph mining to knowledge-graph-based semantic modeling, temporal multimodal graphs, and graph neural diagnosis, but adaptability, label efficiency, and interpretability remain open in rapidly evolving production microservice environments.",
 True, "rw-graph4"))

EDITS.append((r"In summary, existing graph-based RCA methods have demonstrated the value",
 r"practical RCA needs in dynamic microservice environments.",
 r"By contrast, our topological RCA stage emphasizes explicit topology-aware fault reasoning: it combines a globally constructed dependency graph with multidimensional suspicious scoring to quantify both an entity's fault impact scope and its likelihood of being the true root cause, keeping the method interpretable and aligned with practical RCA needs in dynamic microservice environments.",
 True, "rw-graph5"))

EDITS.append((r"Across these existing agentic frameworks, the foundational design choice",
 r"within its interactive reasoning loops.",
 r"Across these agentic frameworks, the foundational design choice is that the language model (or multi-agent collective) directly navigates the large, noisy telemetry search space, simultaneously performing telemetry reduction, spatial entity localization, failure time estimation, and fault-reason inference within its interactive reasoning loops.",
 True, "rw-agent2"))

# ============ main ============
def main():
    s = io.open(PATH, encoding="utf-8").read()
    shutil.copy(PATH, PATH + ".bak_compress_20261122")
    before = len(s)
    applied = 0
    for start, end, new, keep_end, tag in EDITS:
        i = s.find(start)
        assert i >= 0, f"[{tag}] start not found"
        j = s.find(end, i)
        assert j >= 0, f"[{tag}] end not found"
        if keep_end:
            j += len(end)
        s = s[:i] + new + s[j:]
        applied += 1
    io.open(PATH, "w", encoding="utf-8").write(s)
    print(f"applied {applied} edits: {before} -> {len(s)} chars ({before-len(s)} saved)")

if __name__ == "__main__":
    main()
