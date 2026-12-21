"""Coin days the test leaves out (no Hyperliquid trade more than 1.5% from the 60-second median): could an order 2% or more away have been hit there at all?
A fill needs a Hyperliquid trade at least 2% away from where the fair price stood 0.6 to 2.1 s earlier. Counted here with Hyperliquid's own last price as the fair price (too strict rather than too kind).
usage: wide2_left_out.py <folder with the daily trade files> <folder with meta_*.parquet>"""
import glob, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd


def day(a):
    f, w = a; d = os.path.basename(f)[:10]; m = pd.read_parquet(f"{w}/meta_{d[:4]}.parquet"); m = m[(m.day == d) & (m.past >= 2e5) & ~m.sym.str.contains(":")]; far = dict(zip(m.sym, m.far)); x = pd.read_csv(f, usecols=["symbol", "timestamp", "price"]); rows = []
    for s, g in x.groupby("symbol", sort=False):
        if s not in far: continue
        t, p = g.timestamp.values / 1e6, g.price.values; o = np.argsort(t, kind="stable"); t, p = t[o], p[o]; r = dict(day=d, sym=s, far=far[s])
        for lag in (0.6, 2.1):
            j = np.searchsorted(t, t - lag, "right") - 1; jump = np.where(j >= 0, np.abs(p / p[np.maximum(j, 0)] - 1), 0.0); r[f"max{lag}"] = float(jump.max()); r[f"n{lag}"] = int((jump >= .02).sum())
        rows.append(r)
    return rows


if __name__ == "__main__":
    fs = sorted(glob.glob(os.path.join(sys.argv[1], "*.csv.gz")))
    with ProcessPoolExecutor(6) as ex: r = pd.DataFrame([y for z in ex.map(day, [(f, sys.argv[2]) for f in fs]) for y in z])
    r["year"] = r.day.str[:4]; r["used"] = r.far >= .015
    for (y, u), g in r.groupby(["year", "used"]):
        print(f"{y} | {'used by the test (a trade 1.5% from the median)' if u else 'LEFT OUT by the test'}: {len(g)} coin days | with a trade 2% away from the price 0.6 s earlier: {int((g['n0.6'] > 0).sum())} coin days ({int(g['n0.6'].sum())} trades) | 2.1 s earlier: {int((g['n2.1'] > 0).sum())} coin days ({int(g['n2.1'].sum())} trades) | largest such move on a left-out day: {g['max2.1'].max():.2%}")
    lo = r[~r.used].sort_values("max2.1", ascending=False).head(8); print(lo[["day", "sym", "far", "max0.6", "max2.1", "n0.6", "n2.1"]].round(4).to_string(index=False))
