"""ZETA on 8-9 December 2026: Hyperliquid far above Bybit for a long time. 5-minute candles of both. How long, how far, and what would a sell order 3% above fair have gone through?"""
import json, time, urllib.request, numpy as np, pandas as pd
def get(u, b=None):
    for k in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, json.dumps(b).encode() if b else None, {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}), timeout=30))
        except Exception as e: err = e; time.sleep(3 + 3 * k)
    raise err
t0, t1 = int(pd.Timestamp("2026-12-08 12:00", tz="UTC").timestamp() * 1000), int(pd.Timestamp("2026-12-10 12:00", tz="UTC").timestamp() * 1000)
h = pd.DataFrame(get("https://api.hyperliquid.xyz/info", dict(type="candleSnapshot", req=dict(coin="ZETA", interval="5m", startTime=t0, endTime=t1)))); h = h.set_index("t")[["o", "h", "l", "c", "v"]].astype(float); R = []; e = t1
while e > t0:
    q = get(f"https://api.bybit.com/v5/market/kline?category=linear&symbol=ZETAUSDT&interval=5&limit=1000&start={t0}&end={e}")["result"]["list"]
    if not q: break
    R += q; e = int(q[-1][0]) - 1; time.sleep(.4)
b = pd.DataFrame(R).iloc[:, :6].astype(float); b.columns = ["t", "bo", "bh", "bl", "bc", "bv"]; b = b.drop_duplicates("t").set_index("t").sort_index(); j = h.join(b, how="inner"); j["ratio"] = j.c / j.bc - 1; j["when"] = pd.to_datetime(j.index, unit="ms").strftime("%m-%d %H:%M"); j["hi"] = j.h / j.bh - 1; j["lo"] = j.l / j.bl - 1
print("candles", len(j), "| Bybit price from", j.bc.iloc[0], "low", j.bl.min(), "high", j.bh.max(), "| HL low", j.l.min(), "high", j.h.max()); print("closing gap HL over Bybit:", {q: f"{j.ratio.quantile(q):+.2%}" for q in (.01, .1, .5, .9, .99)}, "| candles with a closing gap above 3%:", int((abs(j.ratio) > .03).sum()))
x = j[(abs(j.ratio) > .02) | (j.hi > .03) | (j.lo < -.03)]; print(x[["when", "bc", "c", "ratio", "hi", "lo", "v"]].round(4).to_string(index=False))
f = get("https://api.hyperliquid.xyz/info", dict(type="fundingHistory", coin="ZETA", startTime=t0, endTime=t1)); print("funding an hour, HL:", {time.strftime("%d %H", time.gmtime(z["time"] / 1000)): f"{float(z['fundingRate']):+.3%}" for z in f if abs(float(z["fundingRate"])) > 5e-4})
