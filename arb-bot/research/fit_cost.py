"""Fit trading cost from live order books: bps from mid per fill = exp(a + b log(size) + c log(daily volume)), per venue.
Writes cost.json with the fit and the share of real book costs the fit underestimates."""
import json, os, pathlib, sys
import numpy as np, pandas as pd
DATA = pathlib.Path(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "data"))
VEN = ["LT", "HL", "AS", "BY"]
d = pd.read_parquet(DATA / "depth.parquet")
v = pd.read_parquet(DATA / "daily.parquet", columns=["venue", "sym", "t", "usd"])
v = v[v.t < v.t.max()].sort_values("t").groupby(["venue", "sym"]).usd.apply(lambda x: x.tail(7).mean()).rename("vol").reset_index()
S = [1000, 2500, 5000, 10000, 25000]
m = d.groupby(["venue", "sym"])[[f"s{s}" for s in S]].agg(lambda x: x.median() if x.notna().mean() >= 0.5 else np.nan).reset_index().merge(v, on=["venue", "sym"])
x = m.melt(["venue", "sym", "vol"], [f"s{s}" for s in S], "s", "bps"); x["usd"] = x.s.str[1:].astype(float)
thin = x[x.vol >= 2e6].assign(miss=lambda z: z.bps.isna()).groupby(["venue", "usd"]).miss.mean().unstack().round(3)
x = x[(x.bps > 0) & (x.vol >= 5e5)]
out = {}
for j, k in enumerate(VEN):
    g = x[x.venue == k]; A = np.column_stack([np.ones(len(g)), np.log(g.usd), np.log(g.vol)]); y = np.log(g.bps)
    w, *_ = np.linalg.lstsq(A, y, rcond=None); r = y - A @ w
    w[0] += np.log(np.exp(r[g.vol >= 2e6]).mean())          # match the average cost, not the typical one: costs are skewed
    out[j] = [float(z) for z in w]
    f = lambda u, q: float(np.exp(w @ [1, np.log(u), np.log(q)]))
    print(k, "n", len(g), "rounds", d[d.venue == k].t.nunique(), "| bps per fill at $2k/$5k/$10k:", *(f"vol ${q/1e6:.0f}M: " + "/".join(f"{f(u, q):.1f}" for u in (2000, 5000, 10000)) + " |" for q in (2e6, 1e7, 1e8, 1e9)), "book dearer than fit:", round(float((r > np.log(np.exp(r).mean())).mean()), 2))
print("share of markets (volume over $2M) whose visible book cannot fill the size:\n", thin.to_string())
out[4] = out[3]          # Binance books are not sampled. Bybit's costs are used, which are the dearest of the four
json.dump(out, open(DATA / "cost.json", "w"))
