"""How long do the fastest traders' market orders need to reach Hyperliquid? Measured on the free archive, no profit involved.
A sudden move on Bybit (at least JUMP within 0.1 s, none in the 10 s before) starts the clock. Then: when do market orders on Hyperliquid take the OLD price, and when
do the owners of the old quotes pull them? All times are the exchanges' own. usage: hl_delay.py <trades folder> <npy folder> <day> <jump bp>"""
import os, sys
import numpy as np, pandas as pd
src, npy, day, JUMP = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) / 1e4; tag = day.replace("-", "_"); B = np.arange(-0.3, 1.5001, 0.05); flow = np.zeros(len(B) - 1); base = np.zeros(len(B) - 1); first, gone, lt, n, rows = [], [], [], 0, []
for coin in ("BTC", "ETH", "SOL", "DOGE", "ZEC", "XRP", "HYPE"):
    b = pd.read_csv(f"{src}/bybit_trades_{tag}_{coin}USDT.csv.gz", usecols=["timestamp", "price"]); h = pd.read_csv(f"{src}/hyperliquid_trades_{tag}_{coin}.csv.gz", usecols=["timestamp", "side", "price", "amount"]); H = np.load(f"{npy}/{day}/{coin}_H.npy"); T = np.load(f"{npy}/{day}/{coin}_T.npy")
    bt, bp = b.timestamp.values / 1e6, b.price.values; k = np.searchsorted(bt, bt - 0.1, "right") - 1; r = np.where(k >= 0, bp / bp[np.maximum(k, 0)] - 1, 0.0); j = np.flatnonzero(np.abs(r) >= JUMP); j = j[np.diff(np.concatenate([[-1e9], bt[j]])) > 10]
    ht, hp, hs, hv = h.timestamp.values / 1e6, h.price.values, np.where(h.side == "buy", 1, -1), (h.price * h.amount).values; own = H[:, 5]; m = 0
    for i in j:
        t, d = bt[i], int(np.sign(r[i])); q = np.searchsorted(own, t - 0.05, "right") - 1
        if q < 1 or t - 0.4 < ht[0]: continue
        old = H[q, 2] if d > 0 else H[q, 1]; a, z = np.searchsorted(ht, [t - 0.3, t + 1.5]); w = (hs[a:z] == d) & (d * (hp[a:z] / old - 1) < 2e-4); flow += np.histogram(ht[a:z][w] - t, B, weights=hv[a:z][w])[0]; x = ht[a:z][w & (ht[a:z] > t)]; first.append(x[0] - t if len(x) else np.nan)
        a0, z0 = np.searchsorted(ht, [t - 10.3, t - 8.5]); w0 = hs[a0:z0] == d; base += np.histogram(ht[a0:z0][w0] - t + 10, B, weights=hv[a0:z0][w0])[0]
        e = np.searchsorted(own, t + 3); p = H[q:e, 2] if d > 0 else H[q:e, 1]; g = np.flatnonzero(d * (p / old - 1) > 1e-4); gone.append(own[q + g[0]] - t if len(g) else np.nan)
        a1 = np.searchsorted(T[:, 0], t - 0.3); z1 = np.searchsorted(T[:, 0], t + 1.5); y = T[a1:z1]; y = y[(y[:, 3] == d)]; lt.append(y[y[:, 0] > t][0, 0] - t if (y[:, 0] > t).any() else np.nan); m += 1
    rows.append((coin, m)); n += m
print("sudden moves of at least", JUMP * 1e4, "bp:", n, dict(rows)); q = lambda v: np.nanpercentile(v, [10, 25, 50, 75, 90]).round(3).tolist(); print("seconds after the move on Bybit (10%, 25%, half, 75%, 90% of cases):")
print("  first market order on Hyperliquid at the old price", q(first), f"(none in {np.mean(np.isnan(first)):.0%})"); print("  old quote on Hyperliquid gone by 1 bp             ", q(gone), f"(never within 3 s in {np.mean(np.isnan(gone)):.0%})"); print("  first market order on Lighter in that direction  ", q(lt))
print("dollars taken at the old price per move, by time after the move (in brackets the normal flow 10 s earlier):"); print("  " + "  ".join(f"{B[i]:+.2f}s {flow[i] / n:,.0f} ({base[i] / n:,.0f})" for i in range(len(flow))))
