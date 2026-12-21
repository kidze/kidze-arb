"""Where does the profit of the 2026 test come from? By depth of the spike, coin volume, hour, and what the plain version without a hedge would have done. Only information."""
import sys, numpy as np, pandas as pd
w = sys.argv[1]; m = pd.concat([pd.read_parquet(f"{w}/meta_{y}.parquet") for y in ("2025", "2026")]).set_index(["day", "sym"]).past
for y, n in (("2025", "fills_2025_hard"), ("2026", "fills_2026")):
    f = pd.read_parquet(f"{w}/{n}.parquet"); f["usdpnl"] = f.pnl * f.usd; f["vol"] = [m.get((d, c), np.nan) for d, c in zip(f.day, f.coin)]
    print(f"\n{y}: {len(f)} fills, ${f.usdpnl.sum():.0f}")
    for nm, k, cut in (("coin volume a day, $M", f.vol / 1e6, [0, 1, 5, 20, 1e9]), ("filled dollars", f.usd, [0, 100, 1000, 1999, 1e9]), ("seconds until closed", f.secs, [0, 5, 30, 300, 1e9])):
        g = f.groupby(pd.cut(k, cut), observed=True).agg(fills=("pnl", "size"), won=("pnl", lambda x: round((x > 0).mean(), 2)), dollars=("usdpnl", lambda x: round(x.sum()))); print(nm, {str(i): tuple(v) for i, v in g.iterrows()})
    print("buy orders hit", int((f.side > 0).sum()), f"${f.usdpnl[f.side > 0].sum():.0f}", "| sell orders hit", int((f.side < 0).sum()), f"${f.usdpnl[f.side < 0].sum():.0f}")
