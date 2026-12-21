"""The same candle method on the recorded days: how many dollars does it find there, next to the trade-by-trade test of the same days? With and without coins whose prices had come apart by more than 2%."""
import sys, os, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
BAR = int(sys.argv[-1]); sys.path.insert(0, sys.argv[2]); import wide_recent as W
w = sys.argv[1]; WIN = {1: 10, 5: 3, 15: 2}[BAR]
def one(n):
    W.BAR = BAR; H, R = np.load(f"{w}/hl/{n}.npy"), np.load(f"{w}/ref/{n}.npy"); key = lambda t: (t // (60 * BAR) * 60000 * BAR).astype("i8")
    g = pd.Series(H[:, 1], index=pd.Index(key(H[:, 0]))).groupby(level=0).agg(["max", "min", "last"]); g["v"] = pd.Series(H[:, 1] * H[:, 2], index=pd.Index(key(H[:, 0]))).groupby(level=0).sum(); h = g.reset_index().to_numpy("f8"); h = np.vstack([np.column_stack([h[0, 0] - np.arange(1440 // BAR + 2, 0, -1) * 60000 * BAR, np.repeat(h[:1, 1:4], 1440 // BAR + 2, 0), np.full(1440 // BAR + 2, 1e6)]), h])
    b = pd.Series(R[:, 1], index=pd.Index(key(R[:, 0]))).groupby(level=0).agg(["max", "min", "last"]).reset_index().to_numpy("f8"); b = np.vstack([np.column_stack([b[0, 0] - np.arange(1440 // BAR + 2, 0, -1) * 60000 * BAR, np.repeat(b[:1, 1:4], 1440 // BAR + 2, 0)]), b]); first = h[1440 // BAR + 2, 0]
    return [dict(day=n[:10], coin=n[11:], **x) for x in W.trades(h, b, WIN) if x["t"] >= first + WIN * 60000 * BAR]
if __name__ == "__main__":
    for y, n in (("2025", "fills_2025_hard"), ("2026", "fills_2026")):
        m = pd.read_parquet(f"{w}/meta_{y}.parquet"); m = m[(m.far >= .015) & (m.past >= 2e5) & ~m.sym.str.contains(":")]; names = [x for x in m.day + "_" + m.sym if os.path.exists(f"{w}/ref/{x}.npy")]
        with ProcessPoolExecutor(6) as ex: q = pd.DataFrame([x for z in ex.map(one, names, chunksize=8) for x in z])
        q["pnl"] = q.res * q.usd; k = 10 ** np.round(np.log10(q.ratio)); q["off"] = abs(q.ratio / k - 1); f = pd.read_parquet(f"{w}/{n}.parquet"); tick = (f.pnl * f.usd).sum(); a = q[q.off <= .02]
        print(f"{y}, {BAR}-minute candles: {len(q)} certain fills, won {(q.pnl > 0).mean():.0%}, ${q.pnl.sum():.0f} | trade by trade ${tick:.0f} with {len(f)} fills | without separated coins: {len(a)} certain fills, won {(a.pnl > 0).mean():.0%}, ${a.pnl.sum():.0f}"); print("   by day", q.groupby(q.day.str[5:7]).pnl.sum().round().astype(int).to_dict()); print("   tick  ", (f.pnl * f.usd).groupby(f.day.str[5:7]).sum().round().astype(int).to_dict())
