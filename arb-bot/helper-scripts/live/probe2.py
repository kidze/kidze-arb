"""Public data only. Do real accounts hold waiting orders worth far more than their account could carry? And how do their orders end?"""
import asyncio, json, time, collections
import aiohttp
HL = "https://api.hyperliquid.xyz/info"

async def main():
    makers = json.load(open("makers.json"))
    meta = {u["name"]: (u, c) for u, c in json.load(open("meta.json"))}
    out = []
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as http:
        async def ask(body):
            async with http.post(HL, json=body) as r:
                return await r.json()
        for addr, vol in makers[:45]:
            st = await ask({"type": "clearinghouseState", "user": addr})
            await asyncio.sleep(0.3)
            oo = await ask({"type": "frontendOpenOrders", "user": addr})
            await asyncio.sleep(1.2)                                   # 22 weight a pair: stay far under 1,200 a minute
            ms = st.get("marginSummary", {})
            value, pos = float(ms.get("accountValue", 0)), float(ms.get("totalNtlPos", 0))
            lev = {p["position"]["coin"]: p["position"]["leverage"] for p in st.get("assetPositions", ())}
            rest = [o for o in oo if not o.get("reduceOnly") and not o.get("isTrigger")]
            ntl = sum(float(o["limitPx"]) * float(o["sz"]) for o in rest)
            per = collections.Counter()
            for o in rest:
                per[o["coin"]] += float(o["limitPx"]) * float(o["sz"])
            top = per.most_common(1)[0] if per else ("", 0.0)
            maxlev = meta[top[0]][0]["maxLeverage"] if top[0] in meta else None
            out.append(dict(addr=addr, vol=vol, value=value, pos=pos, orders=len(rest), ntl=ntl, top=top, maxlev=maxlev, lev=lev.get(top[0]), withdrawable=float(st.get("withdrawable", 0))))
    json.dump(out, open("accounts.json", "w"))
    print(f"{'account':12s} {'value $':>12s} {'positions $':>12s} {'orders':>6s} {'waiting $':>14s} {'x value':>8s} | largest coin: waiting $, x value, coin's highest leverage, own setting")
    for r in sorted(out, key=lambda r: -(r["ntl"] / r["value"] if r["value"] > 0 else 0)):
        if r["value"] <= 0:
            continue
        print(f"{r['addr'][:6]}..{r['addr'][-4:]} {r['value']:12,.0f} {r['pos']:12,.0f} {r['orders']:6d} {r['ntl']:14,.0f} {r['ntl'] / r['value']:8.1f} | {r['top'][0]:8s} {r['top'][1]:12,.0f} {r['top'][1] / r['value']:7.1f}x  max {r['maxlev']}  own {r['lev']}")

asyncio.run(main())
