"""Three textbook arbitrages, measured on Bybit's public quotes: triangles, dated futures, spot against perp funding."""
import json, sys, time, urllib.request
import numpy as np, pandas as pd
def get(p): return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.bybit.com/v5/market/" + p, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read())["result"]["list"]
N, FEE = int(sys.argv[1]), 0.001
info = {x["symbol"]: (x["baseCoin"], x["quoteCoin"]) for x in json.loads(urllib.request.urlopen("https://api.bybit.com/v5/market/instruments-info?category=spot&limit=1000", timeout=20).read())["result"]["list"] if x["status"] == "Trading"}
gross, net, size, names = [], [], [], []
for _ in range(N):
    t = time.time(); q = {}
    for x in get("tickers?category=spot"):
        if x["symbol"] in info and x["bid1Price"] and x["ask1Price"] and float(x["bid1Price"]) > 0:
            b, c = info[x["symbol"]]; bp, ap = float(x["bid1Price"]), float(x["ask1Price"])
            q[b, c] = (1 / ap, float(x["ask1Size"]) * ap); q[c, b] = (bp, float(x["bid1Size"]))      # units of second per unit of first is stored reversed below
    rate = {(c, b): v[0] for (b, c), v in q.items() if info.get(b + c) == (b, c)}                     # spend quote c, get base b at the ask
    rate |= {(b, c): q[c, b][0] for (b, c) in [k for k in q if info.get(k[0] + k[1]) == k]}           # sell base b, get quote c at the bid
    nb = {}
    for a, b in rate: nb.setdefault(a, set()).add(b)
    best = max(((rate["USDT", a] * rate[a, b] * rate[b, "USDT"] - 1, f"USDT>{a}>{b}>USDT") for a in nb.get("USDT", ()) for b in nb.get(a, ()) if b != "USDT" and (b, "USDT") in rate), default=(np.nan, ""))
    gross.append(best[0] * 1e4); names.append(best[1]); time.sleep(max(0, 3 - (time.time() - t)))
g = np.array(gross); print(f"TRIANGLES: {N} samples, {len(rate)} one-way quotes. Best loop before fees: median {np.median(g):.1f} bps, max {g.max():.1f} bps ({names[int(g.argmax())]}). Fees are 30 bps (3 x 0.10%). Samples that beat the fees: {(g > 30).sum()}")
now = time.time() * 1000; rows = []
px = {x["symbol"]: float(x["bid1Price"] or 0) for x in get("tickers?category=spot")}
for x in get("tickers?category=linear"):
    if x.get("deliveryTime", "0") not in ("0", "") and float(x["bid1Price"] or 0) > 0:
        days = (int(x["deliveryTime"]) - now) / 8.64e7; b = x["symbol"].split("-")[0]; b = b[:-4] if b.endswith("USDT") else b
        if days > 5 and px.get(b + "USDT"): rows.append((x["symbol"], round(days), (float(x["bid1Price"]) / px[b + "USDT"] - 1) * 365 / days * 100, float(x["turnover24h"]) / 1e6))
f = pd.DataFrame(rows, columns=["future", "days", "basis_pct_yr", "vol_musd"]).sort_values("vol_musd", ascending=False); print("DATED FUTURES against spot, before fees:\n", f.head(8).round(2).to_string(index=False))
