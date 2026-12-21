"""Price-gap arbitrage on recorded live quotes: buy the cheap venue, sell the dear one, close when the gap is gone.

Only real bids and asks are used. A decision on the quotes of second s is filled on the quotes of second s+LAT.
The usual gap of each pair is learned from the past 30 minutes only. usage: gaps.py <recording dir> [LAT]"""
import glob, os, sys
import numpy as np, pandas as pd
d = sys.argv[1]; LAT = int(sys.argv[2]) if len(sys.argv) > 2 else 1
FEE = {"LT": 0.0, "HL": 4.5e-4, "AS": 4.0e-4, "BY": 5.5e-4}
CAP, REF, TIMEOUT, EDGE = 1000.0, 1800, 3600, 2e-4
s = pd.read_parquet(os.path.join(d, "symbols.parquet")); q = np.concatenate([np.load(f) for f in sorted(glob.glob(os.path.join(d, "q*.npy")))])
hrs = (q[-1, 0, 0] - q[0, 0, 0]) / 3600; late = np.diff(q[:, 0, 0]); print(f"{hrs:.2f} hours, {len(q)} samples, longest pause {late.max():.1f}s")
rows, best = [], []
for coin, g in s.groupby("coin"):
    ix = list(g.index)
    for x in range(len(ix)):
        for y in range(x + 1, len(ix)):
            i, j = ix[x], ix[y]; vi, vj = s.venue[i], s.venue[j]
            if vi == vj: continue
            bi, ai, bj, aj = q[:, i, 1], q[:, i, 2], q[:, j, 1], q[:, j, 2]
            r = np.nanmedian((bi + ai) / (bj + aj)) if np.isfinite(bi * bj).sum() > 900 else np.nan
            if not np.isfinite(r): continue
            k = 10.0 ** np.round(np.log10(r)); bj, aj = bj * k, aj * k; szj = q[:, j, 3:5] / k; szi = q[:, i, 3:5]
            if abs(r / k - 1) > 0.02: continue
            mid = np.log((bi + ai) / (bj + aj)); ref = pd.Series(mid).rolling(REF, min_periods=600).median().shift(1).values
            f = 2 * (FEE[vi] + FEE[vj]); half = ((ai - bi) / (ai + bi) + (aj - bj) / (aj + bj))
            for side in (1, -1):                                   # 1: sell i, buy j
                e = (np.log(bi / aj) - ref) if side == 1 else (ref - np.log(ai / bj))
                net = e - f - half                                 # what is left if the gap returns to normal, all four fills paid
                best.append((coin, vi, vj, side, np.nanmax(net) * 1e4 if np.isfinite(net).any() else np.nan, np.nansum(net > 0)))
                t = 0; idx = np.flatnonzero(net > EDGE)
                while True:
                    n = idx[idx >= t]
                    if not len(n): break
                    a = n[0] + LAT
                    if a >= len(q) - 2: break
                    p1, p2 = (bi[a], aj[a]) if side == 1 else (ai[a], bj[a])
                    if not np.isfinite(p1 * p2): t = a + 1; continue
                    usd = min(CAP, (szi[a, 0] * bi[a] if side == 1 else szi[a, 1] * ai[a]), (szj[a, 1] * aj[a] if side == 1 else szj[a, 0] * bj[a]))
                    w = slice(a + 1, min(len(q), a + TIMEOUT)); back = (mid[w] <= ref[w]) if side == 1 else (mid[w] >= ref[w])
                    z = np.flatnonzero(back); o = min((a + 1 + z[0] + LAT) if len(z) else w.stop - 1, len(q) - 1)
                    while o > a and not np.isfinite(bi[o] * ai[o] * bj[o] * aj[o]): o -= 1
                    pnl = ((p1 - ai[o]) / p1 + (bj[o] - p2) / p2 if side == 1 else (bi[o] - p1) / p1 + (p2 - aj[o]) / p2) - f
                    rows.append((coin, vi, vj, side, a, o - a, usd, pnl * 1e4, pnl * usd, bool(len(z)), net[n[0]] * 1e4)); t = o + 1
R = pd.DataFrame(rows, columns=["coin", "v1", "v2", "side", "t", "secs", "usd", "bps", "pnl", "closed", "seen"]); B = pd.DataFrame(best, columns=["coin", "v1", "v2", "side", "best", "secs_pos"])
R["pair"] = R.v1 + "-" + R.v2; pd.set_option("display.width", 200)
print("pairs watched", len(B) // 2, "| pairs where a gap beat all costs for at least 1 second", int((B.groupby(["coin", "v1", "v2"]).secs_pos.max() > 0).sum()))
if len(R):
    print(R.groupby("pair").agg(trades=("bps", "size"), win=("pnl", lambda x: (x > 0).mean()), seen_bps=("seen", "median"), got_bps=("bps", "median"), mean_bps=("bps", "mean"), usd=("usd", "median"), secs=("secs", "median"), pnl=("pnl", "sum")).round(2).to_string())
    print(f"all: {len(R)} trades, ${R.pnl.sum():.2f} in {hrs:.1f} h = ${R.pnl.sum() / hrs * 24:.2f} a day at up to ${CAP:.0f} a leg, best coin share {R.groupby('coin').pnl.sum().max() / max(R.pnl.sum(), 1e-9):.2f}")
    print(R.groupby(["coin", "pair"]).agg(n=("bps", "size"), seen=("seen", "median"), bps=("bps", "mean"), usd=("usd", "median"), secs=("secs", "median"), pnl=("pnl", "sum")).sort_values("pnl", ascending=False).round(2).pipe(lambda x: pd.concat([x.head(12), x.tail(6)])).to_string())
R.to_parquet(os.path.join(d, "gap_trades.parquet"))
