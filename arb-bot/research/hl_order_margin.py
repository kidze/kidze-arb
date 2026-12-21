"""Do waiting orders on Hyperliquid tie up cash? Every account there is public. For vaults with many waiting orders, compare the margin all their orders would need with the cash that
is free. usage: hl_order_margin.py <hl_vaults.json> [how many vaults, default 120]"""
import json, sys, time, urllib.request
from collections import defaultdict
v = json.load(open(sys.argv[1], encoding="utf-8")); n = int(sys.argv[2]) if len(sys.argv) > 2 else 120
v = v if isinstance(v, list) else v.get("vaults", v); s = [x.get("summary", x) for x in v]; s = [x for x in s if not x.get("isClosed") and float(x.get("tvl", 0)) > 2000]; s.sort(key=lambda x: -float(x["tvl"])); used, t0 = 0, time.time()


def ask(body, w):
    global used
    while used + w > 14 * (time.time() - t0) + 200: time.sleep(0.2)                     # well below the limit of 1,200 a minute
    used += w
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=20))
        except Exception as e: err = e; time.sleep(2 + 3 * k)
    return None


meta = ask(dict(type="meta"), 20); lev = {x["name"]: x["maxLeverage"] for x in meta["universe"]}; rows = []
for x in s[:n]:
    a = x["vaultAddress"]; o = ask(dict(type="openOrders", user=a), 20) or []
    o = [q for q in o if q["coin"] in lev and not q.get("reduceOnly")]
    if len(o) < 20: continue
    c = ask(dict(type="clearinghouseState", user=a), 2); val, mu = float(c["marginSummary"]["accountValue"]), float(c["marginSummary"]["totalMarginUsed"]); pos = {p["position"]["coin"]: (float(p["position"]["szi"]), p["position"]["leverage"]["value"]) for p in c["assetPositions"]}
    side = defaultdict(lambda: [0.0, 0.0])
    for q in o: side[q["coin"]][0 if q["side"] == "B" else 1] += float(q["limitPx"]) * float(q["sz"])
    # least possible margin: every order at the coin's largest leverage; once counting both sides, once only the bigger side of each coin
    both = sum((b + s_) / lev[k] for k, (b, s_) in side.items()); one = sum(max(b, s_) / lev[k] for k, (b, s_) in side.items()); big = max(side, key=lambda k: max(side[k]) / lev[k]); d = ask(dict(type="activeAssetData", user=a, coin=big), 2) or {}
    rows.append((x["name"][:24], len(o), len(side), val, val - mu, both, one, d.get("availableToTrade"), big))
print(f"{'vault':24s} orders coins   account   free cash | margin of all orders, both sides / bigger side | free cash the exchange itself reports (buy, sell)")
for r in sorted(rows, key=lambda r: -r[6] / max(r[4], 1)): print(f"{r[0]:24s} {r[1]:5d} {r[2]:5d} {r[3]:11,.0f} {r[4]:11,.0f} | {r[5]:12,.0f} {r[6]:12,.0f}  = {r[5] / max(r[4], 1):5.2f} / {r[6] / max(r[4], 1):5.2f} of the free cash | {[round(float(q)) for q in r[7]] if r[7] else None} {r[8]}")
print("vaults with at least 20 waiting orders:", len(rows), "| more than the free cash would cover (bigger side only):", sum(r[6] > 1.02 * r[4] for r in rows))
