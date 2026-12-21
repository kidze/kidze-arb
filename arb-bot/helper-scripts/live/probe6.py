"""Public data only. The accounts that were on the resting side of yesterday's NOT sweep: what do real far-order accounts look like, and does the margin identity hold for orders far from the market?"""
import asyncio, json, sys, collections
import aiohttp
HL = "https://api.hyperliquid.xyz/info"
async def main():
    case = json.load(open(sys.argv[1]))
    tr = case["hyperliquid"]                     # (time, price, size, side, buyer, seller)
    low = min(x[1] for x in tr)
    sweep = [x for x in tr if x[1] <= low * 1.012 and x[3] == "A" and len(x) >= 6]
    who = collections.Counter()
    for x in sweep:
        who[x[4]] += x[1] * x[2]
    print(f"trades in the file {len(tr)}, lowest price {low}, sweep trades {len(sweep)}, resting buyers {len(who)}")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            async with http.post(HL, json=body) as r:
                return await r.json()
        meta, ctx = await ask({"type": "metaAndAssetCtxs"})
        mark = {u["name"]: float(c["markPx"]) for u, c in zip(meta["universe"], ctx) if c.get("markPx")}
        maxlev = {u["name"]: u["maxLeverage"] for u in meta["universe"]}
        for addr, usd in who.most_common(8):
            st = await ask({"type": "clearinghouseState", "user": addr}); await asyncio.sleep(0.3)
            oo = await ask({"type": "frontendOpenOrders", "user": addr}); await asyncio.sleep(1.2)
            value, wd = float(st["marginSummary"]["accountValue"]), float(st["withdrawable"])
            used = float(st["marginSummary"]["totalMarginUsed"])
            o = [x for x in oo if not x.get("reduceOnly") and not x.get("isTrigger") and x["coin"] in mark]
            far = [x for x in o if abs(float(x["limitPx"]) / mark[x["coin"]] - 1) >= 0.025]
            coins = {x["coin"] for x in far}
            pos = {p["position"]["coin"]: float(p["position"]["szi"]) for p in st["assetPositions"]}
            lev = {p["position"]["coin"]: p["position"]["leverage"]["value"] for p in st["assetPositions"]}
            need = 0.0
            per = collections.defaultdict(lambda: [0.0, 0.0])
            for x in o:
                per[x["coin"]][0 if x["side"] == "B" else 1] += float(x["limitPx"]) * float(x["sz"])
            for c in set(per) | set(pos):
                if c in mark:
                    p = pos.get(c, 0.0) * mark[c]
                    need += max(abs(p + per[c][0]), abs(p - per[c][1])) / lev.get(c, maxlev[c])
            print(f"{addr[:6]}..{addr[-4:]} bought ${usd:8,.0f} in the sweep | account ${value:12,.0f} | orders {len(o):4d}, of which 2.5%+ from the market {len(far):4d} on {len(coins):3d} coins worth ${sum(float(x['limitPx']) * float(x['sz']) for x in far):12,.0f}"
                  f" | all waiting ${sum(float(x['limitPx']) * float(x['sz']) for x in o):12,.0f} | margin held (value - free) ${value - wd:11,.0f}; positions alone ${used:10,.0f}; my sum with orders (highest leverage where unknown) ${need:11,.0f}")
            if far:
                sz = sorted(float(x["limitPx"]) * float(x["sz"]) for x in far)
                print(f"      far orders: middle size ${sz[len(sz) // 2]:,.0f}, largest ${sz[-1]:,.0f}; examples: " + ", ".join(f"{x['coin']} {x['side']} {abs(float(x['limitPx']) / mark[x['coin']] - 1):.1%} away ${float(x['limitPx']) * float(x['sz']):,.0f}" for x in far[:6]))
asyncio.run(main())
