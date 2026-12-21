"""Lead-lag on Lighter (no fees there): when the other exchanges have moved and Lighter has not, buy or sell on Lighter only, close when it caught up.

Real recorded bids and asks, once a second. Decision on second s, fill on second s+LAT at the real ask or bid. The normal price ratio is the median of the
past 30 minutes. First half of the recording = look freely, second half = check. usage: leadlag.py <recording dir>"""
import glob, os, sys
import numpy as np, pandas as pd
d = sys.argv[1]; CAP, HOLD = 2000.0, 120
s = pd.read_parquet(os.path.join(d, "symbols.parquet")); q = np.concatenate([np.load(f, mmap_mode="r")[:, :, :5] for f in sorted(glob.glob(os.path.join(d, "q*.npy")))]); n = len(q); half = n // 2 + 900
rows = []
for coin, g in s.groupby("coin"):
    l = g.index[g.venue == "LT"]; o = g.index[g.venue.isin(["BY", "HL", "AS"])]
    if not len(l) or not len(o): continue
    b, a, sb, sa = (q[:, l[0], k] for k in (1, 2, 3, 4)); lm = (a + b) / 2
    if np.isfinite(lm).sum() < 3600: continue
    R = []
    for j in o:
        r = np.log((q[:, j, 1] + q[:, j, 2]) / 2 / lm); r0 = pd.Series(r).rolling(1800, min_periods=600).median().shift(1).values; R.append(r - r0)
    R = np.array(R); lead = np.nanmedian(R, 0) if len(R) > 1 else R[0]; agree = np.nanmin(np.sign(R) == np.sign(lead), 0)           # every exchange with a quote must point the same way
    sp = (a - b) / lm
    for LAT in (0, 1, 2):
        for edge in (0.0, 1e-4, 2e-4, 5e-4, 1e-3):
            ix = np.flatnonzero((np.abs(lead) - sp > edge) & (agree > 0) & np.isfinite(lead)); t = 0
            while True:
                k = np.searchsorted(ix, t)
                if k >= len(ix) or ix[k] + LAT + 2 >= n: break
                i = ix[k]; up = lead[i] > 0; e = i + LAT; pe, sz = (a[e], sa[e]) if up else (b[e], sb[e])
                if not np.isfinite(pe): t = i + 1; continue
                w = lead[e + 1:e + 1 + HOLD]; z = np.flatnonzero((w <= 0) if up else (w >= 0)); x = min(e + 1 + (z[0] if len(z) else HOLD) + LAT, n - 1)
                while x > e and not np.isfinite(b[x] * a[x]): x -= 1
                p = np.log(b[x] / pe) if up else np.log(pe / a[x]); rows.append((coin, LAT, edge * 1e4, i < half, p * 1e4, min(CAP, sz * pe), x - e, abs(lead[i]) * 1e4, sp[i] * 1e4)); t = x + 1
r = pd.DataFrame(rows, columns=["coin", "lat", "edge", "first", "bps", "usd", "secs", "lead", "spread"]); r["pnl"] = r.bps / 1e4 * r.usd; hrs = n / 3600
print(f"{hrs:.2f} hours, Lighter coins tested {r.coin.nunique()}")
for nm, h in (("FIRST HALF", r[r["first"]]), ("SECOND HALF", r[~r["first"]])):
    print(nm); print(h.groupby(["lat", "edge"]).agg(trades=("bps", "size"), win=("bps", lambda x: (x > 0).mean() * 100), mean_bps=("bps", "mean"), median_bps=("bps", "median"), usd=("usd", "median"), secs=("secs", "median"), lead=("lead", "median"), spread=("spread", "median"), pnl=("pnl", "sum")).round(2).to_string())
x = r[(r.lat == 1) & (r.edge == 2)]; print("1 second late, 2 bp edge, best and worst coins $:", x.groupby("coin").pnl.sum().sort_values().round(2).iloc[[0, 1, 2, -3, -2, -1]].to_dict())
r.to_parquet(os.path.join(d, "leadlag.parquet"))
