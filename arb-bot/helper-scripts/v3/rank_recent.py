"""Recent ordinary days (candles): where do the certain hits of the 3% order fall, by how much the coin traded in the 24 hours before?"""
import glob, os, sys
import numpy as np, pandas as pd
S = sys.argv[1]
src = open(os.path.join(sys.argv[2], "wide2_everyday.py"), encoding="utf-8").read().split('print("EVERY DAY')[0].replace("S = sys.argv[1]; COST", "COST")
exec(src)
for BAR, w, folder in ((15, 2, "recent15m"), (5, 3, "recent5m"), (1, 10, "recent1m")):
    Z = [(os.path.basename(f)[:-4], np.load(f)) for f in sorted(glob.glob(f"{S}/{folder}/*.npz"))]
    if not Z: continue
    q = pd.DataFrame([dict(coin=n, **x) for n, z in Z for x in trades(z["h"], z["b"], w, .03, BAR)])
    q = q[abs(q.ratio / 10 ** np.round(np.log10(q.ratio)) - 1) <= .02].sort_values("t").reset_index(drop=True)
    vol = pd.DataFrame({n: pd.Series(z["h"][:, 4], index=z["h"][:, 0].astype("i8")) for n, z in Z}).sort_index().fillna(0)
    day = vol.rolling(1440 // BAR, min_periods=720 // BAR).sum().shift(1)
    on = day >= 2e5; rank = day.where(on).rank(axis=1, ascending=False, method="first"); n_on = on.sum(axis=1)
    q["pos"] = [rank.at[t, c] for t, c in zip(q.t, q.coin)]; q["n"] = [n_on.at[t] for t in q.t]; q["day$M"] = [day.at[t, c] / 1e6 for t, c in zip(q.t, q.coin)]
    days = (vol.index[-1] - vol.index[0]) / 86400000
    print(f"\n{BAR}-minute candles, {days:.0f} days, {len(Z)} coins, on the list at a time: {int(n_on[n_on > 0].median())} | certain hits of the 3% order: {len(q)} on {q.coin.nunique()} coins, average result {q.res.mean() * 100:+.2f}% per hit")
    print("  place of the hit coin among the list by 24-hour volume (1 = most traded):", sorted(q.pos.astype(int).tolist()))
    for k in (10, 20, 30, 40, 60, 80, 999):
        g = q[q.pos <= k]; kk = np.minimum(k, g.n)
        print(f"  orders only on the {k:3d} most traded: hits {len(g):2d} ({len(g) / len(q):4.0%}) | at orders worth the account in total (${10000 / min(k, n_on.median()):5.0f} each): ${(g.res * 10000 / kk).sum() / days:5.2f} a day before requests, ${(g.res * 10000 / kk).sum() / days * 365:6.0f} a year"
              f" | by half: ${(g.res * 10000 / kk)[g.t < q.t.min() + (q.t.max() - q.t.min()) / 2].sum():6.1f} / ${(g.res * 10000 / kk)[g.t >= q.t.min() + (q.t.max() - q.t.min()) / 2].sum():6.1f}")
    print("  the hits:", [(pd.Timestamp(t, unit="ms").strftime("%m-%d %H:%M"), c, int(p), f"{r * 100:+.1f}%") for t, c, p, r in zip(q.t, q.coin, q.pos, q.res)])
