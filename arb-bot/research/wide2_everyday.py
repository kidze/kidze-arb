"""Every day since 30 October with the version-2 orders, certain fills only (candles), and the same count on the recorded test days, to compare with the trade-by-trade test.
usage: wide2_everyday.py <folder with recent15m/, recent5m/ (from wide_recent.py pull) and tardis/wt/ (recorded days, v2_final_2026_2.parquet from wide2.py final)>"""
import glob, os, sys
import numpy as np, pandas as pd
S = sys.argv[1]; COST = 1.5e-4 + 4.5e-4 + 10e-4          # one wallet: maker fee in, taker fee and 0.1% slippage out


def trades(h, b, w, X, BAR, volume=True):
    i = pd.DataFrame(b[:, 1:4], index=b[:, 0].astype("i8"), columns=["bh", "bl", "bc"]); z = pd.DataFrame(h[:, 1:5], index=h[:, 0].astype("i8"), columns=["hh", "hl", "hc", "v"])
    if not len(i) or not len(z): return []
    z = z.reindex(range(int(max(i.index[0], z.index[0])), int(min(i.index[-1], z.index[-1])) + 1, 60000 * BAR)); i = i.reindex(z.index).ffill()
    if len(z) < w + 2: return []
    T, hc, bc, v = z.index.to_numpy(), z.hc.ffill().to_numpy(), i.bc.to_numpy(), z.v.fillna(0); day = v.rolling(1440 // BAR, min_periods=720 // BAR).sum().shift(1).to_numpy() if volume else np.full(len(z), 1e18)
    r = pd.Series(hc / bc, index=z.index).rolling(w, min_periods=w).median().shift(1).to_numpy(); lo, hi = np.minimum(i.bl, i.bl.shift(1)).to_numpy() * r, np.maximum(i.bh, i.bh.shift(1)).to_numpy() * r; v = v.to_numpy(); out = []
    for d, hit in ((1, z.hl.to_numpy() < lo * (1 - X)), (-1, z.hh.to_numpy() > hi * (1 + X))):
        free = 0
        for k in np.flatnonzero(hit & (day >= 2e5)):
            if T[k] < free: continue
            gap = d * (hc[k:k + 1440 // BAR + 1] / (bc[k:k + 1440 // BAR + 1] * r[k]) - 1); back = np.flatnonzero(abs(gap) <= .005); j = int(back[0]) if len(back) else len(gap) - 1; free = T[k] + (j + 1) * 60000 * BAR
            out.append(dict(t=T[k], end=T[k] + j * 60000 * BAR, side=d, X=X, usd=min(2000.0, v[k]), res=(1 / (1 - X) - 1 if d > 0 else 1 - 1 / (1 + X)) + gap[j] - COST, ratio=r[k]))
    return out


def account(q):
    """Safety rule (usual ratio within 2% of normal), then only what $10,000 can carry at the same time."""
    if not len(q): return q
    q = q[abs(q.ratio / 10 ** np.round(np.log10(q.ratio)) - 1) <= .02].sort_values("t"); open_, keep = [], []
    for x in q.itertuples(): open_ = [e for e in open_ if e[0] > x.t]; ok = sum(e[1] for e in open_) + x.usd <= 10000 + 1e-6; keep.append(ok); open_ += [(x.end, x.usd)] if ok else []
    return q[keep]


print("EVERY DAY (candles from the exchanges), certain fills only, $2,000 an order, one wallet, safety rule, cash for $10,000 of positions")
for BAR, ws, folder in ((15, (1, 2, 4), "recent15m"), (5, (2, 3, 6), "recent5m")):
    files = sorted(glob.glob(f"{S}/{folder}/*.npz")); Z = [(os.path.basename(f)[:-4], np.load(f)) for f in files]; first = min(z["h"][0, 0] for _, z in Z); end = max(z["h"][-1, 0] for _, z in Z); days = (end - first) / 86400000
    for w in ws:
        q = account(pd.DataFrame([dict(coin=n, **x) for n, z in Z for X in (.03, .05) for x in trades(z["h"], z["b"], w, X, BAR)])); q["pnl"] = q.res * q.usd; g = q.groupby("X").pnl.agg(["size", "sum"])
        last14 = q[q.t > end - 14 * 86400000].groupby("X").pnl.agg(["size", "sum"])
        print(f"  {BAR:2d}-minute candles, {days:.1f} days, usual ratio from {w * BAR:2d} min: " + " | ".join(f"order at {X:.0%}: {int(g.loc[X, 'size']) if X in g.index else 0} fills, ${g.loc[X, 'sum'] if X in g.index else 0:,.0f} = ${(g.loc[X, 'sum'] if X in g.index else 0) / days:.1f} a day" for X in (.03, .05)) + f" | both ${q.pnl.sum() / days:.1f} a day | last 14 days: " + ", ".join(f"{X:.0%}: {int(last14.loc[X, 'size']) if X in last14.index else 0} fills ${last14.loc[X, 'sum'] if X in last14.index else 0:.0f}" for X in (.03, .05)))

print("\nTHE SAME COUNT ON THE RECORDED TEST DAYS (15-minute candles built from the recorded trades) against the trade-by-trade test")
for y, tick in (("2025", None), ("2026", f"{S}/tardis/wt/v2_final_2026_2.parquet")):
    m = pd.read_parquet(f"{S}/tardis/wt/meta_{y}.parquet"); m = m[(m.far >= .015) & (m.past >= 2e5) & ~m.sym.str.contains(":")]; names = [x for x in m.day + "_" + m.sym if os.path.exists(f"{S}/tardis/wt/ref/{x}.npy")]; rows = {w: [] for w in (1, 2, 4)}
    for n in names:
        H, R = np.load(f"{S}/tardis/wt/hl/{n}.npy"), np.load(f"{S}/tardis/wt/ref/{n}.npy"); k = lambda t: (t // 900 * 900000).astype("i8")
        h = pd.DataFrame(dict(p=H[:, 1], u=H[:, 1] * H[:, 2]), index=k(H[:, 0])).groupby(level=0).agg(hh=("p", "max"), hl=("p", "min"), hc=("p", "last"), v=("u", "sum")).reset_index().to_numpy("f8")
        b = pd.Series(R[:, 1], index=k(R[:, 0])).groupby(level=0).agg(["max", "min", "last"]).reset_index().to_numpy("f8")
        for w in rows:
            for X in (.03, .05): rows[w] += [dict(coin=n[11:], day=n[:10], **x) for x in trades(h, b, w, X, 15, volume=False)]
    for w in rows:
        q = account(pd.DataFrame(rows[w])); q["pnl"] = q.res * q.usd; g = q.groupby("X").pnl.agg(["size", "sum"]); print(f"  {y}, usual ratio from {w * 15:2d} min: " + " | ".join(f"order at {X:.0%}: {int(g.loc[X, 'size']) if X in g.index else 0} certain fills, ${g.loc[X, 'sum'] if X in g.index else 0:,.0f}" for X in (.03, .05)) + f" | by day (both): {q.groupby('day').pnl.sum().round(0).astype(int).to_dict()}")
    if tick:
        f = pd.read_parquet(tick); f["u"] = f.pnl * f.usd; print(f"  {y}, trade-by-trade test, as planned: " + " | ".join(f"order at {X:.0%}: {int((np.isclose(f.X, X)).sum())} fills, ${f.u[np.isclose(f.X, X)].sum():,.0f}" for X in (.03, .05)), "| by day (both):", f.groupby("day").u.sum().round(0).astype(int).to_dict())
