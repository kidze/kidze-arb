"""Public data only. For accounts with many waiting orders: what does the exchange itself say they have free, per coin, and how do their orders end?"""
import asyncio, json, collections
import aiohttp
HL = "https://api.hyperliquid.xyz/info"
WHO = ["0xc191", "0x7684", "0x33ad", "0xb7bd", "0x0efb"]

async def main():
    makers = [m for m, v in json.load(open("makers.json"))]
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            async with http.post(HL, json=body) as r:
                return await r.json()
        for pre in WHO:
            addr = next(m for m in makers if m.startswith(pre))
            st = await ask({"type": "clearinghouseState", "user": addr})
            oo = await ask({"type": "frontendOpenOrders", "user": addr})
            ms, cs = st["marginSummary"], st["crossMarginSummary"]
            print(f"\n{addr[:6]}..{addr[-4:]}: account value {float(ms['accountValue']):,.0f} | positions {float(ms['totalNtlPos']):,.0f} | margin used by positions {float(ms['totalMarginUsed']):,.0f} | cross maintenance {float(st['crossMaintenanceMarginUsed']):,.0f} | free to withdraw {float(st['withdrawable']):,.0f}"
                  f" | value - margin used - free = {float(ms['accountValue']) - float(ms['totalMarginUsed']) - float(st['withdrawable']):,.0f}")
            per = collections.defaultdict(lambda: [0.0, 0.0, 0])
            for o in oo:
                if o.get("reduceOnly") or o.get("isTrigger"):
                    continue
                per[o["coin"]][0 if o["side"] == "B" else 1] += float(o["limitPx"]) * float(o["sz"])
                per[o["coin"]][2] += 1
            pos = {p["position"]["coin"]: p["position"] for p in st["assetPositions"]}
            total = 0.0
            for coin, (b, s, n) in sorted(per.items(), key=lambda kv: -max(kv[1][:2]))[:4]:
                a = await ask({"type": "activeAssetData", "user": addr, "coin": coin})
                await asyncio.sleep(1.1)
                lev = a["leverage"]["value"]
                p = float(pos[coin]["positionValue"]) * (1 if float(pos[coin]["szi"]) > 0 else -1) if coin in pos else 0.0
                print(f"   {coin:8s} {n:4d} orders: buys {b:12,.0f}  sells {s:12,.0f} | position {p:12,.0f} | leverage {a['leverage']['type']} {lev} | the exchange says free to trade: buy {float(a['availableToTrade'][0]):12,.0f}  sell {float(a['availableToTrade'][1]):12,.0f}"
                      f" | largest order now: buy {float(a['maxTradeSzs'][0]) * float(a['markPx']):12,.0f}  sell {float(a['maxTradeSzs'][1]) * float(a['markPx']):12,.0f}")
            # every coin: margin if all waiting orders of the worse side were added to the position, at the account's own leverage where known (positions), else the coin's highest
            ho = await ask({"type": "historicalOrders", "user": addr})
            await asyncio.sleep(6)
            c = collections.Counter(h["status"] for h in ho)
            ts = [h["statusTimestamp"] for h in ho]
            print(f"   last {len(ho)} orders ({(max(ts) - min(ts)) / 60000:.1f} minutes): {dict(c.most_common())}")

asyncio.run(main())
