"""Fills of the test where Hyperliquid itself was calm (the order price was less than 1.5% from Hyperliquid's own 60-second median): these come from the fair price running onto the order,
and they are the only kind that could also happen on the coin days the test leaves out. How many are there on the days with full data, and what do they cost?
usage: wide2_calm_fills.py <data folder>"""
import glob, json, os, sys
import numpy as np, pandas as pd
w = sys.argv[1]; cache = {}


def med60(day, coin, t):
    k = (day, coin)
    if k not in cache:
        H = np.load(f"{w}/hl/{day}_{coin}.npy"); d0 = pd.Timestamp(day, tz="UTC").timestamp(); sec = np.arange(d0, d0 + 86400); j = np.searchsorted(H[:, 0], sec, "right") - 1; last = pd.Series(np.where(j >= 0, H[np.maximum(j, 0), 1], np.nan)); cache[k] = (d0, last.rolling(60, min_periods=20).median().values)
    d0, m = cache[k]; return m[int(np.clip(t - d0, 0, 86399))]


def look(f, label, coin_days, left_out, days=12):
    if not len(f): return
    f = f.copy(); f["dev"] = [abs(r.price / med60(r.day, r.coin, r.t) - 1) for r in f.itertuples()]; f["u"] = f.pnl * f.usd; c = f[f.dev < .015]
    per = len(c) / coin_days; print(f"{label}: {len(f)} fills, of which {len(c)} with Hyperliquid calm: ${c.u.sum():.0f} together, {c.u.mean() if len(c) else 0:+.1f} each, {per:.4f} per coin day with full data | if the {left_out} left-out coin days had them at the same rate: {per * left_out:.1f} more fills, ${per * left_out * (c.u.mean() if len(c) else 0):+.0f} in {days} days")
    if len(c): print(c.sort_values("u")[["day", "coin", "side", "X", "usd", "away", "dev", "secs", "pnl", "u"]].round(4).head(8).to_string(index=False))


f26 = pd.read_parquet(f"{w}/v2_final_2026_2.parquet"); look(f26, "2026, frozen setting, as planned", 464, 1023)
g = pd.read_parquet(f"{w}/v2_grid_addons_2025.parquet"); S = '{"X": 0.03, "near": 0.01, "far": 0.005, "layers": [{}, {"X": 0.05, "near": 0.01, "far": 0.02}]}'
for fn in sorted(glob.glob(f"{w}/v2_addons_[0-9]*.parquet")):
    f = pd.read_parquet(fn)
    if f.setting.iloc[0] == S: look(f, "2025, frozen setting, " + f.speed.iloc[0][:22], 421, 1226)
