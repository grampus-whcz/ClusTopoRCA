# Recompute gap stats restricted to fault windows around gt timestamp.
import sys, numpy as np
sys.path.insert(0, "/root/shared-nvme/work/agent/OpenRCA/baselines")
import openrca_data as od
import offline_scorer as osf

EPS, MS = 60, 3
for half in (300, 600):
    print(f"=== fault window = gt +/- {half}s")
    for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
        records = od.load_records(ds)
        queries = od.load_queries(ds)
        gaps, noise_in, total_in = [], 0, 0
        for idx in range(len(records)):
            rrow, qrow = records.iloc[idx], queries.iloc[idx]
            ws, we = od.parse_window(qrow["instruction"])
            gt_ts = rrow["timestamp"]
            try:
                gt_s = gt_ts.timestamp() if hasattr(gt_ts, "timestamp") else float(gt_ts)
            except Exception:
                gt_s = np.datetime64(gt_ts).astype("datetime64[s]").astype(float)
            anomalies = osf.LOADERS[ds](ws, we)
            if not anomalies:
                continue
            ts = sorted(a["ts"] for a in anomalies)
            # normalize ts units (seconds)
            ts = [t / 1e9 if t > 1e12 else float(t) for t in ts]
            gt_s = gt_s / 1e9 if gt_s > 1e12 else gt_s
            in_ts = [t for t in ts if abs(t - gt_s) <= half]
            gaps.extend(np.diff(in_ts).tolist() if len(in_ts) > 1 else [])
            _cl, noise = osf.dbscan_clusters(anomalies, eps=EPS, min_samples=MS)
            noise_ts = set()
            for a in noise:
                t = a["ts"]
                t = t / 1e9 if t > 1e12 else float(t)
                noise_ts.add(t)
            noise_in += sum(1 for t in in_ts if t in noise_ts)
            total_in += len(in_ts)
        gaps = np.array(gaps) if gaps else np.array([np.nan])
        print(f"{ds}: gaps_in_win={len(gaps)} frac<=60s={np.mean(gaps <= 60):.4f} "
              f"noise_in_win={noise_in}/{total_in} ({(noise_in/total_in*100 if total_in else 0):.2f}%)")
