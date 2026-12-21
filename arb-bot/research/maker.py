"""Would patient orders cut the cost? Measured on recorded quotes.

Every 5 minutes, for each coin on a fee-charging venue X and on Lighter: rest an order at X's best price, move it along if the market
leaves, count it as filled only when the other side of X's book reaches our price (trade-through, the strict rule), then hedge on
Lighter one second later at the real ask or bid. Cost = how much worse the pair was opened than the mid prices at the decision moment.
usage: maker.py <recording dir>"""
import glob, os, sys
import numpy as np, pandas as pd
d = sys.argv[1]; s = pd.read_parquet(os.path.join(d, "symbols.parquet")); q = np.concatenate([np.load(f) for f in sorted(glob.glob(os.path.join(d, "q*.npy")))])
TAKER, MAKER = {"HL": 4.5, "AS": 4.0, "BY": 5.5}, {"HL": 1.5, "AS": 0.0, "BY": 2.0}; WAIT, MOVE = 600, 5
rows = []
for coin, g in s.groupby("coin"):
    lt = [i for i in g.index if s.venue[i] == "LT"]
    if not lt: continue
    j = lt[0]; bj, aj = q[:, j, 1], q[:, j, 2]
    for i in (k for k in g.index if s.venue[k] != "LT"):
        v = s.venue[i]; bi, ai = q[:, i, 1], q[:, i, 2]; r = np.nanmedian((bi + ai) / (bj + aj)) if np.isfinite(bi * bj).sum() > 900 else np.nan
        if not np.isfinite(r): continue
        k = 10.0 ** np.round(np.log10(r))
        if abs(r / k - 1) > 0.02: continue
        B, A = bj * k, aj * k
        for t in range(60, len(q) - WAIT - 3, 300):
            if not np.isfinite(bi[t] * ai[t] * B[t] * A[t]): continue
            g0 = np.log((bi[t] + ai[t]) / (B[t] + A[t])); half = (np.log(ai[t] / bi[t]) + np.log(A[t] / B[t])) / 2 * 1e4
            for side in (1, -1):                                   # 1: sell X patiently, buy Lighter. -1: the other way round
                px, f = (ai[t] if side == 1 else bi[t]), None
                for u in range(t + 1, t + WAIT):
                    if not np.isfinite(bi[u] * ai[u]): continue
                    if (side == 1 and bi[u] >= px) or (side == -1 and ai[u] <= px): f = u; break
                    if (u - t) % MOVE == 0: px = ai[u] if side == 1 else bi[u]
                if f is None or not np.isfinite(A[f + 1] * B[f + 1]): rows.append((coin, v, t, side, half + TAKER[v], np.nan, np.nan)); continue
                got = np.log(px / A[f + 1]) - g0 if side == 1 else g0 - np.log(px / B[f + 1])
                rows.append((coin, v, t, side, half + TAKER[v], -got * 1e4 + MAKER[v], f - t))
R = pd.DataFrame(rows, columns=["coin", "v", "t", "side", "taker", "maker", "wait"]); vol = pd.read_parquet(os.path.join(d, "..", "daily.parquet"), columns=["venue", "sym", "t", "usd"])
vol = vol.sort_values("t").groupby(["venue", "sym"]).usd.apply(lambda x: x.tail(8).head(7).mean()).rename("vol").reset_index().merge(s, on=["venue", "sym"]).groupby(["coin", "venue"]).vol.max()
R["vmin"] = [min(vol.get((c, v), 0), vol.get((c, "LT"), 0)) for c, v in zip(R.coin, R.v)]; R["size"] = pd.cut(R.vmin, [0, 2e6, 1e7, 1e8, 1e12], labels=["<2M", "2-10M", "10-100M", ">100M"])
print(len(q), "seconds,", R.coin.nunique(), "coins. Cost to OPEN a pair, bps of one side, against mid prices at the decision")
print(R.groupby(["v", "size"], observed=True).agg(orders=("t", "size"), filled=("maker", lambda x: x.notna().mean()), taker_median=("taker", "median"), taker_mean=("taker", "mean"), maker_median=("maker", "median"), maker_mean=("maker", "mean"), wait_s=("wait", "median")).round(2).to_string())
