"""Turn the raw downloads into one aligned 4-hour panel: price, funding paid, liquidity, per coin and venue.

Timing rule used everywhere: index t is a moment (the end of a 4h bar). Close[t] is the last trade before t.
Fund[t] is the sum of funding settled in (t-4h, t]. Liq[t] uses only bars that ended at or before t.
A position opened at t therefore earns Fund[t+1], never Fund[t]."""
import os, pathlib, sys
import numpy as np, pandas as pd
DATA = pathlib.Path(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "data"))
VEN = ["LT", "HL", "AS", "BY", "BN"]
BAR = 4 * 3600000


def build(end=None):
    """end: cut every input at this moment (ms). Used by the look-ahead check."""
    u = pd.read_parquet(DATA / "universe.parquet")
    if (DATA / "universe_bn.parquet").exists(): u = pd.concat([u, pd.read_parquet(DATA / "universe_bn.parquet")], ignore_index=True)
    files = {(r.venue, r.sym): f"{r.venue}__{r.sym.replace(':', '~')}.parquet" for r in u.itertuples()}
    u = u[[(DATA / "c4h" / files[v, s]).exists() and (DATA / "fund" / files[v, s]).exists() for v, s in zip(u.venue, u.sym)]]
    n = u.groupby("coin").venue.transform("nunique"); u = u[n >= 2]
    # the most liquid listing when one venue has two for the same asset (for example HL main and HIP-3)
    u = u.sort_values("days", ascending=False).drop_duplicates(["venue", "coin"])
    t0 = int(pd.Timestamp("2025-01-01").timestamp() * 1000)
    stop = end or (int(u.attrs.get("now", 0)) or max(pd.read_parquet(DATA / "c4h" / files[r.venue, r.sym], columns=["t"]).t.max() for r in u[u.venue.isin(["AS", "BY"])].head(40).itertuples()))
    T = np.arange(t0 + BAR, stop + 1, BAR)                 # bar END times, complete bars only
    coins = sorted(u.coin.unique()); ci = {c: i for i, c in enumerate(coins)}
    shp = (len(T), len(coins), len(VEN))
    P = {k: np.full(shp, np.nan) for k in ("C", "H", "L", "F", "VOL")}
    lsym = np.full(shp[1:], None, object)
    for r in u.itertuples():
        i, j = ci[r.coin], VEN.index(r.venue); lsym[i, j] = r.sym
        c = pd.read_parquet(DATA / "c4h" / files[r.venue, r.sym])
        c = c[(c.t + BAR <= T[-1]) & (c.t + BAR >= T[0])]
        c = c[c.usd > 0]                                     # no volume = nobody could trade there (halted, or delisted with a frozen price)
        k = ((c.t.values + BAR - T[0]) // BAR).astype(int)
        P["C"][k, i, j], P["H"][k, i, j], P["L"][k, i, j], P["VOL"][k, i, j] = c.c, c.h, c.l, c.usd
        f = pd.read_parquet(DATA / "fund" / files[r.venue, r.sym])
        f = f[(f.t <= T[-1] + 60000) & (f.t > T[0] - BAR)]
        s = (f.t.values + 30000) // 60000 * 60000            # some venues stamp a few ms after the hour
        k = np.ceil((s - T[0]) / BAR).astype(int); ok = (k >= 0) & (k < len(T)); k, s = k[ok], s[ok]
        rate = f.rate.values[ok].astype(float)
        if r.venue == "LT":                                  # Lighter reports USD per coin: divide by the price of that bar
            rate = rate / P["C"][k, i, j]
        a = np.zeros(len(T)); cnt = np.zeros(len(T)); good = np.isfinite(rate)
        np.add.at(a, k[good], rate[good]); np.add.at(cnt, k[good], 1)
        # funding is known only inside the downloaded span; a bar with no settlement inside the span earned zero
        if len(k):
            have = np.zeros(len(T), bool); cuts = np.flatnonzero(np.diff(np.unique(k)) > 6); uk = np.unique(k)
            lo = 0
            for c_ in list(cuts) + [len(uk) - 1]:
                have[uk[lo]:uk[c_] + 1] = True; lo = c_ + 1
            P["F"][have, i, j] = a[have]
    # normalise units (1000PEPE against kPEPE and so on) with powers of ten, against the venue with most data
    wrong = []
    for i in range(len(coins)):
        ref = np.argmax(np.isfinite(P["C"][:, i]).sum(0))
        for j in range(len(VEN)):
            q = P["C"][:, i, j] / P["C"][:, i, ref]; q = q[np.isfinite(q)]
            if len(q):
                k = 10.0 ** -np.round(np.log10(np.median(q)))
                for x in "CHL": P[x][:, i, j] *= k
                if np.median(np.abs(q * k - 1)) > 0.02 or (np.abs(q * k - 1) > 0.5).mean() > 0.02:      # same name, other asset
                    wrong.append((coins[i], VEN[j], VEN[ref]))
                    for x in P: P[x][:, i, j] = np.nan
    if wrong: print("dropped, not the same asset:", wrong)
    v = pd.DataFrame(np.nan_to_num(P["VOL"]).reshape(len(T), -1))
    liq = (v.rolling(42, min_periods=18).sum() / 7).values.reshape(shp)      # 7-day average daily dollar volume
    P["LIQ"] = np.where(np.isfinite(P["C"]), np.minimum(liq, 6 * v.rolling(42, min_periods=18).median().values.reshape(shp)), 0.0)
    return dict(T=T, coins=np.array(coins), sym=lsym, **P)


if __name__ == "__main__":
    p = build(); np.savez_compressed(DATA / "panel.npz", **{k: v for k, v in p.items() if k != "sym"}, sym=p["sym"].astype(str))
    print("bars", len(p["T"]), pd.to_datetime(p["T"][[0, -1]], unit="ms"), "coins", len(p["coins"]))
    for j, v in enumerate(VEN):
        print(v, "coins", int(np.isfinite(p["C"][:, :, j]).any(0).sum()), "| with price", int(np.isfinite(p["C"][:, :, j]).sum()), "| with funding", int(np.isfinite(p["F"][:, :, j]).sum()),
              "| median funding %/yr", round(float(np.nanmedian(p["F"][:, :, j]) * 6 * 365 * 100), 2))
