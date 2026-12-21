"""Candles of the last 53 days, certain fills only (an order 3% from the fair price that the Hyperliquid candle went through while Bybit did not).
Question: if the bot keeps orders only on the N coins that were hit most recently (within D days), how many of all hits does it still get?"""
import glob, os, sys
import numpy as np, pandas as pd
S = sys.argv[1]
src = open(os.path.join(sys.argv[2], "wide2_everyday.py"), encoding="utf-8").read().split('print("EVERY DAY')[0].replace("S = sys.argv[1]; COST", "COST")
exec(src)
for BAR, w, folder in ((15, 2, "recent15m"), (5, 3, "recent5m")):
    Z = [(os.path.basename(f)[:-4], np.load(f)) for f in sorted(glob.glob(f"{S}/{folder}/*.npz"))]
    q = pd.DataFrame([dict(coin=n, **x) for n, z in Z for x in trades(z["h"], z["b"], w, .03, BAR)])
    q = q[abs(q.ratio / 10 ** np.round(np.log10(q.ratio)) - 1) <= .02].sort_values("t").reset_index(drop=True)
    q["pnl"] = q.res * q.usd
    first, end = min(z["h"][0, 0] for _, z in Z), max(z["h"][-1, 0] for _, z in Z)
    days = (end - first) / 86400000
    print(f"\n{BAR}-minute candles, {days:.0f} days, {len(Z)} coins: {len(q)} certain hits of the 3% order on {q.coin.nunique()} coins, ${q.pnl.sum():,.0f} at $2,000 an order (no account limit) | per coin, the ten busiest: {q.coin.value_counts().head(10).to_dict()}")
    gaps = q.groupby("coin").t.diff().dropna() / 3600000
    print(f"  time since the same coin's hit before: within 1 h {np.mean(gaps <= 1):.0%}, 6 h {np.mean(gaps <= 6):.0%}, 1 day {np.mean(gaps <= 24):.0%}, 3 days {np.mean(gaps <= 72):.0%}, 7 days {np.mean(gaps <= 168):.0%} of the {len(gaps)} repeat hits; first hits of a coin: {q.coin.nunique()}")
    half = first + (end - first) / 2
    for N in (3, 5, 10, 20):
        line = []
        for D in (0.25, 1, 3, 7, 14, 60):
            last, got = {}, []
            for x in q.itertuples():
                hot = sorted((c for c, t in last.items() if x.t - t <= D * 86400000), key=lambda c: -last[c])[:N]
                got.append(x.coin in hot)
                last[x.coin] = x.t
            got = np.array(got)
            a, b = q.t < half, q.t >= half
            line.append(f"{D:g} d: {got.mean():.0%} of hits, {q.pnl[got].sum() / q.pnl.sum():.0%} of $ (1st half {q.pnl[got & a].sum() / max(1e-9, q.pnl[a].sum()):.0%}, 2nd {q.pnl[got & b].sum() / max(1e-9, q.pnl[b].sum()):.0%}), per hit {q.res[got].mean() * 100:+.2f}% against {q.res[~got].mean() * 100:+.2f}% missed")
        print(f"  the {N:2d} coins hit last, within " + " | ".join(line))
