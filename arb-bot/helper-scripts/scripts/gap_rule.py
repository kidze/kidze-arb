"""How far was the usual ratio from 1 when the orders were hit on the recorded days? 2025 decides about a safety rule 'no orders when the two exchanges have come apart'."""
import sys, numpy as np, pandas as pd
w = sys.argv[1]
for y, n in (("2025", "fills_2025_hard"), ("2026", "fills_2026")):
    f = pd.read_parquet(f"{w}/{n}.parquet"); f["usdpnl"] = f.pnl * f.usd; R = []
    if y == "2025": print(list(f.columns))
    for x in f.itertuples():
        H, B = np.load(f"{w}/hl/{x.day}_{x.coin}.npy"), np.load(f"{w}/ref/{x.day}_{x.coin}.npy"); s = np.arange(int(x.t) - 600, int(x.t)); i, j = np.searchsorted(H[:, 0], s, "right") - 1, np.searchsorted(B[:, 0], s, "right") - 1; ok = (i >= 0) & (j >= 0); q = np.median(H[i[ok], 1] / B[j[ok], 1]) if ok.any() else np.nan; R.append(q)
    f["ratio"] = R; k = np.round(np.log10(f.ratio)); f["off"] = abs(f.ratio / 10 ** k - 1); print(y, "fills", len(f), "$", round(f.usdpnl.sum()), "| usual ratio away from 1:", {q: f"{f.off.quantile(q):.2%}" for q in (.5, .75, .9, .95, 1)})
    for m in (.005, .01, .015, .02, .03, .05): g = f[f.off > m]; print(f"   more than {m:.1%} away: {len(g):3d} fills, ${g.usdpnl.sum():7.0f}, won {(g.pnl > 0).mean() if len(g) else float('nan'):.0%} | kept ${f.usdpnl.sum() - g.usdpnl.sum():.0f}", dict(g.groupby("coin").usdpnl.sum().round().astype(int)) if m >= .01 else "")
