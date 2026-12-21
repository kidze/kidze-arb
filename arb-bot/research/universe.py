"""Choose what to download in depth: the same asset on 2+ venues, confirmed by price, with real volume.

Delisted markets are kept, so coins that died are in the test too. The liquidity floor here only decides
what is worth downloading. The backtest applies its own floor, day by day, using past volume only."""
import os, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from names import canon

DATA = pathlib.Path(os.environ.get("ARB_DATA") or os.path.join(os.environ["TEMP"], "claude-scratch", "arb", "data"))
FLOOR = float(sys.argv[1]) if len(sys.argv) > 1 else 1e6
m = pd.read_parquet(DATA / "markets.parquet")
d = pd.read_parquet(DATA / "daily.parquet")
d["day"] = pd.to_datetime(d.t, unit="ms")
m["coin"] = [canon(v, s) for v, s in zip(m.venue, m.sym)]
m = m.dropna(subset=["coin"])
d = d.merge(m[["venue", "sym", "coin", "mid", "live"]], on=["venue", "sym"])
d = d[d.usd > 0].sort_values(["venue", "sym", "day"])
d["v7"] = d.groupby(["venue", "sym"]).usd.transform(lambda x: x.rolling(7, min_periods=3).median())
px = d.pivot_table(index="day", columns=["coin", "venue", "sym"], values="c")
keep, bad = [], []
for coin, g in d.groupby("coin"):
    cols = [c for c in px.columns if c[0] == coin]
    if len({c[1] for c in cols}) < 2:
        continue
    liq = {c: d[(d.venue == c[1]) & (d.sym == c[2])].set_index("day").v7 for c in cols}
    for c in cols:
        ok_days = None
        for o in cols:
            if o[1] == c[1]:
                continue
            r = (px[c] / px[o]).dropna()
            if len(r) < 5:
                continue
            k = 10.0 ** np.round(np.log10(r.median()))
            e = (r / k - 1).abs()
            # identity only. Pairs that are the same asset but diverged badly STAY IN: they are the real risk.
            if e.median() > 0.02 or (np.abs(r / k - 1) > 0.5).mean() > 0.02:
                bad.append((coin, c[1], c[2], o[1], o[2], round(float(r.median()), 5), round(float(e.median()), 4)))
                continue
            both = pd.concat([liq[c], liq[o]], axis=1).dropna().min(axis=1)
            days = both.index[both >= FLOOR]
            if len(days):
                ok_days = days if ok_days is None else ok_days.union(days)
        if ok_days is not None and len(ok_days) >= 3:
            x = m[(m.venue == c[1]) & (m.sym == c[2])].iloc[0]
            keep.append(dict(venue=c[1], sym=c[2], coin=coin, mid=int(x.mid), live=bool(x.live), days=len(ok_days),
                             t0=int((ok_days.min() - pd.Timedelta(days=12)).timestamp() * 1000)))
u = pd.DataFrame(keep)
u["t0"] = u.t0.clip(lower=int(pd.Timestamp("2025-01-01").timestamp() * 1000))
u = u[u.groupby("coin").venue.transform("nunique") >= 2].sort_values("days", ascending=False).reset_index(drop=True)
u.to_parquet(DATA / "universe.parquet")
hrs = (pd.Timestamp.now("UTC").timestamp() * 1000 - u.t0) / 3.6e6
print("coins", u.coin.nunique(), "markets", len(u)); print(u.groupby(["venue", "live"]).size().to_string())
print("calls: HL", int((hrs[u.venue == "HL"] / 500 + 1).sum()), "x45 weight; Lighter", int((hrs[u.venue == "LT"] / 750 + hrs[u.venue == "LT"] / 4 / 500 + 2).sum()))
b = pd.DataFrame(bad, columns=["coin", "v1", "s1", "v2", "s2", "ratio", "err"]).drop_duplicates("coin")
print("same name, different price (dropped pairs):", len(b), "coins e.g.\n", b.head(25).to_string())
