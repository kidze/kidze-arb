# How often does Bitcoin jump like at 20:09 today? One year of 1-minute candles from Bybit's public price service.
import json, sys, time, urllib.request, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
out = sys.argv[1]; end = int(time.time() // 60 * 60000); start = end - 365 * 86400000; F = os.path.join(out, "btc_1m.parquet")
def get(a):
    for k in range(6):
        try:
            r = urllib.request.Request(f"https://api.bybit.com/v5/market/kline?category=linear&symbol=BTCUSDT&interval=1&start={a}&end={a + 999 * 60000}&limit=1000", headers={"User-Agent": "Mozilla/5.0"}); j = json.load(urllib.request.urlopen(r, timeout=20))
            if j.get("retCode") == 0: time.sleep(0.4); return [[float(x) for x in q[:6]] for q in j["result"]["list"]]
        except Exception as e: last = e
        time.sleep(1 + k)
    raise RuntimeError(f"{a}: {last if 'last' in dir() else j}")
if not os.path.exists(F):
    with ThreadPoolExecutor(4) as ex: d = [y for z in ex.map(get, range(start, end, 1000 * 60000)) for y in z]
    pd.DataFrame(d, columns=["t", "o", "h", "l", "c", "v"]).drop_duplicates("t").sort_values("t").to_parquet(F)
x = pd.read_parquet(F); x["time"] = pd.to_datetime(x.t, unit="ms") + pd.Timedelta(hours=7); x["range"] = (x.h / x.l - 1) * 100; x["move"] = (x.c / x.o - 1).abs() * 100
print("minutes", len(x), "from", x.time.iloc[0], "to", x.time.iloc[-1], "| missing", int((x.t.iloc[-1] - x.t.iloc[0]) / 60000 + 1 - len(x)))
print("today:"); print(x[x.time.between("2026-12-20 20:08", "2026-12-20 20:12")][["time", "o", "h", "l", "c", "range", "move"]].round(2).to_string(index=False))
R = float(x[x.time == "2026-12-20 20:09"]["range"].iloc[0])
for lim in (0.5, 0.75, 1.0, round(R, 2), 2.0):
    y = x[x["range"] >= lim]; ev = (y.t.diff().fillna(1e12) > 30 * 60000).sum(); print(f"minutes with a high-low range of at least {lim}%: {len(y):5d} | separate events (30 minutes apart): {ev:4d} a year | last 90 days: {int((y[y.t > end - 90 * 86400000].t.diff().fillna(1e12) > 30 * 60000).sum())}")
