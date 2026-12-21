"""Independent re-read of the raw files against the panel. Any mismatch is printed and the exit code is not zero."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from panel import DATA, VEN, BAR
z = np.load(DATA / "panel.npz"); T, C, F, coins, sym = z["T"], z["C"], z["F"], z["coins"], z["sym"]
rng = np.random.default_rng(0); bad = holes = 0
have = [(i, j) for i in range(len(coins)) for j in range(len(VEN)) if np.isfinite(F[:, i, j]).sum() > 200]
for i, j in [have[k] for k in rng.choice(len(have), min(60, len(have)), replace=False)]:
    tag = f"{VEN[j]}__{sym[i, j].replace(':', '~')}.parquet"
    f = pd.read_parquet(DATA / "fund" / tag); c = pd.read_parquet(DATA / "c4h" / tag).query("usd > 0").set_index("t")
    for t in rng.choice(np.flatnonzero(np.isfinite(F[:, i, j])), 12, replace=False):
        end = T[t]; w = f[(f.t > end - BAR + 60000) & (f.t <= end + 60000)]
        if end - BAR not in c.index:                 # the venue printed no candle: the panel must say so too
            if np.isfinite(C[t, i, j]): bad += 1; print("PRICE INVENTED", coins[i], VEN[j], pd.to_datetime(end, unit="ms"))
            holes += 1; continue
        raw = float((w.rate / c.c[end - BAR]).sum()) if j == 0 else float(w.rate.sum())
        if abs(raw - F[t, i, j]) > 1e-9: bad += 1; print("FUNDING", coins[i], VEN[j], pd.to_datetime(end, unit="ms"), raw, F[t, i, j])
        r = c.c[end - BAR] / C[t, i, j]; k = 10.0 ** round(np.log10(r))
        if abs(r / k - 1) > 1e-9: bad += 1; print("PRICE", coins[i], VEN[j], r)
print("bars without a candle in the sample:", holes, "| panel against raw files: mismatches", bad, "in", min(60, len(have)) * 12, "points")
Y = 6 * 365 * 100
print("\nsign and scale: daily funding of each venue against the others (same coin, same day)")
d = np.add.reduceat(np.nan_to_num(F), np.arange(0, len(T), 6), 0) * 365 * 100; ok = np.minimum.reduceat(np.isfinite(F), np.arange(0, len(T), 6), 0)
for a in range(len(VEN)):
    for b in range(a + 1, len(VEN)):
        m = ok[:, :, a] & ok[:, :, b]
        if m.sum() > 300:
            x, y = d[:, :, a][m], d[:, :, b][m]; big = np.abs(y) > 50
            print(f"{VEN[a]}-{VEN[b]}: n {m.sum()}, rank corr {pd.Series(x).corr(pd.Series(y), 'spearman'):.2f}, same sign on big days {np.mean(np.sign(x[big]) == np.sign(y[big])):.2f}, mean {x.mean():.1f} vs {y.mean():.1f} %/yr, mean |spread| {np.abs(x - y).mean():.1f}, share of days with |spread|>40%/yr {np.mean(np.abs(x - y) > 40):.3f}")
g = np.abs(C[:, :, 3] / C[:, :, 2] - 1); g = g[np.isfinite(g)]
print("\nAster-Bybit price gap at 4h closes, bps: median %.1f, 95%% %.1f, 99%% %.1f, max %.0f" % (*np.percentile(g, [50, 95, 99]) * 1e4, g.max() * 1e4))
sys.exit(bad > 0)
