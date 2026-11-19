import pandas as pd

EXCLUDED = {
    "Bank": {51, 48, 112, 71, 88, 70, 68, 72, 86, 47, 45, 65, 53, 52, 57, 54,
             62, 60, 133, 0, 1, 2, 107, 8, 3, 13, 16, 9, 12, 6},
    "Market-1": {0, 2, 4, 5, 6, 7, 8, 9, 12, 13, 14, 16, 20, 21, 23, 27, 29,
                 30, 31, 33, 49, 56},
    "Market-2": set(),
    "Telecom": {2, 5, 8, 12, 17},
}

df = pd.read_csv("rev1_predictions.csv")
main = df[(df.source == "e2e") & (df.variant == "full")]

rows = []
for ds in ["Bank", "Telecom", "Market-1", "Market-2"]:
    d = main[main.dataset == ds]
    excl = EXCLUDED[ds]
    for model, g in d.groupby("model"):
        tune = g[g.idx.isin(excl)]
        held = g[~g.idx.isin(excl)]
        def cpt(x):
            n = len(x)
            if n == 0:
                return (float("nan"),) * 3
            c = (x.score >= 0.999).mean() * 100
            p = ((x.score > 0) & (x.score < 0.999)).mean() * 100
            return c, p, c + p
        rows.append({
            "dataset": ds, "model": model,
            "n_tune": len(tune), "n_heldout": len(held),
            "T_full": round(cpt(g)[2], 2),
            "T_heldout": round(cpt(held)[2], 2) if len(held) else None,
            "T_tune": round(cpt(tune)[2], 2) if len(tune) else None,
            "comp_hit1_full": round(g.hit_component.mean() * 100, 2),
            "comp_hit1_heldout": round(held.hit_component.mean() * 100, 2) if len(held) else None,
            "comp_hit1_tune": round(tune.hit_component.mean() * 100, 2) if len(tune) else None,
        })

out = pd.DataFrame(rows)
print(out.to_string(index=False))
out.to_csv("rev1_tuning_split_check.csv", index=False)
print("\nsaved rev1_tuning_split_check.csv")
