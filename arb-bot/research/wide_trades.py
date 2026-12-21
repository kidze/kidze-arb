"""How many dollars really traded beyond a wide order on Hyperliquid? Every trade of the free sample days (first of a month) around the fills found by wide.py.
usage: wide_trades.py <events.parquet> <X> <download folder> [largest date, default 2025-12-31]"""
import os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
ev, X, out = pd.read_parquet(sys.argv[1]), float(sys.argv[2]), sys.argv[3]; os.makedirs(out, exist_ok=True); lim = pd.Timestamp(sys.argv[4] if len(sys.argv) > 4 else "2025-12-31 23:59")
ev["start"] = pd.to_datetime(ev.t, unit="ms") - pd.Timedelta(hours=4); w = ev[(ev.on == "HL") & (ev.X == X) & (ev.start.dt.day == 1) & (ev.start <= lim)].copy(); HLNAME = {"PEPE": "KPEPE", "BONK": "KBONK", "SHIB": "KSHIB", "FLOKI": "KFLOKI", "LUNC": "KLUNC", "NEIRO": "KNEIRO", "DOGS": "KDOGS"}


def get(ex, day, sym):
    f = os.path.join(out, f"{ex}_{day}_{sym}.csv.gz")
    if not os.path.exists(f):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://datasets.tardis.dev/v1/{ex}/trades/{day.replace('-', '/')}/{sym}.csv.gz", headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r: b = r.read()
            open(f, "wb").write(b)
        except Exception as e: return None
    x = pd.read_csv(f, usecols=["timestamp", "side", "price", "amount"]); x["t"] = x.timestamp / 1e6; x["usd"] = x.price * x.amount; return x if len(x) else None


def one(r):
    day = r.start.strftime("%Y-%m-%d"); h = get("hyperliquid", day, HLNAME.get(r.coin, r.coin)); ref, nm = None, None
    for ex, s in (("bybit", f"{r.coin}USDT"), ("bybit", f"1000{r.coin}USDT"), ("binance-futures", f"{r.coin}USDT"), ("binance-futures", f"1000{r.coin}USDT")):
        ref = get(ex, day, s)
        if ref is not None: nm = f"{ex[:7]} {s}"; break
    if h is None or ref is None: return f"{day} {r.coin}: no trades in the archive (Hyperliquid {h is not None}, reference {nm})"
    a, b = r.start.timestamp(), r.start.timestamp() + 14400; k = np.searchsorted(ref.t.values, h.t.values, "right") - 1; h = h[k >= 0].copy(); h["ref"] = ref.price.values[k[k >= 0]]; q = h.price / h.ref; h["fair"] = h.ref * q.rolling(400, min_periods=20).median().shift(1); z = h[(h.t >= a) & (h.t < b)]; d = r.side
    far = z[d * (z.price / z.fair - 1) < -X]
    if not len(far): m = (-d * (z.price / z.fair - 1)).max(); return f"{day} {r.coin} {'buy' if d > 0 else 'sell'}: never {X:.0%} away against {nm}, at most {m:.1%}"
    t0 = far.t.iloc[0]; first = far[far.t < t0 + 60]; back = h[(h.t > t0) & (d * (h.price / h.fair - 1) > -0.005)]; left = min(first.usd.sum(), 1000.0); later = ref[ref.t >= t0 + 2]; fair2 = later.price.iloc[0] / ref.price.values[max(np.searchsorted(ref.t.values, t0, "right") - 1, 0)] - 1 if len(later) else np.nan
    return f"{day} {r.coin} {'buy' if d > 0 else 'sell'}: {pd.Timestamp(t0, unit='s'):%H:%M:%S} {len(far)} trades ${far.usd.sum():,.0f} beyond {X:.0%} in 4 h, ${first.usd.sum():,.0f} in the first minute, worst {(-d * (far.price / far.fair - 1)).max():.1%}; back within 0.5% after {back.t.iloc[0] - t0 if len(back) else np.nan:.0f} s; {nm} moved {fair2 * d:+.2%} for us in the next 2 s"


with ThreadPoolExecutor(5) as ex: [print(x) for x in ex.map(one, w.itertuples())]
